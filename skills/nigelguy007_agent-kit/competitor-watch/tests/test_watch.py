import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import watch  # noqa: E402

PAGE_V1 = """<html><head><title>Pricing</title><style>.x{color:red}</style><script>var t=1;</script></head>
<body><nav>Home Pricing Blog</nav><h1>Simple pricing</h1><p>Starter   plan: $29/month</p>
<p>Pro plan: $79/month</p><footer>&copy; 2025 Acme Inc. All rights reserved.</footer></body></html>"""
PAGE_V2 = PAGE_V1.replace("$79/month", "$99/month").replace("&copy; 2025", "&copy; 2026").replace(
    "</body>", "<p>New: Team plan for 5 seats</p></body>")


class TextExtractionTests(unittest.TestCase):
    def test_drops_scripts_styles_and_collapses_whitespace(self):
        lines = watch.html_to_lines(PAGE_V1)
        self.assertIn("Starter plan: $29/month", lines)
        self.assertFalse(any("color:red" in l or "var t" in l for l in lines))


class DiffTests(unittest.TestCase):
    def test_reports_price_and_new_line_and_ignores_copyright(self):
        d = watch.diff_lines(watch.html_to_lines(PAGE_V1), watch.html_to_lines(PAGE_V2))
        self.assertIn("Pro plan: $99/month", d["added"])
        self.assertIn("Pro plan: $79/month", d["removed"])
        self.assertIn("New: Team plan for 5 seats", d["added"])
        self.assertFalse(any("2026" in l for l in d["added"]))
        self.assertEqual(d["cosmetic_ignored"], 2)

    def test_identical_pages_have_no_changes(self):
        lines = watch.html_to_lines(PAGE_V1)
        d = watch.diff_lines(lines, list(lines))
        self.assertEqual((d["added"], d["removed"]), ([], []))

    def test_reordered_lines_are_not_reported_as_changes(self):
        d = watch.diff_lines(["a plan", "b plan"], ["b plan", "a plan"])
        self.assertEqual((d["added"], d["removed"]), ([], []))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(tempfile.mkdtemp())

    def test_first_snapshot_then_change(self):
        url = "https://acme.example/pricing"
        r1 = watch.record(self.state, "Acme", url, watch.html_to_lines(PAGE_V1), "2026-11-01T0900Z")
        self.assertEqual(r1["status"], "first_snapshot")
        r2 = watch.record(self.state, "Acme", url, watch.html_to_lines(PAGE_V2), "2026-11-08T0900Z")
        self.assertEqual(r2["status"], "changed")
        self.assertEqual(r2["previous"], "2026-11-01T0900Z")
        r3 = watch.record(self.state, "Acme", url, watch.html_to_lines(PAGE_V2), "2026-11-15T0900Z")
        self.assertEqual(r3["status"], "no_change")

    def test_snapshot_path_is_safe_for_odd_urls(self):
        p = watch.page_dir(self.state, "Acme / Co", "https://acme.example/a b?x=1&y=../../etc")
        self.assertTrue(str(p.resolve()).startswith(str(self.state.resolve())))


class ConfigTests(unittest.TestCase):
    def write(self, data):
        p = Path(tempfile.mkdtemp()) / "competitors.json"
        p.write_text(json.dumps(data))
        return p

    def test_valid_config_loads(self):
        cfg = watch.load_config(self.write({"competitors": [{"name": "Acme", "pages": ["https://acme.example/pricing"]}]}))
        self.assertEqual(cfg[0]["name"], "Acme")

    def test_rejects_non_http_urls_and_missing_pages(self):
        with self.assertRaises(watch.ConfigError):
            watch.load_config(self.write({"competitors": [{"name": "Acme", "pages": ["file:///etc/passwd"]}]}))
        with self.assertRaises(watch.ConfigError):
            watch.load_config(self.write({"competitors": [{"name": "Acme", "pages": []}]}))


