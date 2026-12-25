"""Tests for build-report.py. Needs Pillow: uv run --with pillow python tests/test_build_report.py"""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build-report.py"
GOOD = {"hook": "Stop <b>scrolling</b>", "hook_type": "Spoken", "content_format": "Talking Head",
        "breakdown": "b", "why": "w", "transcript": "</script><script>alert(1)</script> {{CARDS}}"}


def pick(rank, **extra):
    return {"rank": rank, "job_dir": f"{rank}_a", "handle": "a", "url": "https://www.instagram.com/p/x/",
            "format": "Reel", "likes": 1000, "comments": 5, "posted": "2026-06-03T10:00:00+00:00", "caption": "cap",
            "median_likes": 100, "baseline_posts": 6, "thin_baseline": False, "breakout": 10.0, **extra}


@unittest.skipIf(Image is None, "Pillow is not installed")
class Report(unittest.TestCase):
    def build(self, picks, posts, pattern="Pattern here"):
        spec = importlib.util.spec_from_file_location("build_report", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        root = Path(tempfile.mkdtemp())
        run = root / "2026-06-05_165301"
        for p, content in zip(picks, posts):
            job = run / p["job_dir"]
            job.mkdir(parents=True)
            for i in (1, 2):
                Image.new("RGB", (1080, 1920)).save(job / f"frame_{i}.jpg")
            if content is not None:
                (job / "post.json").write_text(content if isinstance(content, str) else json.dumps(content))
        (run / "selection.json").write_text(json.dumps(
            {"handles": ["a"], "scraped": 6, "rank_by": "likes", "picks": picks}))
        (run / "pattern.txt").write_text(pattern)
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(module.main([str(run), "--out-dir", str(root / "out")]), 0)
        return (root / "out" / "IG-Competitor-Research_2026-06-05_165301.html").read_text(), errors.getvalue()

    def test_card_has_every_figure_and_embedded_media(self):
        page, errors = self.build([pick(1)], [GOOD])
        for expected in ("1,000", "10&times; breakout", "Jun 3, 2026", "Pattern here", "1 / 2", "data:image/jpeg;base64,"):
            self.assertIn(expected, page)
        self.assertEqual(errors, "")
        self.assertNotIn("cdninstagram", page)

    def test_scraped_text_is_escaped_and_never_treated_as_a_template(self):
        page, _ = self.build([pick(1)], [GOOD])
        self.assertNotIn("alert(1)</script>", page)
        self.assertNotIn("<b>scrolling", page)
        self.assertEqual(page.count("<article"), 1)

    def test_missing_and_malformed_breakdowns_still_render(self):
        page, errors = self.build([pick(1), pick(2), pick(3), pick(4)], [None, "{bad", {"hook": "x"}, GOOD])
        self.assertEqual(page.count("<article"), 4)
        self.assertEqual(errors.count("MISSING #"), 3)

    def test_half_an_emoji_does_not_lose_the_report(self):
        page, _ = self.build([pick(1)], ['{"hook":"x \\ud83d","hook_type":"a","content_format":"b","breakdown":"c","why":"d"}'])
        self.assertIn("<article", page)

    def test_hidden_likes_and_thin_baselines_are_not_dressed_up(self):
        page, _ = self.build([pick(1, likes=None, breakout=None), pick(2, thin_baseline=True, baseline_posts=2)], [GOOD, GOOD])
        self.assertIn("Likes hidden", page)
        self.assertIn("only 2 post(s)", page)
        self.assertNotIn('class="chip hot"', page)


if __name__ == "__main__":
    unittest.main()
