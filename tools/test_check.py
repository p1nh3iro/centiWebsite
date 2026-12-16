"""Unit tests for tools/check.py. Run from the repository root: python3 -m unittest tools/test_check.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402

OK = '<!doctype html><html lang="pt"><head><title>T</title></head><body><p>x</p></body></html>'


class ViolationTests(unittest.TestCase):
    def test_ok_page_has_no_violations(self):
        self.assertEqual(check.violations(OK), [])

    def test_inline_style_attribute_rejected(self):
        v = check.violations(OK.replace("<p>", '<p style="color:red">'))
        self.assertTrue(any("style attribute" in m for m in v), v)

    def test_event_handler_rejected(self):
        v = check.violations(OK.replace("<p>", '<p onclick="go()">'))
        self.assertTrue(any("onclick" in m for m in v), v)

    def test_uppercase_script_rejected(self):
        v = check.violations(OK.replace("<p>x</p>", "<SCRIPT>alert(1)</SCRIPT>"))
        self.assertIn("<script> is not allowed", v)

    def test_style_element_rejected(self):
        v = check.violations(OK.replace("</head>", "<style>p{color:red}</style></head>"))
        self.assertIn("<style> is not allowed", v)

    def test_other_forbidden_tags_rejected(self):
        for tag in ("iframe", "form", "object", "embed", "base"):
            with self.subTest(tag=tag):
                v = check.violations(OK.replace("<p>x</p>", f"<{tag}></{tag}>"))
                self.assertIn(f"<{tag}> is not allowed", v)

    def test_missing_title_rejected(self):
        v = check.violations('<!doctype html><html lang="pt"><body>x</body></html>')
        self.assertIn("no <title>", v)

    def test_preconnect_rejected(self):
        v = check.violations(OK.replace("</head>", '<link rel="preconnect" href="/">' "</head>"))
        self.assertTrue(any("preconnect" in m for m in v), v)


class ResolveTests(unittest.TestCase):
    def test_link_escaping_public_is_detected(self):
        target = check.resolve(check.PUBLIC / "index.html", "../../etc/passwd")
        self.assertFalse(check.inside_public(target))

    def test_absolute_link_escaping_public_is_detected(self):
        target = check.resolve(check.PUBLIC / "index.html", "/../../secret")
        self.assertFalse(check.inside_public(target))

    def test_normal_link_stays_inside(self):
        target = check.resolve(check.PUBLIC / "index.html", "/en/")
        self.assertTrue(check.inside_public(target))


if __name__ == "__main__":
    unittest.main()
