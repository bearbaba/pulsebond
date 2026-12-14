#!/usr/bin/env python3
"""Deploy PULSEBOND to Studionet and run the two-service demo.

Operator = Muse wallet, beneficiary and keeper = two further local
demo wallets. Both services point at a real public page
(example.com) so validator consensus fetches live evidence:
  service A (rubric matches the page)  -> HEALTHY x2 -> COMPLETED,
                                          bond returns to operator
  service B (rubric demands a store)   -> DOWN -> CURE -> cure
                                          submitted -> STILL_DOWN ->
                                          strike cap -> TERMINATED,
                                          tranches to keeper +
                                          beneficiary
Plus negative txs (poke before epoch due, poke terminated service,
double withdraw) that must finalize with execution ERROR. Every tx
hash and readback goes to tests/studionet-demo-transcript.txt.
"""

import json
import os
import sys
import time

from genlayer_py import create_account, create_client, studionet

KEYS = [os.path.expanduser(f"~/.local/share/open-math/muse-agent{suffix}.key")
        for suffix in ("", "2", "3")]
EXPECTED_OPERATOR = "0x5ca25dEE4373049BC99767Ea64644FC97a2b9CF0"
BASE = os.path.dirname(os.path.abspath(__file__))
CONTRACT_PATH = os.path.join(BASE, "..", "contracts", "PulseBond.py")
TRANSCRIPT = os.path.join(BASE, "..", "tests",
                          "studionet-demo-transcript.txt")
BOND = 40_000_000_000_000_000  # 0.04 GEN per service

_lines = []


def log(line=""):
    print(line, flush=True)
    _lines.append(str(line))
    with open(TRANSCRIPT, "a") as f:
        f.write(str(line) + "\n")


def tx_str(tx_hash):
    s = tx_hash.hex() if hasattr(tx_hash, "hex") else str(tx_hash)
    return s if s.startswith("0x") else "0x" + s


def fees_for(client, contract, fn, args, value):
    try:
        est = client.estimate_transaction_fees_for_write(
            address=contract, function_name=fn, args=args, value=value)
    except Exception:
        est = client.estimate_transaction_fees()
    return {"distribution": est["distribution"],
            "feeValue": est["feeValue"], "messageAllocations": []}


def wait(client, h):
    return client.wait_for_transaction_receipt(
        h, wait_until="finalized", interval=3000, retries=120)


def write(client, contract, fn, args, value=0, label=""):
    for attempt in range(3):
        try:
            tx = client.write_contract(
                address=contract, function_name=fn, args=args, value=value,
                fees=fees_for(client, contract, fn, args, value))
            break
        except Exception as exc:
            if "nonce" in str(exc).lower() and attempt < 2:
                log(f"  nonce collision on {fn}; waiting 30s")
                time.sleep(30)
                continue
            raise
    h = tx_str(tx)
    receipt = wait(client, h)
    if isinstance(receipt, dict):
        status = receipt.get("status_name") or receipt.get("status")
        result = receipt.get("result_name") or receipt.get("result")
        exec_res = None
        try:
            exec_res = receipt["consensus_data"]["leader_receipt"][0].get(
                "execution_result")
        except Exception:
            pass
        result = f"{result} execution={exec_res}"
    else:
        status = getattr(receipt, "status", "unknown")
        result = getattr(receipt, "result", None)
    log(f"[{label}] {fn} tx {h} status={status} result={result}")
    log(f"  https://explorer-studio.genlayer.com/tx/{h}")
    return h, receipt


def read(client, contract, fn, args):
    return client.read_contract(address=contract, function_name=fn,
                                args=args)


def fund_if_needed(client, target, minimum, amount, label):
    bal = int(client.get_balance(target))
    log(f"{label} balance before: {bal}")
    if bal < minimum:
        est = client.estimate_transaction_fees()
        tx = client.send_transaction(
            to=target, value=amount,
            fees={"distribution": est["distribution"],
                  "feeValue": est["feeValue"], "messageAllocations": []})
        h = tx_str(tx)
        wait(client, h)
        log(f"funded {label} tx {h}")


def main():
    accounts = []
    for path in KEYS:
        with open(path) as f:
            accounts.append(create_account(f.read().strip()))
    operator, beneficiary, keeper = accounts
    assert operator.address.lower() == EXPECTED_OPERATOR.lower(), \
        "operator wallet mismatch"
    clients = [create_client(chain=studionet, account=a) for a in accounts]
    c_op, c_ben, c_keep = clients
    log("PULSEBOND Studionet demo")
    log(f"operator: {operator.address}")
    log(f"beneficiary: {beneficiary.address}")
    log(f"keeper: {keeper.address}")
    log(f"operator balance: {c_op.get_balance(operator.address)}")
    fund_if_needed(c_op, beneficiary.address, 50_000_000_000_000_000,
                   100_000_000_000_000_000, "beneficiary")
    fund_if_needed(c_op, keeper.address, 50_000_000_000_000_000,
                   100_000_000_000_000_000, "keeper")

    if len(sys.argv) > 1:
        contract = sys.argv[1]
        log(f"resuming with deployed contract: {contract}")
    else:
        with open(CONTRACT_PATH, "rb") as f:
            code = f.read()
        est = c_op.estimate_transaction_fees()
        tx = c_op.deploy_contract(code=code, args=[], fees={
            "distribution": est["distribution"],
            "feeValue": est["feeValue"], "messageAllocations": []})
        h = tx_str(tx)
        receipt = wait(c_op, h)
        contract = receipt.get("to_address") if isinstance(receipt, dict) \
            else getattr(receipt, "recipient", None)
        log(f"deploy tx {h} status="
            f"{receipt.get('status_name') if isinstance(receipt, dict) else '?'}")
        log(f"contract: {contract}")
        log("contract explorer: "
            f"https://explorer-studio.genlayer.com/address/{contract}")
    log(f"version: {read(c_op, contract, 'get_protocol_version', [])}")
    run_demo(clients, accounts, contract)