class FetchTests(unittest.TestCase):
    def test_respects_robots_disallow(self):
        with mock.patch.object(watch, "robots_allows", return_value=False):
            result = watch.fetch_lines("https://acme.example/pricing")
        self.assertEqual(result["error"], "blocked by robots.txt")

    def test_network_error_is_reported_not_raised(self):
        with mock.patch.object(watch, "robots_allows", return_value=True), \
             mock.patch.object(watch.urllib.request, "urlopen", side_effect=OSError("down")):
            result = watch.fetch_lines("https://acme.example/pricing")
        self.assertIn("down", result["error"])


def _http_error(code):
    return watch.urllib.error.HTTPError("https://acme.example/robots.txt", code, "x", {}, None)


def _robots_response(text):
    response = mock.MagicMock()
    response.read.return_value = text.encode()
    response.__enter__.return_value = response
    return response


class RobotsTests(unittest.TestCase):
    url = "https://acme.example/pricing"

    def check(self, **kwargs):
        with mock.patch.object(watch.urllib.request, "urlopen", **kwargs) as opened:
            result = watch.robots_allows(self.url)
        return result, opened

    def test_sends_our_user_agent(self):
        _, opened = self.check(return_value=_robots_response("User-agent: *\nAllow: /\n"))
        request = opened.call_args[0][0]
        self.assertEqual(request.get_header("User-agent"), watch.USER_AGENT)

    def test_allow_and_disallow_rules_are_followed(self):
        self.assertTrue(self.check(return_value=_robots_response("User-agent: *\nDisallow: /api/\n"))[0])
        self.assertFalse(self.check(return_value=_robots_response("User-agent: *\nDisallow: /\n"))[0])

    def test_missing_or_forbidden_robots_means_no_rules(self):
        for code in (403, 404, 410):
            self.assertTrue(self.check(side_effect=_http_error(code))[0], code)

    def test_server_error_or_rate_limit_is_unknown_not_allowed(self):
        for code in (429, 500, 503):
            with self.assertRaises(watch.RobotsUnavailable):
                self.check(side_effect=_http_error(code))

    def test_unknown_robots_is_reported_as_error_by_fetch(self):
        with mock.patch.object(watch, "robots_allows", side_effect=watch.RobotsUnavailable("503")):
            result = watch.fetch_lines(self.url)
        self.assertIn("robots.txt could not be checked", result["error"])


class ThinPageTests(unittest.TestCase):
    def _fake_response(self, html):
        response = mock.MagicMock()
        response.read.return_value = html.encode()
        response.headers.get_content_charset.return_value = "utf-8"
        response.headers.get_content_type.return_value = "text/html"
        response.__enter__.return_value = response
        return response

    def test_thin_page_is_kept_with_warning(self):
        with mock.patch.object(watch, "robots_allows", return_value=True), \
             mock.patch.object(watch.urllib.request, "urlopen", return_value=self._fake_response("<h1>Hi</h1><p>Short page</p>")):
            result = watch.fetch_lines("https://acme.example/")
        self.assertEqual(result["lines"], ["Hi", "Short page"])
        self.assertIn("JavaScript", result["warning"])

    def test_empty_page_is_an_error(self):
        with mock.patch.object(watch, "robots_allows", return_value=True), \
             mock.patch.object(watch.urllib.request, "urlopen", return_value=self._fake_response("<div id='app'></div><script>x()</script>")):
            result = watch.fetch_lines("https://acme.example/")
        self.assertIn("error", result)


class RunTests(unittest.TestCase):
    def test_run_uses_imported_text_and_writes_changes_file(self):
        state = Path(tempfile.mkdtemp())
        cfgp = Path(tempfile.mkdtemp()) / "c.json"
        cfgp.write_text(json.dumps({"competitors": [{"name": "Acme", "pages": ["https://acme.example/pricing"]}]}))
        with mock.patch.object(watch, "fetch_lines", return_value={"lines": watch.html_to_lines(PAGE_V1)}):
            watch.run(cfgp, state, stamp="2026-11-01T0900Z")
        with mock.patch.object(watch, "fetch_lines", return_value={"lines": watch.html_to_lines(PAGE_V2)}):
            out = watch.run(cfgp, state, stamp="2026-11-08T0900Z")
        self.assertEqual(out["summary"]["changed"], 1)
        self.assertTrue((state / "changes-2026-11-08T0900Z.json").exists())


if __name__ == "__main__":
    unittest.main()
