"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import copy
import unittest

from contracts.vc_credentials import (
    credential_hash, demo_holder_did, demo_issuer_key, did_key_from_public,
    issue_credential, public_from_did_key, verify_signature,
)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REQUEST = {"submission_id": "SUB-001", "review_id": "REV-001", "skill": "sql",
           "holder_did": demo_holder_did("STU-001"), "credential_id": "VC-001"}
REVIEW = {"review_id": "REV-001", "submission_id": "SUB-001", "skill": "sql", "decision": "validated"}


class VcTests(unittest.TestCase):
    def setUp(self):
        self.key = demo_issuer_key()
        self.issuer = did_key_from_public(self.key.public_key())
        self.vc = issue_credential(REQUEST, REVIEW, self.key, issued_at="2026-12-01T10:00:00Z")

    def test_did_roundtrip(self):
        pub = public_from_did_key(self.issuer)
        self.assertEqual(did_key_from_public(pub), self.issuer)

    def test_valid_vc(self):
        ok, _ = verify_signature(self.vc, {self.issuer})
        self.assertTrue(ok)

    def test_hash_is_stable(self):
        again = issue_credential(REQUEST, REVIEW, self.key, issued_at="2026-12-01T10:00:00Z")
        self.assertEqual(credential_hash(self.vc), credential_hash(again))

    def test_tampered_skill_fails(self):
        fake = copy.deepcopy(self.vc)
        fake["credentialSubject"]["skill"] = "power_bi"
        ok, reason = verify_signature(fake, {self.issuer})
        self.assertFalse(ok)
        self.assertIn("modifiee", reason)
        self.assertNotEqual(credential_hash(fake), credential_hash(self.vc))

    def test_unknown_issuer_fails(self):
        other = did_key_from_public(Ed25519PrivateKey.generate().public_key())
        ok, reason = verify_signature(self.vc, {other})
        self.assertFalse(ok)
        self.assertIn("non reconnu", reason)

    def test_no_issue_without_validation(self):
        with self.assertRaises(PermissionError):
            issue_credential(REQUEST, {**REVIEW, "decision": "pending"}, self.key)

    def test_no_issue_for_other_skill(self):
        with self.assertRaises(PermissionError):
            issue_credential({**REQUEST, "skill": "power_bi"}, REVIEW, self.key)

    def test_malformed_vc(self):
        ok, _ = verify_signature({"issuer": self.issuer}, {self.issuer})
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()