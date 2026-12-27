"""Tests for rank-and-select.py. No network.

REEL_LIKES rebuilds the run shown in the demo this skill is based on (16 posts,
3 handles, 8 picks) so the ranking and breakout figures can be checked against
a known-good table.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "rank-and-select.py"
spec = importlib.util.spec_from_file_location("rank_and_select", SCRIPT)
rs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rs)

CDN = "https://scontent-lga3-2.cdninstagram.com/"
REEL_LIKES = {
    "thesamueljohnston": [3727, 1904, 1584, 900, 700],
    "zeemallick": [2177, 375, 293, 200, 175, 150, 120, 100, 90],
    "jcharlesofficial": [844, 235],
}


def post(owner, likes, code, comments=0, kind="Video", ts="2026-06-03T10:00:00.000Z", **extra):
    base = {
        "ownerUsername": owner, "likesCount": likes, "commentsCount": comments, "shortCode": code,
        "type": kind, "timestamp": ts, "caption": f"caption {code}", "displayUrl": CDN + "cover.jpg",
    }
    media = {"videoUrl": CDN + "v.mp4"} if kind == "Video" else {}
    return {**base, **media, **extra}


def reel_dataset():
    return [post(o, n, f"{o[:3]}{i}") for o, likes in REEL_LIKES.items() for i, n in enumerate(likes)]


class Ranking(unittest.TestCase):
    def test_reproduces_the_demo_table(self):
        result = rs.select(reel_dataset(), per_handle=3)
        got = [(p["handle"], p["likes"], p["breakout"]) for p in result["picks"]]
        self.assertEqual(got, [
            ("thesamueljohnston", 3727, 2.4), ("zeemallick", 2177, 12.4),
            ("thesamueljohnston", 1904, 1.2), ("thesamueljohnston", 1584, 1.0),
            ("jcharlesofficial", 844, 1.6), ("zeemallick", 375, 2.1),
            ("zeemallick", 293, 1.7), ("jcharlesofficial", 235, 0.4),
        ])
        self.assertEqual(result["scraped"], 16)

    def test_comments_break_ties_and_hidden_likes_rank_last(self):
        items = [post("a", -1, "hid", comments=999), post("a", 10, "lo", comments=1), post("a", 10, "hi", comments=5)]
        picks = rs.select(items)["picks"]
        self.assertEqual([p["shortcode"] for p in picks], ["hi", "lo", "hid"])
        self.assertIsNone(picks[2]["likes"])
        self.assertIsNone(picks[2]["breakout"])

    def test_rank_by_breakout_surfaces_small_accounts(self):
        items = [post("big", n, f"b{n}") for n in (9000, 8000, 7000)] + [post("small", n, f"s{n}") for n in (500, 50, 40)]
        self.assertEqual(rs.select(items, rank_by="breakout")["picks"][0]["handle"], "small")

    def test_thin_baseline_is_flagged(self):
        picks = {p["handle"]: p for p in rs.select(reel_dataset())["picks"]}
        self.assertTrue(picks["jcharlesofficial"]["thin_baseline"])
        self.assertFalse(picks["zeemallick"]["thin_baseline"])

    def test_zero_median_gives_no_breakout(self):
        self.assertIsNone(rs.select([post("a", 0, "x"), post("a", 0, "y")])["picks"][0]["breakout"])

    def test_window_limits_picks_but_not_the_baseline(self):
        now = datetime(2026, 6, 5, tzinfo=timezone.utc)
        old = [post("a", 100, f"o{i}", ts="2026-05-10T00:00:00.000Z") for i in range(5)]
        result = rs.select(old + [post("a", 1000, "new")], days=7, now=now)
        self.assertEqual([(p["shortcode"], p["breakout"]) for p in result["picks"]], [("new", 10.0)])


class Cleaning(unittest.TestCase):
    def test_stray_collab_posts_are_dropped_and_reported(self):
        items = [post("nasa", 5, "n1"), post("spherevegas", 99, "s1")]
        result = rs.select(items, expect=["NASA", "quiet"])
        self.assertEqual([p["handle"] for p in result["picks"]], ["nasa"])
        self.assertEqual([s["handle"] for s in result["strays"]], ["spherevegas"])
        self.assertEqual(result["missing"], ["quiet"])

    def test_duplicates_and_error_rows_are_ignored(self):
        items = [post("a", 1, "x"), post("a", 1, "x"), {"error": "not_found"}, "junk"]
        self.assertEqual(rs.select(items)["scraped"], 1)

    def test_path_like_handles_never_reach_the_filesystem(self):
        self.assertEqual(rs.select([post("../../etc", 1, "x"), post("a", 1, "../x")])["picks"], [])

    def test_only_instagram_cdn_urls_are_kept(self):
        for bad in ("http://169.254.169.254/x", "file:///etc/passwd", "https://evil.test/a.cdninstagram.com",
                    "https://cdninstagram.com.evil.test/a", CDN + "a\nurl=x"):
            pick = rs.select([post("a", 1, "x", videoUrl=bad)])["picks"][0]
            self.assertIsNone(pick["video_url"], bad)

    def test_unwraps_the_shapes_connectors_return(self):
        items = [post("a", 1, "x")]
        shapes = [items, {"items": items}, {"data": {"items": items}},
                  {"results": [{"response": {"data": {"items": items}}}]},
                  [{"type": "text", "text": json.dumps({"items": items})}]]
        for shape in shapes:
            self.assertEqual(rs.unwrap(shape), items)

    def test_unknown_shape_is_an_error(self):
        with self.assertRaises(rs.DatasetError):
            rs.unwrap({"nope": 1})


class Carousels(unittest.TestCase):
    def test_slides_from_images_or_child_posts(self):
        urls = [CDN + "1.jpg", CDN + "2.jpg"]
        for extra in ({"images": urls}, {"childPosts": [{"displayUrl": u} for u in urls]}):
            pick = rs.select([post("a", 1, "x", kind="Sidecar", **extra)])["picks"][0]
            self.assertEqual((pick["format"], pick["image_urls"], pick["slides_complete"]), ("Carousel", urls, True))

    def test_cover_only_carousel_is_marked_incomplete(self):
        pick = rs.select([post("a", 1, "x", kind="Sidecar")])["picks"][0]
        self.assertEqual((len(pick["image_urls"]), pick["slides_complete"]), (1, False))


class CommandLine(unittest.TestCase):
    def run_cli(self, items, *args):
        root = Path(tempfile.mkdtemp())
        (root / "dataset.json").write_text(json.dumps(items))
        done = subprocess.run([sys.executable, str(SCRIPT), str(root / "dataset.json"), str(root / "run"), *args],
                              capture_output=True, text=True)
        return root / "run", done

    def test_writes_selection_and_job_dirs(self):
        run, done = self.run_cli(reel_dataset())
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("16 posts scraped across 3 handle(s) -> 8 picks", done.stdout)
        first = json.loads((run / "selection.json").read_text())["picks"][0]
        self.assertEqual((run / first["job_dir"] / "videourl.txt").read_text().strip(), CDN + "v.mp4")

    def test_half_an_emoji_in_a_caption_does_not_waste_the_scrape(self):
        self.assertEqual(self.run_cli([post("a", 1, "x", caption="hi \ud83d")])[1].returncode, 0)

    def test_count_mismatch_fails(self):
        _, done = self.run_cli(reel_dataset(), "--expect-count", "20")
        self.assertEqual(done.returncode, 1)
        self.assertIn("16", done.stderr)

    def test_nothing_to_rank_fails(self):
        self.assertEqual(self.run_cli([])[1].returncode, 1)


if __name__ == "__main__":
    unittest.main()
