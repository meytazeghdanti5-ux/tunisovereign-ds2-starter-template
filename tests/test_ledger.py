"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import copy
import os
import unittest

from contracts.vc_credentials import (
    demo_holder_did, demo_issuer_key, did_key_from_public, issue_credential,
)
from contracts.web3_zk_client import (
    ChainUnavailable, anchor_credential, deploy_ledger, get_web3, issue_and_anchor,
    verify_credential, _ledger,
)

REQUEST = {"submission_id": "SUB-001", "review_id": "REV-001", "skill": "sql",
           "holder_did": demo_holder_did("STU-001"), "credential_id": "VC-001"}
REVIEW = {"review_id": "REV-001", "submission_id": "SUB-001", "skill": "sql", "decision": "validated"}


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Anvil d'abord (WEB3_RPC_URL, defaut http://localhost:8545), sinon chaine en memoire si disponible.
        try:
            cls.w3 = get_web3()
        except ChainUnavailable:
            try:
                cls.w3 = get_web3(in_memory=True)
            except ImportError:
                raise unittest.SkipTest("Lance Anvil (anvil.exe) dans un autre terminal pour ces tests")
        cls.address = deploy_ledger(cls.w3)
        cls.key = demo_issuer_key()
        cls.issuer = did_key_from_public(cls.key.public_key())

    def _vc(self, cid="VC-001", skill="sql"):
        req = {**REQUEST, "credential_id": cid, "skill": skill}
        rev = {**REVIEW, "skill": skill}
        return issue_credential(req, rev, self.key, issued_at="2026-12-01T10:00:00Z")

    def test_anchor_then_verify(self):
        vc = self._vc("VC-A")
        receipt = anchor_credential(self.w3, self.address, vc)
        self.assertFalse(receipt["already_anchored"])
        res = verify_credential(vc, self.address, {self.issuer}, self.w3)
        self.assertTrue(res["valid"])
        self.assertEqual(res["tx_hash"], receipt["tx_hash"])

    def test_replay_returns_same_receipt(self):
        vc = self._vc("VC-B")
        first = anchor_credential(self.w3, self.address, vc)
        second = anchor_credential(self.w3, self.address, vc)
        self.assertTrue(second["already_anchored"])
        self.assertEqual(first["tx_hash"], second["tx_hash"])

    def test_tampered_vc_fails(self):
        vc = self._vc("VC-C")
        anchor_credential(self.w3, self.address, vc)
        fake = copy.deepcopy(vc)
        fake["credentialSubject"]["skill"] = "power_bi"
        res = verify_credential(fake, self.address, {self.issuer}, self.w3)
        self.assertFalse(res["valid"])

    def test_not_anchored_fails(self):
        res = verify_credential(self._vc("VC-D"), self.address, {self.issuer}, self.w3)
        self.assertFalse(res["valid"])
        self.assertIn("non ancree", res["reason"])

    def test_unauthorized_account_rejected(self):
        vc = self._vc("VC-E")
        outsider = self.w3.eth.accounts[1]
        # Selon la chaine (en memoire ou Anvil), le type d'exception differe : on verifie le message.
        with self.assertRaises(Exception) as ctx:
            anchor_credential(self.w3, self.address, vc, issuer_account=outsider)
        self.assertIn("Unauthorized issuer", str(ctx.exception))

    def test_issue_and_anchor_then_replay(self):
        req = {**REQUEST, "credential_id": "VC-SUB-777", "submission_id": "SUB-777", "review_id": "REV-777"}
        rev = {**REVIEW, "submission_id": "SUB-777", "review_id": "REV-777"}
        first = issue_and_anchor(req, rev, self.w3, self.address)
        self.assertEqual(first["status"], "anchored")
        self.assertEqual(first["credential_id"], "VC-SUB-777")
        self.assertEqual(first["contract_address"], self.address)
        res = verify_credential(first["vc"], self.address, {self.issuer}, self.w3)
        self.assertTrue(res["valid"])
        again = issue_and_anchor(req, rev, self.w3, self.address)
        self.assertEqual(again["status"], "already_anchored")
        self.assertEqual(again["tx_hash"], first["tx_hash"])
        self.assertEqual(again["credential_hash"], first["credential_hash"])
        self.assertEqual(again["contract_address"], self.address)

    def test_issue_and_anchor_refuses_unvalidated(self):
        req = {**REQUEST, "credential_id": "VC-SUB-888", "submission_id": "SUB-888", "review_id": "REV-888"}
        rev = {**REVIEW, "submission_id": "SUB-888", "review_id": "REV-888", "decision": "rejected"}
        with self.assertRaises(PermissionError):
            issue_and_anchor(req, rev, self.w3, self.address)
        # rien ne doit avoir ete ancre pour cet identifiant
        ledger = _ledger(self.w3, self.address)
        self.assertEqual(ledger.functions.hashOfCredentialId("VC-SUB-888").call(), b"\x00" * 32)

    def test_rpc_down(self):
        os.environ["WEB3_RPC_URL"] = "http://localhost:59999"
        try:
            res = verify_credential(self._vc("VC-F"), self.address, {self.issuer})
        finally:
            del os.environ["WEB3_RPC_URL"]
        self.assertFalse(res["valid"])
        self.assertIn("injoignable", res["reason"])


if __name__ == "__main__":
    unittest.main()