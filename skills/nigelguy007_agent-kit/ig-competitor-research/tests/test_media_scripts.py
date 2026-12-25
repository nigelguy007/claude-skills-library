"""Tests for the shell scripts, with fake curl, yt-dlp and uv on PATH. Needs ffmpeg."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
FAKES = {
    # Copies $FIXTURE to the -o path, or fails when FAKE_CURL=fail.
    "curl": '[ "$FAKE_CURL" = fail ] && exit 22\nwhile [ $# -gt 0 ]; do [ "$1" = -o ] && cp "$FIXTURE" "$2"; last=$1; shift; done\n'
            '[ "$FAKE_CURL" = dropped ] && exit 28\n[ "$last" != https://a/bad ]',
    "yt-dlp": 'echo x >> "$CALLS"\nif [ -n "$SLIDES" ]; then printf "$SLIDES"; exit 0; fi\n'
              '[ -n "$YT_FIXTURE" ] || exit 1\nwhile [ $# -gt 0 ]; do [ "$1" = -o ] && cp "$YT_FIXTURE" "$2"; shift; done',
    "uv": 'echo "language: en" >&2\n[ "$FAKE_UV" = fail ] && exit 1\necho hello world',
}


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is not installed")
class MediaScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = Path(tempfile.mkdtemp())
        cls.video, cls.silent = cls.shared / "v.mp4", cls.shared / "s.mp4"
        picture = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=90x160:r=10:d=8"]
        subprocess.run([*picture, "-f", "lavfi", "-i", "sine=d=8", "-shortest", str(cls.video)], check=True)
        subprocess.run([*picture, str(cls.silent)], check=True)
        for name, body in FAKES.items():
            path = cls.shared / name
            path.write_text("#!/usr/bin/env bash\n" + body + "\n")
            path.chmod(0o755)

    def setUp(self):
        self.job = Path(tempfile.mkdtemp())

    def run_script(self, name, *args, **env):
        base = {"PATH": f"{self.shared}:{os.environ['PATH']}", "HOME": str(self.job), "RETRY_WAIT": "0",
                "FIXTURE": str(self.video), "CALLS": str(self.job / "calls")}
        done = subprocess.run(["bash", str(SCRIPTS / name), str(self.job), "https://www.instagram.com/p/x/", *args],
                              env={**base, **env}, capture_output=True, text=True)
        return done, (self.job / "status.txt").read_text()

    def count(self, pattern):
        return len(list(self.job.glob(pattern)))

    def test_reel_gives_five_frames_and_a_transcript(self):
        (self.job / "videourl.txt").write_text("https://a.cdninstagram.com/v\n")
        done, status = self.run_script("reel-breakdown.sh")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("video: cdn", status)
        self.assertEqual(self.count("frame_*.jpg"), 5)
        self.assertEqual((self.job / "transcript.txt").read_text().strip(), "hello world")

    def test_expired_link_falls_back_to_yt_dlp(self):
        (self.job / "videourl.txt").write_text("https://a.cdninstagram.com/v\n")
        _, status = self.run_script("reel-breakdown.sh", FAKE_CURL="fail", YT_FIXTURE=str(self.video))
        self.assertIn("video: yt-dlp", status)

    def test_dropped_transfer_is_not_mistaken_for_the_whole_reel(self):
        (self.job / "videourl.txt").write_text("https://a.cdninstagram.com/v\n")
        _, status = self.run_script("reel-breakdown.sh", FAKE_CURL="dropped", YT_FIXTURE=str(self.video))
        self.assertIn("video: yt-dlp", status)

    def test_unavailable_reel_fails_loudly(self):
        done, status = self.run_script("reel-breakdown.sh", FAKE_CURL="fail")
        self.assertEqual(done.returncode, 1)
        self.assertIn("video: FAILED", status)

    def test_no_audio_is_not_reported_as_a_failure(self):
        _, status = self.run_script("reel-breakdown.sh", YT_FIXTURE=str(self.silent))
        self.assertIn("no audio track", status)

    def test_video_only_stream_gets_its_sound_from_yt_dlp(self):
        (self.job / "videourl.txt").write_text("https://a.cdninstagram.com/v\n")
        _, status = self.run_script("reel-breakdown.sh", FIXTURE=str(self.silent), YT_FIXTURE=str(self.video))
        self.assertIn("video: cdn", status)
        self.assertIn("2 words", status)

    def test_video_only_stream_is_never_called_silent_when_sound_is_unreachable(self):
        (self.job / "videourl.txt").write_text("https://a.cdninstagram.com/v\n")
        _, status = self.run_script("reel-breakdown.sh", FIXTURE=str(self.silent))
        self.assertIn("transcript: FAILED", status)
        self.assertNotIn("no audio track", status)

    def test_transcriber_failure_is_reported(self):
        _, status = self.run_script("reel-breakdown.sh", YT_FIXTURE=str(self.video), FAKE_UV="fail")
        self.assertIn("transcript: FAILED", status)

    def test_listed_slides_are_downloaded_without_yt_dlp(self):
        (self.job / "imageurls.txt").write_text("https://a/1\nhttps://a/2\n")
        done, status = self.run_script("fetch-images.sh", "carousel")
        self.assertEqual((done.returncode, self.count("slide_*.jpg")), (0, 2))
        self.assertFalse((self.job / "calls").exists())

    def test_cover_only_carousel_recovers_its_slides(self):
        (self.job / "imageurls.txt").write_text("https://a/cover\n")
        _, status = self.run_script("fetch-images.sh", "carousel", SLIDES="https://a/1\\nhttps://a/2\\nhttps://a/3\\n")
        self.assertEqual(self.count("slide_*.jpg"), 3)
        self.assertNotIn("COVER ONLY", status)

    def test_cover_only_is_reported_after_three_tries(self):
        (self.job / "imageurls.txt").write_text("https://a/cover\n")
        done, status = self.run_script("fetch-images.sh", "carousel")
        self.assertEqual((done.returncode, (self.job / "calls").read_text().count("x")), (0, 3))
        self.assertIn("COVER ONLY", status)

    def test_partly_downloaded_carousel_is_reported(self):
        (self.job / "imageurls.txt").write_text("https://a/1\nhttps://a/bad\n")
        done, status = self.run_script("fetch-images.sh", "carousel")
        self.assertEqual((done.returncode, self.count("slide_*.jpg")), (0, 1))
        self.assertIn("slides: FAILED for 1 of 2", status)

    def test_no_images_fails(self):
        (self.job / "imageurls.txt").write_text("https://a/1\n")
        self.assertNotEqual(self.run_script("fetch-images.sh", FAKE_CURL="fail")[0].returncode, 0)


if __name__ == "__main__":
    unittest.main()
