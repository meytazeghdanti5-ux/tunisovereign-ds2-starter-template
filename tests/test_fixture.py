"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import copy
import json
import unittest
from pathlib import Path

from contracts.vc_credentials import credential_hash, verify_signature

FIXTURE = Path(__file__).resolve().parent.parent / "contracts" / "fixtures" / "vc-001.json"
ISSUER = "did:key:z6Mkh2mAdJHh6sUDd2meKWAoUzwk2QWKM8goHnwdyuXk16T9"
EXPECTED_HASH = "0xdd6f3498d33210d9359336b7582c6ab4b2ff8409dbfee044aa5bf407eb1c82e0"


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.vc = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_fixture_is_verifiable(self):
        ok, reason = verify_signature(self.vc, {ISSUER})
        self.assertTrue(ok, reason)
        self.assertEqual(credential_hash(self.vc), EXPECTED_HASH)

    def test_fixture_modified_skill_fails(self):
        fake = copy.deepcopy(self.vc)
        fake["credentialSubject"]["skill"] = "power_bi"
        ok, _ = verify_signature(fake, {ISSUER})
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()