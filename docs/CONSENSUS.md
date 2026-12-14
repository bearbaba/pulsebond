# PULSEBOND — consensus design

Two judgment points, both inside `gl.vm.run_nondet_unsafe` with a
leader/validator pair where validators re-derive the classification
from freshly fetched pages:

1. **Epoch check** (`poke_check`): fetch `status_url`, classify
   HEALTHY / DEGRADED / DOWN against the sealed rubric.
2. **Cure verification** (`verify_cure`): fetch `status_url` and
   `recovery_url`, classify RECOVERED / STILL_DOWN. The operator's
   cure note is context, explicitly not evidence.

## What validators agree on

Only the decision-bearing field: the outcome string. Reasons are
recorded for audit (`last_reason`) but never compared, because
free-text reasons legitimately differ between validators while the
classification — the only thing money and state depend on — must
not. There are no numeric verdict fields to tolerate: tranche
size, keeper split, escalation multiplier, strike and score
changes are all deterministic functions of the outcome and sealed
registration parameters, computed in contract code after
consensus.

## Failure modes

- **Disagreement** (including a page changing between fetches):
  the transaction is undetermined; no state or money moves and the
  epoch/cure remains actionable. This is the safe default for a
  monitoring primitive — a missed check is recoverable, a wrong
  slash is not.
- **Malformed verdict**: rejected by `_normalize` in both leader
  and validator paths; never normalized into a default outcome.
- **Unfetchable page**: surfaced to the judge as such; the rubric
  decides whether reachability is part of the SLA (DOWN) or a
  partial signal (DEGRADED). The contract does not hard-code it,
  because a docs-freshness SLA and an API-uptime SLA differ here.
- **Prompt injection** in fetched pages or cure notes: delimited
  as UNTRUSTED data with a data-not-instructions rule, delimiters
  rejected in submitted text, fetched text sanitized. See
  SECURITY.md.

## Why classification-only consensus

Keeping the LLM surface to a small outcome vocabulary makes
validator agreement achievable on real pages, keeps every wei of
settlement reproducible from on-chain state, and lets the same
contract serve SLAs whose rubrics differ completely (uptime,
freshness, version match) without code changes — the rubric is
data, sealed at registration.
