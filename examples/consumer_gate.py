"""Consumer-side sketch: gate routing/payouts on a bonded service
that PulseBond re-verifies every epoch, instead of trusting a
self-reported status badge. Read-only; no funds move here."""

import json


def service_gate(pulsebond, service_id: str, min_score_bps: int = 8000) -> bool:
    """pulsebond is any client exposing read_contract-style calls
    (e.g. a genlayer_py client bound to the PulseBond address)."""
    if not pulsebond.is_service_healthy(service_id):
        return False
    health = json.loads(pulsebond.get_health(service_id))
    return health["score_bps"] >= min_score_bps and health["state"] in (
        "ACTIVE", "COMPLETED")
