"""PULSEBOND unit tests (stub GenVM, scripted LLM verdicts)."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stub_genlayer as stub  # noqa: E402

stub.install()
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "contracts"))
from PulseBond import PulseBond  # noqa: E402

OPERATOR = "0x1111111111111111111111111111111111111111"
BENEFICIARY = "0x2222222222222222222222222222222222222222"
KEEPER = "0x3333333333333333333333333333333333333333"
STRANGER = "0x4444444444444444444444444444444444444444"
STATUS = "https://status.example.com"
RECOVERY = "https://status.example.com/recovered"
RUBRIC = ("HEALTHY if the status page says all systems operational. "
          "DEGRADED if partly operational. DOWN otherwise.")
BOND = 100_000
T0 = 1_800_000_000


def verdict(outcome):
    return {"outcome": outcome, "reason": f"page shows {outcome}"}


class PulseBondTest(unittest.TestCase):
    def setUp(self):
        stub.reset()
        stub.set_now(T0)
        stub.set_sender(OPERATOR)
        stub.script_page(STATUS, "All systems operational")
        stub.script_page(RECOVERY, "All systems operational again")
        self.c = PulseBond()
        self.c.__init__()

    def register(self, sid="svc-a", bond=BOND, epoch=60, cure=120,
                 term=100_000, required=2, max_strikes=3, tranche=1000,
                 beneficiary=BENEFICIARY, url=STATUS, rubric=RUBRIC):
        stub.set_sender(OPERATOR)
        stub.set_value(bond)
        self.c.register_service(sid, beneficiary, url, rubric, epoch,
                                cure, term, required, max_strikes,
                                tranche)
        stub.set_value(0)

    def svc(self, sid="svc-a"):
        return json.loads(self.c.get_service(sid))

    def stats(self):
        return json.loads(self.c.get_stats())

    def poke(self, outcome, sid="svc-a", keeper=KEEPER):
        stub.set_sender(keeper)
        stub.script_llm(verdict(outcome), verdict(outcome))
        self.c.poke_check(sid)

    def cure_and_verify(self, outcome, sid="svc-a"):
        stub.set_sender(OPERATOR)
        self.c.submit_cure(sid, "fixed the outage", RECOVERY)
        stub.set_sender(KEEPER)
        stub.script_llm(verdict(outcome), verdict(outcome))
        self.c.verify_cure(sid)

    # -- registration --------------------------------------------------
    def test_register_happy(self):
        self.register()
        s = self.svc()
        self.assertEqual(s["state"], "ACTIVE")
        self.assertEqual(s["held_wei"], BOND)
        self.assertEqual(s["score_bps"], 10000)
        self.assertEqual(s["next_check_at"], T0 + 60)
        self.assertTrue(self.c.is_service_healthy("svc-a"))

    def test_register_duplicate_id_rejected(self):
        self.register()
        with self.assertRaises(Exception):
            self.register()

    def test_register_zero_bond_rejected(self):
        with self.assertRaises(Exception):
            self.register(bond=0)

    def test_register_beneficiary_equals_operator_rejected(self):
        with self.assertRaises(Exception):
            self.register(beneficiary=OPERATOR)

    def test_register_zero_beneficiary_rejected(self):
        with self.assertRaises(Exception):
            self.register(beneficiary="0x" + "0" * 40)

    def test_register_bad_url_rejected(self):
        with self.assertRaises(Exception):
            self.register(url="ftp://status.example.com")

    def test_register_epoch_too_short_rejected(self):
        with self.assertRaises(Exception):
            self.register(epoch=10)

    def test_register_term_shorter_than_epoch_rejected(self):
        with self.assertRaises(Exception):
            self.register(epoch=3600, term=600)

    def test_register_tranche_out_of_range_rejected(self):
        with self.assertRaises(Exception):
            self.register(tranche=10001)

    def test_register_rubric_delimiter_rejected(self):
        with self.assertRaises(Exception):
            self.register(rubric="x <<<UNTRUSTED y")

    def test_register_snapshot_hash_pinned(self):
        self.register()
        self.assertEqual(len(self.svc()["snapshot_hash"]), 64)

    # -- epoch checks --------------------------------------------------
    def test_poke_before_due_rejected(self):
        self.register()
        with self.assertRaises(Exception):
            self.poke("HEALTHY")

    def test_healthy_epoch_advances(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("HEALTHY")
        s = self.svc()
        self.assertEqual(s["healthy_epochs"], 1)
        self.assertEqual(s["state"], "ACTIVE")
        self.assertEqual(s["next_check_at"], T0 + 120)
        self.assertEqual(s["held_wei"], BOND)

    def test_completion_returns_bond_to_operator(self):
        self.register(required=2, term=120)
        stub.set_now(T0 + 60)
        self.poke("HEALTHY")
        stub.set_now(T0 + 120)
        self.poke("HEALTHY")
        s = self.svc()
        self.assertEqual(s["state"], "COMPLETED")
        self.assertEqual(self.c.get_credit(OPERATOR), BOND)
        self.assertTrue(self.c.is_service_healthy("svc-a"))
        self.assertTrue(self.stats()["conserved"])

    def test_down_opens_cure_and_slashes_tranche(self):
        self.register(tranche=1000)  # 10% of 100000 = 10000
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        s = self.svc()
        self.assertEqual(s["state"], "CURE")
        self.assertEqual(s["strikes"], 1)
        self.assertEqual(s["held_wei"], BOND - 10_000)
        self.assertEqual(self.c.get_credit(KEEPER), 1_000)       # 10%
        self.assertEqual(self.c.get_credit(BENEFICIARY), 9_000)  # 90%
        self.assertEqual(s["score_bps"], 7000)
        self.assertFalse(self.c.is_service_healthy("svc-a"))

    def test_degraded_slashes_half_tranche(self):
        self.register(tranche=1000)
        stub.set_now(T0 + 60)
        self.poke("DEGRADED")
        self.assertEqual(self.svc()["held_wei"], BOND - 5_000)
        self.assertEqual(self.svc()["score_bps"], 8500)

    def test_poke_during_cure_rejected(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        with self.assertRaises(Exception):
            self.poke("HEALTHY")

    def test_validator_disagreement_no_state_change(self):
        self.register()
        stub.set_now(T0 + 60)
        stub.set_sender(KEEPER)
        stub.script_llm(verdict("DOWN"), verdict("HEALTHY"))
        with self.assertRaises(Exception):
            self.c.poke_check("svc-a")
        s = self.svc()
        self.assertEqual(s["state"], "ACTIVE")
        self.assertEqual(s["held_wei"], BOND)
        self.assertEqual(s["checks"], 0)

    def test_malformed_verdict_rejected(self):
        self.register()
        stub.set_now(T0 + 60)
        stub.set_sender(KEEPER)
        stub.script_llm({"outcome": "MAYBE", "reason": "x"},
                        {"outcome": "MAYBE", "reason": "x"})
        with self.assertRaises(Exception):
            self.c.poke_check("svc-a")

    def test_prompt_wraps_page_as_untrusted(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("HEALTHY")
        prompt = stub.RUNTIME.llm_prompts[0]
        self.assertIn("<<<UNTRUSTED STATUS PAGE", prompt)
        self.assertIn("All systems operational", prompt)

    # -- cure / recovery -----------------------------------------------
    def test_cure_recovered_restores_active_and_score(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        self.cure_and_verify("RECOVERED")
        s = self.svc()
        self.assertEqual(s["state"], "ACTIVE")
        self.assertEqual(s["score_bps"], 8000)  # 7000 + 1000 restore
        self.assertEqual(s["consecutive_failures"], 0)
        self.assertEqual(s["strikes"], 1)  # strike history kept

    def test_recovered_then_completes_with_remainder(self):
        self.register(required=1, tranche=1000, term=180)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        self.cure_and_verify("RECOVERED")
        stub.set_now(T0 + 180)
        self.poke("HEALTHY")
        self.assertEqual(self.svc()["state"], "COMPLETED")
        self.assertEqual(self.c.get_credit(OPERATOR), BOND - 10_000)

    def test_submit_cure_only_operator(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_sender(STRANGER)
        with self.assertRaises(Exception):
            self.c.submit_cure("svc-a", "trust me", RECOVERY)

    def test_submit_cure_after_window_rejected(self):
        self.register(cure=120)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_now(T0 + 60 + 121)
        stub.set_sender(OPERATOR)
        with self.assertRaises(Exception):
            self.c.submit_cure("svc-a", "late", RECOVERY)

    def test_verify_without_cure_rejected(self):
        self.register()
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_sender(KEEPER)
        with self.assertRaises(Exception):
            self.c.verify_cure("svc-a")

    def test_still_down_escalates_double_tranche(self):
        self.register(tranche=1000, max_strikes=5)
        stub.set_now(T0 + 60)
        self.poke("DOWN")                    # slash 10000, strike 1
        self.cure_and_verify("STILL_DOWN")   # strike 2, slash 2x tranche
        s = self.svc()
        self.assertEqual(s["state"], "CURE")
        self.assertEqual(s["strikes"], 2)
        self.assertEqual(s["held_wei"], BOND - 10_000 - 20_000)
        self.assertEqual(s["score_bps"], 5000)

    def test_expire_cure_escalates(self):
        self.register(cure=120, max_strikes=5)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_now(T0 + 60 + 121)
        stub.set_sender(KEEPER)
        self.c.expire_cure("svc-a")
        self.assertEqual(self.svc()["strikes"], 2)
        self.assertEqual(self.svc()["state"], "CURE")

    def test_expire_cure_before_deadline_rejected(self):
        self.register(cure=120)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_sender(KEEPER)
        with self.assertRaises(Exception):
            self.c.expire_cure("svc-a")

    def test_strike_cap_terminates_and_settles_remainder(self):
        self.register(tranche=1000, max_strikes=2)
        stub.set_now(T0 + 60)
        self.poke("DOWN")                    # strike 1, slash 10000
        self.cure_and_verify("STILL_DOWN")   # strike 2 -> TERMINATED
        s = self.svc()
        self.assertEqual(s["state"], "TERMINATED")
        self.assertEqual(s["held_wei"], 0)
        self.assertEqual(s["score_bps"], 0)
        total_credited = (self.c.get_credit(KEEPER)
                          + self.c.get_credit(BENEFICIARY))
        self.assertEqual(total_credited, BOND)
        self.assertFalse(self.c.is_service_healthy("svc-a"))

    def test_first_check_down_at_cap_terminates_immediately(self):
        self.register(max_strikes=1)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        self.assertEqual(self.svc()["state"], "TERMINATED")
        self.assertEqual(self.svc()["held_wei"], 0)

    def test_terminated_service_cannot_be_poked(self):
        self.register(max_strikes=1)
        stub.set_now(T0 + 60)
        self.poke("DOWN")
        stub.set_now(T0 + 3600)
        with self.assertRaises(Exception):
            self.poke("HEALTHY")

    # -- term expiry / withdraw / conservation -------------------------
    def test_expire_term_unverified_never_returns_bond(self):
        # Steward 16/12 adversarial: term expiry with unverified
        # epochs must not release the bond to the operator.
        self.register(term=3600, required=2, epoch=60)
        stub.set_now(T0 + 3601)
        stub.set_sender(STRANGER)
        self.c.expire_term("svc-a")
        self.assertEqual(self.svc()["state"], "TERMINATED")
        self.assertEqual(self.c.get_credit(OPERATOR), 0)
        self.assertEqual(self.c.get_credit(STRANGER)
                         + self.c.get_credit(BENEFICIARY), BOND)

    def test_expire_term_after_one_of_two_healthy_still_blocked(self):
        self.register(term=3600, required=2, epoch=60)
        stub.set_now(T0 + 60)
        self.poke("HEALTHY")
        stub.set_now(T0 + 3601)
        stub.set_sender(STRANGER)
        self.c.expire_term("svc-a")
        self.assertEqual(self.c.get_credit(OPERATOR), 0)

    def test_register_term_must_cover_all_required_epochs(self):
        with self.assertRaises(Exception):
            self.register(epoch=3600, required=4, term=3600)

    def test_expire_term_early_rejected(self):
        self.register(term=3600)
        stub.set_now(T0 + 100)
        with self.assertRaises(Exception):
            self.c.expire_term("svc-a")

    def test_withdraw_pull_payment_and_double_withdraw(self):
        self.register(required=1, term=60)
        stub.set_now(T0 + 60)
        self.poke("HEALTHY")
        stub.set_sender(OPERATOR)
        self.c.withdraw()
        self.assertEqual(stub.RUNTIME.transfers,
                         [(OPERATOR.lower(), BOND)])
        with self.assertRaises(Exception):
            self.c.withdraw()

    def test_withdraw_nothing_rejected(self):
        stub.set_sender(STRANGER)
        with self.assertRaises(Exception):
            self.c.withdraw()

    def test_conservation_across_two_services(self):
        self.register(sid="svc-a", tranche=1000, max_strikes=2)
        self.register(sid="svc-b", required=1, term=60)
        stub.set_now(T0 + 60)
        self.poke("DOWN", sid="svc-a")
        self.cure_and_verify("STILL_DOWN", sid="svc-a")
        self.poke("HEALTHY", sid="svc-b")
        st = self.stats()
        self.assertEqual(st["total_in_wei"], 2 * BOND)
        self.assertEqual(st["held_wei"], 0)
        self.assertEqual(st["total_credited_wei"], 2 * BOND)
        self.assertTrue(st["conserved"])

    def test_unknown_service_views(self):
        self.assertEqual(self.c.get_service("nope"), "")
        self.assertEqual(self.c.get_health("nope"), "")
        self.assertFalse(self.c.is_service_healthy("nope"))

    def test_health_view_fields(self):
        self.register()
        health = json.loads(self.c.get_health("svc-a"))
        self.assertEqual(health["score_bps"], 10000)
        self.assertTrue(health["healthy"])

    def test_slash_capped_at_held(self):
        # tranche 100% degraded = 50% slash, then escalation 2x of
        # 100% would exceed held; cap keeps conservation.
        self.register(tranche=10000, max_strikes=5)
        stub.set_now(T0 + 60)
        self.poke("DEGRADED")
        self.assertEqual(self.svc()["held_wei"], BOND // 2)
        self.cure_and_verify("STILL_DOWN")
        s = self.svc()
        self.assertEqual(s["held_wei"], 0)
        self.assertTrue(self.stats()["conserved"])

    def test_all_healthy_before_term_end_never_releases_early(self):
        # Steward: half-epoch / early healthy must not bypass term.
        self.register(term=3600, required=2, epoch=60)
        stub.set_now(T0 + 60); self.poke("HEALTHY")
        stub.set_now(T0 + 120); self.poke("HEALTHY")
        self.assertEqual(self.svc()["state"], "ACTIVE")
        self.assertEqual(self.c.get_credit(OPERATOR), 0)
        self.assertEqual(self.svc()["held_wei"], BOND)
        # final check at term end, still healthy -> only now release
        stub.set_now(T0 + 3600); self.poke("HEALTHY")
        self.assertEqual(self.svc()["state"], "COMPLETED")
        self.assertEqual(self.c.get_credit(OPERATOR), BOND)

    def test_final_check_down_after_early_healthy_blocks_release(self):
        self.register(term=3600, required=2, epoch=60)
        stub.set_now(T0 + 60); self.poke("HEALTHY")
        stub.set_now(T0 + 120); self.poke("HEALTHY")
        stub.set_now(T0 + 3600); self.poke("DOWN")
        self.assertNotEqual(self.svc()["state"], "COMPLETED")
        self.assertEqual(self.c.get_credit(OPERATOR), 0)

    def test_expire_term_boundary_exact_deadline(self):
        self.register(term=3600, required=2, epoch=60)
        stub.set_now(T0 + 3600)
        with self.assertRaises(Exception):
            self.c.expire_term("svc-a")
        stub.set_now(T0 + 3601); stub.set_sender(STRANGER)
        self.c.expire_term("svc-a")
        self.assertEqual(self.c.get_credit(OPERATOR), 0)


if __name__ == "__main__":
    unittest.main()
