(
    '\n'
    'Client Web3 du registre TuniSovereignLedger (Track 6 - ancrage des attestations).\n'
    '\n'
    "Principe : seule l'empreinte SHA-256 de la VC (et son identifiant, ex. VC-001) est ancree.\n"
    "Aucune transaction n'est simulee : si la chaine est injoignable, on le dit.\n"
    '\n'
    'Chaine :\n'
    '  - Anvil / reseau reel : variable WEB3_RPC_URL (defaut http://localhost:8545)\n'
    '  - Adresse du contrat   : variable LEDGER_ADDRESS (affichee par `python -m contracts.web3_zk_client deploy`)\n'
    '  - Option de test sans Anvil : get_web3(in_memory=True) (necessite le paquet web3[tester])\n'
    '\n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import os
from pathlib import Path

from web3 import Web3

from contracts.vc_credentials import credential_hash, verify_signature

SOL_PATH = Path(__file__).with_name("TuniSovereignLedger.sol")
SOLC_VERSION = "0.8.28"


class ChainUnavailable(RuntimeError):
    pass


# ---------------------------------------------------------------- connexion
def get_web3(in_memory: bool = False) -> Web3:
    if in_memory:
        from web3 import EthereumTesterProvider
        return Web3(EthereumTesterProvider())
    w3 = Web3(Web3.HTTPProvider(os.getenv("WEB3_RPC_URL", "http://localhost:8545"),
                                request_kwargs={"timeout": 5}))
    if not w3.is_connected():
        raise ChainUnavailable("RPC injoignable : lance Anvil ou verifie WEB3_RPC_URL")
    return w3


# ---------------------------------------------------------------- compilation / deploiement
def compile_ledger() -> dict:
    import solcx
    if SOLC_VERSION not in [str(v) for v in solcx.get_installed_solc_versions()]:
        solcx.install_solc(SOLC_VERSION)
    out = solcx.compile_files([str(SOL_PATH)], output_values=["abi", "bin"], solc_version=SOLC_VERSION)
    return next(iter(out.values()))


def deploy_ledger(w3: Web3, deployer: str | None = None) -> str:
    """Deploie le contrat et retourne son adresse. Le deployeur devient proprietaire et emetteur autorise."""
    compiled = compile_ledger()
    deployer = deployer or w3.eth.accounts[0]
    contract = w3.eth.contract(abi=compiled["abi"], bytecode=compiled["bin"])
    tx_hash = contract.constructor().transact({"from": deployer})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    return receipt.contractAddress


def _ledger(w3: Web3, address: str):
    return w3.eth.contract(address=Web3.to_checksum_address(address), abi=compile_ledger()["abi"])


def _b32(hex_hash: str) -> bytes:
    return bytes.fromhex(hex_hash[2:])


# ---------------------------------------------------------------- ancrage
def find_receipt_by_hash(w3: Web3, address: str, h: bytes) -> dict | None:
    """Retrouve la transaction d'ancrage d'une empreinte (via l'evenement), ou None."""
    ledger = _ledger(w3, address)
    if not ledger.functions.isAnchored(h).call():
        return None
    logs = ledger.events.CredentialAnchored().get_logs(
        from_block=0, argument_filters={"credentialHash": h})
    if not logs:
        return None
    log = logs[0]
    return {"tx_hash": log["transactionHash"].to_0x_hex(),
            "block_number": log["blockNumber"],
            "chain_id": w3.eth.chain_id}


def find_anchor_receipt(w3: Web3, address: str, vc: dict) -> dict | None:
    return find_receipt_by_hash(w3, address, _b32(credential_hash(vc)))


def anchor_credential(w3: Web3, address: str, vc: dict, issuer_account: str | None = None) -> dict:
    """Ancre l'empreinte de la VC. Rejouable : si deja ancree, retourne le recu existant."""
    existing = find_anchor_receipt(w3, address, vc)
    if existing:
        return {**existing, "credential_hash": credential_hash(vc), "already_anchored": True}

    ledger = _ledger(w3, address)
    tx_hash = ledger.functions.anchorCredential(_b32(credential_hash(vc)), vc["id"]).transact(
        {"from": issuer_account or w3.eth.accounts[0]})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
    if receipt.status != 1:
        raise RuntimeError("Transaction d'ancrage echouee")
    return {"tx_hash": tx_hash.to_0x_hex(), "block_number": receipt.blockNumber,
            "chain_id": w3.eth.chain_id, "credential_hash": credential_hash(vc),
            "already_anchored": False}


# ---------------------------------------------------------------- point d'entree pour M3 / M1
def get_ledger_address() -> str:
    address = os.getenv("LEDGER_ADDRESS")
    if not address:
        raise ChainUnavailable("LEDGER_ADDRESS non defini : deploie le contrat puis exporte son adresse")
    return address


def issue_and_anchor(request: dict, review: dict, w3: Web3 | None = None,
                     address: str | None = None, issued_at: str | None = None) -> dict:
    """Emet la VC (si la revue est validee) puis ancre son empreinte. Rejouable par credential_id.

    request : {submission_id, review_id, skill, holder_did, credential_id}
    review  : {review_id, submission_id, skill, decision}  (decision == "validated")
    Retourne : {status, credential_id, vc, credential_hash, tx_hash, block_number, chain_id}
      status = "anchored" (nouvelle) ou "already_anchored" (rejeu : vc vaut alors None,
      le dossier garde deja la VC ; l'empreinte et le recu viennent de la chaine).
    Leve PermissionError (revue non validee), ChainUnavailable (RPC injoignable).
    """
    from contracts.vc_credentials import issue_credential  # refuse sans revue validee

    w3 = w3 or get_web3()
    address = address or get_ledger_address()

    existing_hash = _ledger(w3, address).functions.hashOfCredentialId(request["credential_id"]).call()
    if existing_hash != b"\x00" * 32:
        receipt = find_receipt_by_hash(w3, address, existing_hash)
        return {"status": "already_anchored", "credential_id": request["credential_id"], "vc": None,
                "credential_hash": "0x" + existing_hash.hex(), "contract_address": address, **receipt}

    vc = issue_credential(request, review, issued_at=issued_at)
    receipt = anchor_credential(w3, address, vc)
    return {"status": "anchored", "credential_id": vc["id"], "vc": vc,
            "credential_hash": receipt["credential_hash"], "tx_hash": receipt["tx_hash"],
            "block_number": receipt["block_number"], "chain_id": receipt["chain_id"],
            "contract_address": address}

# ---------------------------------------------------------------- verification complete
def verify_credential(vc: dict, address: str, trusted_issuers: set[str] | None = None,
                      w3: Web3 | None = None) -> dict:
    """1) signature  2) empreinte recalculee  3) comparaison avec le registre."""
    result = {"valid": False, "reason": "", "tx_hash": None, "chain_id": None, "block_number": None}

    ok, reason = verify_signature(vc, trusted_issuers)
    if not ok:
        result["reason"] = reason
        return result

    try:
        w3 = w3 or get_web3()
        receipt = find_anchor_receipt(w3, address, vc)
    except ChainUnavailable as exc:
        result["reason"] = str(exc)
        return result
    except Exception as exc:  # RPC qui tombe en cours de route
        result["reason"] = f"chaine indisponible : {exc}"
        return result

    if receipt is None:
        result["reason"] = "empreinte non ancree sur la chaine"
        return result

    result.update(receipt)
    result["valid"] = True
    result["reason"] = "signature valide et empreinte ancree"
    return result


if __name__ == "__main__":
    import json
    import sys
    from contracts.vc_credentials import (demo_holder_did, demo_issuer_key,
                                          did_key_from_public, issue_credential)

    # python -m contracts.web3_zk_client deploy   -> deploie et affiche LEDGER_ADDRESS
    # python -m contracts.web3_zk_client          -> demo complete (deploiement + ancrage + verification)
    # option --memory : chaine en memoire (sans Anvil, necessite web3[tester])
    w3 = get_web3(in_memory="--memory" in sys.argv)
    address = deploy_ledger(w3)
    print("Contrat deploye :", address, "| chainId", w3.eth.chain_id)
    if "deploy" in sys.argv:
        print("\nDans PowerShell, avant d'utiliser le client :")
        print(f'$env:LEDGER_ADDRESS = "{address}"')
        print("\nPour Docker / .env / bash :")
        print(f"LEDGER_ADDRESS={address}")
        raise SystemExit(0)

    key = demo_issuer_key()
    issuer = did_key_from_public(key.public_key())
    request = {"submission_id": "SUB-001", "review_id": "REV-001", "skill": "sql",
               "holder_did": demo_holder_did("STU-001"), "credential_id": "VC-001"}
    review = {"review_id": "REV-001", "submission_id": "SUB-001", "skill": "sql", "decision": "validated"}
    vc = issue_credential(request, review, key, issued_at="2026-12-01T10:00:00Z")

    print("Ancrage :", json.dumps(anchor_credential(w3, address, vc), indent=2))
    print("Verification :", json.dumps(verify_credential(vc, address, {issuer}, w3), indent=2))