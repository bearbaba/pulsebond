# PULSEBOND — Studionet end-to-end evidence

Contract: `0x6059978D6c3866fEF76199f3137F0FF9a8fcF9Fb`
https://explorer-studio.genlayer.com/address/0x6059978D6c3866fEF76199f3137F0FF9a8fcF9Fb
Deploy tx: `0x977bf9c27307b615974da556592b0f6765bfdf9cb7a75dd90ea407cc4d164c40`
Operator `0x5ca25dEE4373049BC99767Ea64644FC97a2b9CF0`,
beneficiary `0xFC9eD9C21195177759Ff17cf8B89E16C8599401b`,
keeper `0xdcf1F20650535aaDAA12b14e07DfBF1e62E7bA2C`.
Raw transcript: `tests/studionet-demo-transcript.txt`.
Every tx was awaited to FINALIZED, result MAJORITY_AGREE;
negative txs finalized with execution=ERROR.

Both services bond 0.04 GEN against https://example.com with
different sealed rubrics, so validator consensus fetches the same
real page and reaches opposite classifications purely from the
rubric. Epoch 45s, cure 300s, tranche 1000 bps in this run; the
demo script now defaults to a 300s epoch because Studionet
finalization latency exceeds short epochs (see timing note).

## Service A — rubric matches the page, HEALTHY x2, COMPLETED

Rubric: healthy if the page is the Example Domain placeholder for
documentation examples.

| Step | Tx | Result |
|---|---|---|
| register_service bond 0.04 GEN | `0xa81b0db6eefbff8d275b03cf0993575922c04f40ab492be9c2be8ae528175e7c` | SUCCESS |
| poke_check epoch 1 | `0x135861035cd0ee853e91721e1b9181c1d1725ad55af888d42dfa441fd918056e` | HEALTHY |
| poke_check epoch 2 | `0xa42b946b6fdc3d7b0a7d90812fd6e58ea536d0ca75bbe0a58dda2d1649ad2856` | HEALTHY, COMPLETED |
| NEGATIVE poke completed service | `0x769319f034bda6cb7c34e31779238bb013f6462b00f9dafe989195dcc750bc7b` | ERROR |

Verdict reason: "The page is titled \"Example Domain\" and states
that the domain is for documentation examples without needing
permission, matching the rubric's promised placeholder page."
Readback: state COMPLETED, healthy_epochs 2/2, strikes 0,
score 10000, held 0, `is_service_healthy = true`, operator
credited the full 0.04 GEN bond.

Timing note: the epoch-1 poke was submitted before the 45s epoch
came due (the transcript labels it as a negative case), but
finalization latency carried its execution past the due time, so
it correctly counted as epoch 1. The contract judges due-ness at
execution time; the negative timing path itself is pinned by
`test_poke_before_due_rejected` and the script's longer default
epoch.

## Service B — rubric demands a storefront, DOWN, cure, TERMINATED

Rubric: healthy only if the page shows a commercial shopping
service operational with storefront and checkout. Strike cap 2.

| Step | Tx | Result |
|---|---|---|
| register_service bond 0.04 GEN | `0x3504ceacbbf23fbf68ee4ba1db2003cfe141e817688e6bbd30d612280e9ad0b2` | SUCCESS |
| poke_check epoch 1 | `0x53670b9a969b0212d1926086a45aee6d7597ce0b401cb14334e9aaa8775b9234` | DOWN, strike 1, CURE, slash 0.004 GEN |
| submit_cure | `0x9c680141de5cf4002cb535dcf7a98b893ebe79501e88d5f8487405e58bd1d56a` | SUCCESS |
| verify_cure | `0xf0d3c8b50e4706acc5393b16902d70dcdd5f9615dc9ca43a6bae8b5bdbf85dd4` | STILL_DOWN, strike 2, TERMINATED |
| NEGATIVE poke terminated service | `0x405be63ed9f989fa81b07fd6d4a51f7b507899fb784a46eae576344df76a35cd` | ERROR |

Check reason: "The status page displays default placeholder text
stating it is not a service, meaning there is no working
commercial storefront or checkout." After the poke: state CURE,
score 7000, held 0.036 GEN, `get_health` healthy=false.
Cure reason: "Both the status page and the recovery page are the
generic Example Domain placeholder... the operator's note alone
cannot establish recovery." Final readback: state TERMINATED,
strikes 2/2, score 0, held 0, slashed_total 0.04 GEN,
`is_service_healthy = false`.

## Withdrawals + conservation

| Step | Tx | Result |
|---|---|---|
| withdraw operator 0.04 GEN | `0x43b6d8bedb6d28d8b8c69f43335d1b378280fc8bd8eb1beb96d81ad5ae242d40` | SUCCESS |
| withdraw beneficiary 0.036 GEN | `0xecd37f1b75bd646428599febe26df026e1b23943f55d6de857d1bb10a79cc9e3` | SUCCESS |
| withdraw keeper 0.004 GEN | `0x4b0d0a8bf0b350c0f0d69ec8fb13b1942c40188f4af7785bc190afbbbd78b4b3` | SUCCESS |
| NEGATIVE double withdraw | `0x0437fc8303acea05387e9b40984d14c3182e57249bd3b8adc66dc0e5eb3f3e1f` | ERROR |

Beneficiary/keeper split is exactly 90/10 of service B's bond
across both tranches (0.0036 + 0.0324 and 0.0004 + 0.0036).
Final `get_stats`: service_count 2, total_in 0.08 GEN,
total_credited 0.08, total_withdrawn 0.08, held 0,
conserved true.
