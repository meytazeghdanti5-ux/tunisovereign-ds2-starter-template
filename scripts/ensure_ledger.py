import os

import rlp
from web3 import Web3

from contracts.web3_zk_client import (
    get_web3,
    deploy_ledger,
    compile_ledger,
)
from tunisovereign_core.models import VerifiableCredential


def ensure_ledger():
    w3 = get_web3()

    expected_address = Web3.to_checksum_address(
        os.environ["LEDGER_ADDRESS"]
    )

    if w3.eth.chain_id != 31337:
        raise RuntimeError(
            "Ce script est reserve a la blockchain Anvil locale."
        )

    # Cas 1 : le contrat existe deja.
    if w3.eth.get_code(expected_address):
        ledger = w3.eth.contract(
            address=expected_address,
            abi=compile_ledger()["abi"],
        )

        ledger.functions.isAnchored(bytes(32)).call()

        print("[Blockchain] Contrat existant conserve.")
        print("[Blockchain] Adresse :", expected_address)
        return

    # Cas 2 : des attestations existent mais le contrat a disparu.
    if VerifiableCredential.objects.exists():
        raise RuntimeError(
            "Contrat introuvable alors que des attestations "
            "existent. Restaurer la blockchain avant de continuer."
        )

    # Cas 3 : installation neuve.
    deployer = w3.eth.accounts[0]
    nonce = w3.eth.get_transaction_count(deployer, "pending")

    predicted_address = Web3.to_checksum_address(
        Web3.keccak(
            rlp.encode([
                bytes.fromhex(deployer[2:]),
                nonce,
            ])
        )[-20:]
    )

    if predicted_address != expected_address:
        raise RuntimeError(
            "Adresse de deploiement incompatible avec LEDGER_ADDRESS."
        )

    print("[Blockchain] Deploiement initial du contrat...")

    address = deploy_ledger(w3, deployer)

    if address != expected_address or not w3.eth.get_code(address):
        raise RuntimeError("Echec de verification du contrat.")

    print("[Blockchain] Contrat deploye :", address)


ensure_ledger()