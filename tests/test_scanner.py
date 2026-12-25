import unittest

from scanner import ScanError, collect_candidates, is_in_scope, normalize_domain, report_to_csv


class DomainScopeTests(unittest.TestCase):
    def test_normalize_domain(self):
        self.assertEqual(normalize_domain(" Example.COM. "), "example.com")

    def test_reject_url(self):
        with self.assertRaises(ScanError):
            normalize_domain("https://example.com/path")

    def test_scope_is_suffix_boundary_aware(self):
        self.assertTrue(is_in_scope("api.example.com", "example.com"))
        self.assertTrue(is_in_scope("example.com", "example.com"))
        self.assertFalse(is_in_scope("example.com.evil.test", "example.com"))
        self.assertFalse(is_in_scope("notexample.com", "example.com"))

    def test_extra_hosts_must_be_in_scope(self):
        result = collect_candidates("example.com", 2, "api.example.com\nattacker.invalid", False)
        self.assertIn("api.example.com", result["candidates"])
        self.assertNotIn("attacker.invalid", result["candidates"])

    def test_csv_export_contains_header_and_host(self):
        csv_text = report_to_csv({"results": [{"host": "api.example.com", "ips": ["203.0.113.8"], "score": 80}]})
        self.assertIn("host,ips", csv_text)
        self.assertIn("api.example.com", csv_text)


if __name__ == "__main__":
    unittest.main()
