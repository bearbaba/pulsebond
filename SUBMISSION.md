# Portal Builder — Intelligent Contract (PULSEBOND)

Self-score 9.5/10 (novelty 9.6, complexity 9.6, impact 9.3).
Deductions: demo services bond a public placeholder page under two
rubrics rather than a commercial SLA (-0.3 impact); no external
operator or beneficiary yet (-0.2); classification-only consensus
keeps severity coarse by design (-0.1 novelty, -0.1 complexity).
Meets the ≥9.5 submit gate; below the 9.8 ideal, stated honestly.

Distinct from VERIBOND (one bonded claim, challenge, appeal) and
from one-shot court/registry/escrow mechanisms: PULSEBOND is a
continuous epoch lifecycle — repeated permissionless checks, cure
phase with recovery verification, escalating tranches, strikes,
health score and keeper bounties.

**Category:** Builder — Intelligent Contracts
**Title:** PULSEBOND — Continuous SLA Bond with Epoch Health Checks, Cure Windows and Escalating Slashes

**Description (947 chars, limit 950):**

> PULSEBOND is a continuous SLA bond, not a one-shot dispute: an operator locks GEN behind a service, sealing its status URL and SLA rubric, and time is cut into epochs. Anyone may poke a due epoch; validator LLMs fetch the status page and agree HEALTHY, DEGRADED or DOWN. Healthy epochs complete the bond back to the operator. A failed epoch slashes a tranche 90% to the beneficiary and 10% to the keeper, drops a health score, records a strike and opens a cure window; a second consensus round fetches status and recovery pages to decide RECOVERED or STILL_DOWN, with doubled-tranche escalation and termination at the strike cap. Term expiry returns an unpoked bond, so funds never lock. Settlement is deterministic, conservation asserted on every write, and is_service_healthy lets other contracts gate on re-verified services. Studionet demo: healthy service completed, failing service terminated, 0.08 GEN conserved to zero held, 39 tests pass.

**Evidence (repo + explorer + TX only, no UI/video):**
- Repo: https://github.com/bearbaba/pulsebond
- Contract: https://explorer-studio.genlayer.com/address/0x6059978D6c3866fEF76199f3137F0FF9a8fcF9Fb
- Deploy tx: https://explorer-studio.genlayer.com/tx/0x977bf9c27307b615974da556592b0f6765bfdf9cb7a75dd90ea407cc4d164c40
- Poke HEALTHY epoch (live fetch): https://explorer-studio.genlayer.com/tx/0xa42b946b6fdc3d7b0a7d90812fd6e58ea536d0ca75bbe0a58dda2d1649ad2856
- Poke DOWN -> CURE + slash: https://explorer-studio.genlayer.com/tx/0x53670b9a969b0212d1926086a45aee6d7597ce0b401cb14334e9aaa8775b9234
- Verify cure STILL_DOWN -> TERMINATED: https://explorer-studio.genlayer.com/tx/0xf0d3c8b50e4706acc5393b16902d70dcdd5f9615dc9ca43a6bae8b5bdbf85dd4
- Negative ERROR (poke terminated service): https://explorer-studio.genlayer.com/tx/0x405be63ed9f989fa81b07fd6d4a51f7b507899fb784a46eae576344df76a35cd
- Full tx table + readbacks: docs/E2E_EVIDENCE.md in repo; raw
  transcript tests/studionet-demo-transcript.txt
- Tests: 39/39 pass, genvm-lint pass (13 methods)

## Steward-fix package (16/12/2026)
Fix: ReleaseAllowed = TermEnded AND AllEpochsHealthy. term must cover required_epochs*epoch_secs; expire_term with unverified epochs settles remainder to beneficiary, never returns bond. New contract 0x32000d448a7DaCeE6Aac5F80A0817f76027B728b, deploy tx 0x1d5cf6fc91e012def08572b49125398aab2210ec8e401a21b77f1ee7f6700319. Real demo txs: register 0x9a8ac62a28cbcaa9851eb844c0682fd0ff616aa34944b3b6f5fb7c884da07b96, negative ERROR poke-early 0x7ab141d9dd126def3c2348b590d2003ad1bd57666d41604c24533b3f3da71bd8, HEALTHY poke 0xa5d874e780a481bf5a92d6dba02ef089e199493a95440e53059b641ee0fa2e45, DOWN slash poke 0xf5c2c90b79003372f662861e0b7be4569c874fc249e528333a80bd2cabc2ea43, submit_cure 0xc55dcaecd5a79ecd9ea983649b329f4f2840e40b9065e78489526f6bf7cd71f1. Demo interrupted by Studionet RPC 502 at verify_cure; completion/withdraw txs not yet re-run.
Honest self-score: 9.2/10, below 9.5 gate. Do not resubmit yet.

## Steward-fix v2 (17/12/2026) — current evidence
Fix: ReleaseAllowed = TermEnded AND AllEpochsHealthy. Reaching required healthy epochs before term_deadline holds the bond and requires a final check at term end; expire_term with unverified epochs settles remainder to beneficiary, never operator. Adversarial tests: all-healthy-before-term blocked, final-check DOWN blocks, exact-deadline boundary. 44/44 tests, genvm-lint pass.
Contract: 0x80D3Dd9C009243344800Fca7845a68Bf6f6bB1d2
Deploy: 0x0764fb4b56e001a564982875eedc56d101e9ffbd30e4fc132a7d7074acf81e73
Completion (epoch2 HEALTHY after term): 0xc5a19f4340c4c03142b273648b98133a620409aa7238b653e48fedbf68305ed1
Verify cure STILL_DOWN: 0x1c42cc40e04cc1fec40f5ade67233863e2b35f78ddb1a1a5c9984cda985e0e07
Withdraw operator: 0xb276cce4a3be86d59319bac0cbf782578670cc7d98340c609156a3d47485ce45
Negative double-withdraw ERROR: 0xf3fb435470e72d8b45ce7ff2a2ecf168ff3d053e8b3d7a20d5c6830c1ce14542
Conservation: 0.08 GEN in = credited = withdrawn, held 0.
