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
