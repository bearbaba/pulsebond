# PULSEBOND — security notes

Scope: the `PulseBond` Intelligent Contract, its epoch/cure
lifecycle, and GEN custody on GenLayer Studionet. Each property
below names the test that pins it (`tests/test_pulsebond.py`, stub
GenVM) and, where applicable, the live demo step
(`docs/E2E_EVIDENCE.md`).

## Money safety

- **Conservation.** `held + credited == bonded` and
  `withdrawn <= credited` are asserted on every money write
  (`_assert_conserved`), globally and via per-service `held`.
  Tests: `test_conservation_across_two_services`,
  `test_slash_capped_at_held`. Live: final `get_stats` in the
  demo transcript (in == credited == withdrawn, held 0).
- **Slash capping.** Every tranche is capped at the service's
  remaining held balance; escalation can never overdraw.
  Test: `test_slash_capped_at_held`.
- **Deterministic settlement.** Tranche size, the 90/10
  beneficiary/keeper split, escalation doubling (2^(failures-1),
  capped), strike counting and score updates are contract math.
  The LLM only returns a classification; malformed or
  out-of-vocabulary verdicts revert.
  Tests: `test_down_opens_cure_and_slashes_tranche`,
  `test_degraded_slashes_half_tranche`,
  `test_still_down_escalates_double_tranche`,
  `test_malformed_verdict_rejected`.
- **Pull payments, zero-before-transfer.** Credits are zeroed in
  storage before `emit_transfer`; a second withdraw reverts.
  Test: `test_withdraw_pull_payment_and_double_withdraw`.
  Live: negative double-withdraw tx (execution ERROR).
- **No locked funds.** Completion, termination and term expiry all
  settle the full held balance exactly once (`settled` flag,
  terminal states reject further pokes).
  Tests: `test_completion_returns_bond_to_operator`,
  `test_strike_cap_terminates_and_settles_remainder`,
  `test_expire_term_returns_bond`,
  `test_terminated_service_cannot_be_poked`.

## Consensus and evidence

- **Agreement before effect.** Validators independently fetch the
  page and re-derive the classification; disagreement leaves state
  and money untouched (undetermined transaction).
  Test: `test_validator_disagreement_no_state_change`.
- **Live fetch inside consensus.** `poke_check` and `verify_cure`
  fetch the status (and recovery) URL in the nondet block; no
  caller-supplied page content is trusted.
- **Prompt-injection defense.** Fetched pages and cure notes are
  wrapped in `<<<UNTRUSTED ...>>>` delimiters with an explicit
  data-not-instructions rule; submitted text containing the
  delimiters is rejected at registration/submission, and fetched
  content is sanitized before prompting.
  Tests: `test_prompt_wraps_page_as_untrusted`,
  `test_register_rubric_delimiter_rejected`.
- **Sealed rubric.** URL, rubric, timing, tranche and caps are
  pinned by a SHA-256 snapshot hash at registration and cannot be
  edited afterwards; there is no admin path that rewrites terms or
  redirects payouts. The contract owner has no privileged write.
  Test: `test_register_snapshot_hash_pinned`.

## Roles and timing

- Beneficiary must be non-zero and differ from the operator, so an
  operator cannot slash-bond back to itself.
  Tests: `test_register_beneficiary_equals_operator_rejected`,
  `test_register_zero_beneficiary_rejected`.
- Only the operator may submit a cure, only inside the cure
  window; verification requires a submitted cure.
  Tests: `test_submit_cure_only_operator`,
  `test_submit_cure_after_window_rejected`,
  `test_verify_without_cure_rejected`.
- Epoch checks cannot run early or during the cure phase; cure and
  term expiry cannot run before their deadlines. Every early/late
  path reverts rather than settling partially.
  Tests: `test_poke_before_due_rejected`,
  `test_poke_during_cure_rejected`,
  `test_expire_cure_before_deadline_rejected`,
  `test_expire_term_early_rejected`.
  Live: negative poke-before-due tx (execution ERROR).
- Bounded inputs: ids <= 96 chars, rubric <= 3000, cure note
  <= 4000, URLs <= 500 and http(s) only, bond <= 10^24 wei,
  epoch/cure/term windows bounded, required epochs <= 1000,
  strike cap <= 20, tranche 1..10000 bps.
  Tests: registration validation group.

## Known limits

- Evidence quality is bounded by the status page and rubric
  precision; the contract bounds the financial consequence of any
  classification but cannot make a vague rubric measurable.
- A page that changes between leader and validator fetches can
  cause disagreement and an undetermined check; the epoch simply
  remains due and can be poked again — no funds move.
- Keeper bounties reward failure detection; a colluding
  operator/keeper pair cannot extract more than the tranches the
  beneficiary would receive anyway, and the beneficiary share is
  unaffected by who pokes.
