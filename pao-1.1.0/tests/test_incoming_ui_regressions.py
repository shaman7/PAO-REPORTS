from pathlib import Path
import unittest

class IncomingUiRegressionTests(unittest.TestCase):
    def test_incoming_counts_are_numbers_not_array_lengths(self):
        source = Path("application/pao/web/static/js/views2.js").read_text(encoding="utf-8")
        self.assertNotIn("(p.files || []).length", source)
        self.assertNotIn("(p.archives || []).length", source)
        self.assertIn("Number(p.files ?? p.files_count ?? 0)", source)
        self.assertIn("Number(p.archives ?? p.zips ?? 0)", source)

    def test_copy_status_uses_real_summary_fields(self):
        source = Path("application/pao/web/static/js/views2.js").read_text(encoding="utf-8")
        self.assertIn("p.copied ?? 0", source)
        self.assertIn("p.already_present ?? 0", source)
        self.assertIn("p.errors ?? 0", source)

if __name__ == "__main__":
    unittest.main()