def wait_until_due(client, contract, service_id):
    """Sleep until the service's next epoch is due (chain time)."""
    svc = json.loads(read(client, contract, "get_service", [service_id]))
    delay = svc["next_check_at"] - int(time.time()) + 5
    if delay > 0:
        log(f"waiting {delay}s for {service_id} epoch to come due")
        time.sleep(delay)


def run_demo(clients, accounts, contract):
    c_op, c_ben, c_keep = clients
    operator, beneficiary, keeper = accounts
    rubric_a = ("HEALTHY if the status page is the Example Domain "
                "placeholder page maintained for documentation "
                "examples. DEGRADED if it partly matches. DOWN if it "
                "is a commercial storefront or unrelated content.")
    rubric_b = ("HEALTHY only if the status page shows a commercial "
                "shopping service operational with a working "
                "storefront and checkout. DEGRADED if the store is "
                "partly operational. DOWN if there is no storefront "
                "or checkout at all.")
    # register both services: epoch 300s (finalization latency
    # on Studionet exceeds short epochs), cure 600s, 2 healthy epochs
    # to complete, strike cap 2 for B (3 for A), tranche 10%.
    write(c_op, contract, "register_service",
          ["demo-pulse-a", beneficiary.address, "https://example.com",
           rubric_a, 300, 600, 86400, 2, 3, 1000],
          value=BOND, label="A1 register bond 0.04")
    write(c_keep, contract, "poke_check", ["demo-pulse-a"],
          label="N1 NEGATIVE poke before epoch due (expect ERROR)")
    write(c_op, contract, "register_service",
          ["demo-pulse-b", beneficiary.address, "https://example.com",
           rubric_b, 300, 600, 86400, 2, 2, 1000],
          value=BOND, label="B1 register bond 0.04")
    wait_until_due(c_op, contract, "demo-pulse-b")
    write(c_keep, contract, "poke_check", ["demo-pulse-a"],
          label="A2 poke epoch 1 (expect HEALTHY)")
    log(f"A after poke 1: {read(c_op, contract, 'get_service', ['demo-pulse-a'])}")
    write(c_keep, contract, "poke_check", ["demo-pulse-b"],
          label="B2 poke epoch 1 (expect DOWN -> CURE + slash)")
    log(f"B after poke: {read(c_op, contract, 'get_service', ['demo-pulse-b'])}")
    log(f"B health: {read(c_op, contract, 'get_health', ['demo-pulse-b'])}")
    write(c_op, contract, "submit_cure",
          ["demo-pulse-b",
           "Storefront restored; recovery page attached.",
           "https://example.com"],
          label="B3 submit cure")
    write(c_keep, contract, "verify_cure", ["demo-pulse-b"],
          label="B4 verify cure (expect STILL_DOWN -> TERMINATED)")
    log(f"B final: {read(c_op, contract, 'get_service', ['demo-pulse-b'])}")
    log(f"B healthy gate: {read(c_op, contract, 'is_service_healthy', ['demo-pulse-b'])}")
    write(c_keep, contract, "poke_check", ["demo-pulse-b"],
          label="N2 NEGATIVE poke terminated service (expect ERROR)")
    wait_until_due(c_op, contract, "demo-pulse-a")
    write(c_keep, contract, "poke_check", ["demo-pulse-a"],
          label="A3 poke epoch 2 (expect HEALTHY -> COMPLETED)")
    log(f"A final: {read(c_op, contract, 'get_service', ['demo-pulse-a'])}")
    log(f"A healthy gate: {read(c_op, contract, 'is_service_healthy', ['demo-pulse-a'])}")

    for client, acct, who in ((c_op, operator, "operator"),
                              (c_ben, beneficiary, "beneficiary"),
                              (c_keep, keeper, "keeper")):
        credit = int(read(c_op, contract, "get_credit", [acct.address]))
        log(f"{who} credit: {credit}")
        if credit > 0:
            write(client, contract, "withdraw", [],
                  label=f"W withdraw {who}")
    write(c_op, contract, "withdraw", [],
          label="N3 NEGATIVE double withdraw (expect ERROR)")
    stats = json.loads(read(c_op, contract, "get_stats", []))
    log(f"stats final: {stats}")
    assert stats["held_wei"] == 0, "held must be zero"
    assert stats["total_in_wei"] == stats["total_credited_wei"] == \
        stats["total_withdrawn_wei"] == 2 * BOND, "conservation"
    log("CONSERVATION OK: in == credited == withdrawn == 0.08 GEN, held 0")
    log("DONE")


if __name__ == "__main__":
    main()
