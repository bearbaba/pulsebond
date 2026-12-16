# PULSEBOND

A continuous SLA bond on GenLayer: an operator bonds GEN behind a
live service, validator LLMs fetch its status page every epoch and
classify it HEALTHY, DEGRADED or DOWN against a sealed SLA rubric,
failures open a cure window with escalating slash tranches, and a
health-score primitive lets other contracts gate on a service that
is re-verified continuously instead of trusting a status badge.

## Why this is a different primitive

Most bonded-judgment contracts settle one dispute once. PULSEBOND
is a *lifecycle*: epochs repeat, a failure does not end the bond
but opens a cure phase, recovery is verified by a second consensus
round, repeated failure escalates tranche size and strikes, and
the bond only settles on completion, termination, or term expiry.
That models how SLAs actually work — uptime is a stream, not a
single claim — and it is the shape needed for bonded APIs, model
endpoints, data feeds, keepers and hosted agents whose quality
must hold over time, not at one moment.

## Why GenLayer

"Is this service actually meeting its SLA?" is a judgment over
unstructured web evidence: status pages, freshness timestamps,
partial-outage notices. A deterministic contract cannot weigh that,
and a single off-chain monitor must be trusted with the bond.
PULSEBOND runs the classification inside validator consensus —
every validator fetches the same page live and independently
re-derives the outcome, and state or money moves only on agreement.
Everything that must never be left to judgment — tranche
arithmetic, the keeper bounty split, strike counting, score
updates, phase transitions, conservation — is deterministic code.

## How it works

1. **Register.** `register_service` (payable bond) seals the status
   URL, SLA rubric, epoch/cure/term timing, required healthy
   epochs, strike cap and slash tranche under a snapshot hash, and
   names a beneficiary (customers / counterparty) distinct from
   the operator.
2. **Poke.** Once an epoch is due, anyone calls `poke_check`.
   Validators fetch the status page live and agree on HEALTHY,
   DEGRADED or DOWN.
3. **Healthy epoch.** Advances toward `required_epochs`; on
   completion the remaining bond is credited back to the operator.
4. **Failed epoch.** A tranche of the original bond (half for
   DEGRADED, full for DOWN) is credited 90% to the beneficiary and
   10% to the keeper who poked — monitoring is paid work — the
   health score drops, a strike is recorded, and the service
   enters the CURE phase.
5. **Cure.** The operator submits a cure note and recovery URL
   inside the cure window; `verify_cure` runs a second consensus
   round fetching both pages. RECOVERED restores ACTIVE status and
   part of the score. STILL_DOWN, or letting the window lapse
   (`expire_cure`), escalates: a doubled tranche, another strike,
   a fresh cure window.
6. **Termination / expiry.** At the strike cap the service is
   TERMINATED and the remaining bond settles to beneficiary and
   keeper. If nobody pokes before the term deadline,
   `expire_term` returns the bond only if every required epoch was verified healthy; unverified epochs settle the remainder to the beneficiary, so expiry can never bypass checks.
7. **Withdraw.** Pull-payment credits, zero-before-transfer.

Conservation — held + credited == bonded, withdrawn <= credited —
is asserted on every money write, per service and globally.

## Reusable primitive

```python
healthy = PulseBond(address).is_service_healthy("model-api-v2")
health = json.loads(PulseBond(address).get_health("model-api-v2"))
# {"state": "ACTIVE", "score_bps": 8000, "strikes": 1, ...}
```

See `examples/consumer_gate.py` and `docs/CONSENSUS.md`.

## Interface

| Method | Kind | Purpose |
|---|---|---|
| `register_service(service_id, beneficiary, status_url, rubric, epoch_secs, cure_secs, term_secs, required_epochs, max_strikes, tranche_bps)` | payable write | Bond a service, seal its SLA |
| `poke_check(service_id)` | write | Permissionless epoch check, live page fetch in consensus |
| `submit_cure(service_id, cure_note, recovery_url)` | write | Operator recovery evidence |
| `verify_cure(service_id)` | write | Second consensus round on status + recovery pages |
| `expire_cure(service_id)` | write | Escalate a lapsed cure window |
| `expire_term(service_id)` | write | Settle at term end: return only if all required epochs verified healthy |
| `withdraw()` | write | Pull-payment withdrawal |
| `is_service_healthy(service_id)` / `get_health(service_id)` | view | Gate + score/strikes for other contracts |
| `get_service(service_id)` / `get_credit(who)` / `get_stats()` / `get_protocol_version()` | view | Readbacks |

## Live on Studionet

Filled from the demo run; full tx table in `docs/E2E_EVIDENCE.md`,
raw transcript in `tests/studionet-demo-transcript.txt`.

- Contract: `0x6059978D6c3866fEF76199f3137F0FF9a8fcF9Fb`
  https://explorer-studio.genlayer.com/address/0x6059978D6c3866fEF76199f3137F0FF9a8fcF9Fb
- Deploy tx: `0x977bf9c27307b615974da556592b0f6765bfdf9cb7a75dd90ea407cc4d164c40`
  (FINALIZED, MAJORITY_AGREE)

Demo scope: two services bonded against a real public page
(example.com) — one whose rubric matches the page (HEALTHY epochs
to completion) and one whose rubric demands a commercial
storefront (DOWN, cure submitted, STILL_DOWN, terminated) — with
operator, beneficiary and keeper as three separate wallets, plus
negative transactions that finalize with execution ERROR.

## Testing

```bash
~/workspace/genlayer/portal-venv/bin/python -m unittest discover -s tests -v
~/workspace/genlayer/portal-venv/bin/genvm-lint check contracts/PulseBond.py
```

39 unit tests pass (stub GenVM, scripted LLM verdicts): registration
validation, epoch timing, healthy completion, degraded/down
tranches and keeper split, cure recovery, escalation doubling,
strike-cap termination, term expiry, validator disagreement,
malformed verdicts, prompt-injection delimiters, double-withdraw,
slash capping and conservation across services. Lint passes
(13 methods: 6 view, 7 write). Real consensus and live page
fetching are verified on Studionet by `scripts/deploy_and_demo.py`.

## Design limits

- The status page is the evidence surface: rubrics should state
  measurable conditions the page can actually show (operational
  banner, freshness timestamp, version string). Pages can change
  between epochs — that is the point of re-checking, and the
  snapshot hash pins the rubric, not the page.
- One beneficiary per service; splitting compensation across many
  customers belongs in a downstream distributor reading
  `get_health`.
- Keeper bounties pay only on failure tranches, so healthy-epoch
  poking is operator- or beneficiary-driven.
- Score is a coarse signal (fixed drops/restore), designed for
  gating thresholds, not as a precise uptime statistic.
