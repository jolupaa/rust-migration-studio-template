import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".migration/scripts"))
import catalog


class CatalogTest(unittest.TestCase):
    def test_first_party_clients_and_lock(self):
        summary = catalog.validate(ROOT)
        self.assertEqual(summary["skills"], 19)
        self.assertEqual(summary["roles"], 6)
        self.assertIn("rewrite-typescript", summary["optional_packs"])

    def test_preview_and_bad_checksum_leave_no_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(catalog, "fetch", return_value=b"other bytes") as fetch:
                report = catalog.prepare_pack(root, ROOT, "rewrite-typescript", False)
                self.assertTrue(report["artifacts"])
                fetch.assert_not_called()
                with self.assertRaisesRegex(ValueError, "checksum"):
                    catalog.prepare_pack(root, ROOT, "rewrite-typescript", True)
            self.assertEqual(list(root.iterdir()), [])
