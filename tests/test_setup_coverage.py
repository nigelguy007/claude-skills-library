"""Tests for scripts/setup_coverage.sh.

The script is run for real, but with a fake `python3` first (and alone) on PATH,
so nothing is installed. The fake records each pip call and reports whatever
versions the test says are installed.

    python3 -m unittest discover -s tests
"""
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "setup_coverage.sh"
BASH = shutil.which("bash") or "/bin/bash"

# Uses shell builtins only, so it runs with nothing else on PATH.
FAKE_PYTHON3 = """#!{bash}
state="$FAKE_STATE"
if [ "$1" = "-c" ]; then
  shift 2
  if [ $# -eq 0 ]; then
    version="3.13"
    if [ -f "$state/python-version" ]; then
      version=""
      read -r version < "$state/python-version"
    fi
    [ -f "$state/python-is-chatty" ] && echo "a notice python3 printed first"
    echo "$version"
    exit 0
  fi
  out=""
  for dist in "$@"; do
    [ -f "$state/version-$dist" ] || exit 1
    read -r version < "$state/version-$dist"
    out="$out $version"
  done
  echo "${{out# }}"
  exit 0
fi
if [ "$1" = "-m" ] && [ "$2" = "pip" ]; then
  echo "$*" >> "$state/pip-calls"
  if [ -f "$state/pip-refuses" ]; then
    echo "some earlier pip output"
    echo "error: externally-managed-environment" >&2
    echo "hint: See PEP 668 for the detailed specification." >&2
    exit 1
  fi
  if [ -f "$state/pip-finds-no-match" ]; then
    echo "ERROR: Could not find a version that satisfies the requirement coverage==9 (from versions: 1.0, 2.0, 3.0)" >&2
    echo "ERROR: No matching distribution found for coverage==9" >&2
    exit 1
  fi
  if [ -f "$state/pip-is-missing" ]; then
    echo "/usr/bin/python3: No module named pip" >&2
    exit 1
  fi
  if [ -f "$state/pip-rambles" ]; then
    line="ERROR: "
    for _ in 1 2 3 4 5 6 7 8 9 10; do line="$line$line"; done
    echo "$line" >&2
    exit 1
  fi
  for arg in "$@"; do
    case "$arg" in *==*) echo "${{arg#*==}}" > "$state/version-${{arg%%==*}}" ;; esac
  done
  exit 0
fi
exit 2
"""

# The real interpreter answers the version check; only pip is faked.
REAL_PYTHON3_FAKE_PIP = """#!{bash}
if [ "$1" = "-m" ] && [ "$2" = "pip" ]; then
  echo "$*" >> "$FAKE_STATE/pip-calls"
  exit 0
fi
exec "{python}" "$@"
"""


# The newest coverage that supports each Python (from PyPI), and the pytest-cov that fits them all.
COVERAGE_FOR = {"3.9": "7.10.7", "3.10": "7.16.2", "3.11": "7.18.0", "3.13": "7.18.0", "3.14": "7.18.0", "4.0": "7.18.0"}
PYTEST_COV = "7.1.0"


class SetupCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.bin = self.tmp / "bin"
        self.state = self.tmp / "state"
        self.bin.mkdir()
        self.state.mkdir()
        fake = self.bin / "python3"
        fake.write_text(FAKE_PYTHON3.format(bash=BASH))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        self.coverage = COVERAGE_FOR["3.13"]
        self.pytest_cov = PYTEST_COV

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def already_installed(self, **versions: str) -> None:
        for dist, version in versions.items():
            (self.state / ("version-" + dist.replace("_", "-"))).write_text(version + "\n")

    def run_script(self, env: Optional[Dict[str, str]] = None, path: Optional[Path] = None) -> subprocess.CompletedProcess:
        full_env = {"PATH": str(path or self.bin), "FAKE_STATE": str(self.state), "HOME": str(self.tmp)}
        full_env.update(env or {})
        return subprocess.run([BASH, str(SCRIPT)], env=full_env, capture_output=True, text=True, timeout=30)

    def pip_calls(self) -> List[str]:
        log = self.state / "pip-calls"
        return log.read_text().splitlines() if log.exists() else []

    def test_installs_both_pinned_versions_into_python3(self) -> None:
        # Act
        result = self.run_script()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.pip_calls()
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0].startswith("-m pip install "), calls[0])
        self.assertIn("coverage==" + self.coverage, calls[0].split())
        self.assertIn("pytest-cov==" + self.pytest_cov, calls[0].split())
        # Bounded, so an unreachable index cannot stall a session start.
        self.assertIn("--retries", calls[0].split())
        self.assertIn("--timeout", calls[0].split())

    def test_never_overrides_a_system_managed_python(self) -> None:
        self.run_script()

        self.assertNotIn("--break-system-packages", " ".join(self.pip_calls()))

    def test_skips_pip_when_both_pins_are_already_installed(self) -> None:
        self.already_installed(coverage=self.coverage, pytest_cov=self.pytest_cov)

        result = self.run_script()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.pip_calls(), [])
        self.assertIn("already installed", result.stdout)

    def test_a_second_run_does_not_call_pip_again(self) -> None:
        self.run_script()

        self.run_script()

        self.assertEqual(len(self.pip_calls()), 1)

    def test_installs_when_one_of_them_is_at_another_version(self) -> None:
        self.already_installed(coverage="7.0.0", pytest_cov=self.pytest_cov)

        result = self.run_script()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.pip_calls()), 1)

    def test_skip_coverage_does_nothing(self) -> None:
        result = self.run_script(env={"SKIP_COVERAGE": "1"})

        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.pip_calls(), [])
        self.assertEqual(result.stdout + result.stderr, "")

    def test_version_overrides_reach_pip(self) -> None:
        result = self.run_script(env={"COVERAGE_VERSION": "7.10.6", "PYTEST_COV_VERSION": "7.0.0"})

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("coverage==7.10.6", self.pip_calls()[0].split())
        self.assertIn("pytest-cov==7.0.0", self.pip_calls()[0].split())

    def test_a_refused_install_warns_with_pips_reason_and_still_exits_zero(self) -> None:
        # install.sh runs under `set -e`: a non-zero exit here would stop the skills installing.
        (self.state / "pip-refuses").write_text("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0)
        self.assertIn("warning:", result.stderr)
        self.assertIn("externally-managed-environment", result.stderr)
        self.assertNotIn("hint:", result.stderr)
        self.assertIn("SKIP_COVERAGE=1", result.stderr)

    def test_an_unavailable_version_is_reported_by_pips_verdict_not_its_version_list(self) -> None:
        # What an older python3 gets: the pinned coverage has no release for it.
        (self.state / "pip-finds-no-match").write_text("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0)
        self.assertIn("No matching distribution found", result.stderr)
        self.assertNotIn("from versions", result.stderr)

    def test_a_very_long_pip_error_is_cut_short(self) -> None:
        (self.state / "pip-rambles").write_text("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stderr.splitlines()), 1)
        self.assertLess(len(result.stderr), 500)

    def test_a_python3_without_pip_is_reported_from_pips_last_line(self) -> None:
        (self.state / "pip-is-missing").write_text("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0)
        self.assertIn("No module named pip", result.stderr)

    def test_a_broken_python3_warns_and_exits_zero(self) -> None:
        broken = self.tmp / "broken"
        broken.mkdir()
        fake = broken / "python3"
        fake.write_text("#!%s\nexit 134\n" % BASH)
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

        result = self.run_script(path=broken)

        self.assertEqual(result.returncode, 0)
        self.assertIn("warning:", result.stderr)

    def test_the_version_check_runs_on_a_real_interpreter(self) -> None:
        # Arrange: the real python3 answers; whatever it has installed, the check must not blow up.
        real = self.tmp / "real"
        real.mkdir()
        fake = real / "python3"
        fake.write_text(REAL_PYTHON3_FAKE_PIP.format(bash=BASH, python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)

        result = self.run_script(path=real)

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        skipped = "already installed" in result.stdout
        self.assertNotEqual(skipped, len(self.pip_calls()) == 1, result.stdout)

    def python_is(self, version: str) -> None:
        (self.state / "python-version").write_text(version + "\n" if version else "")

    def test_each_python_gets_the_newest_coverage_that_supports_it(self) -> None:
        for python, coverage in COVERAGE_FOR.items():
            with self.subTest(python=python):
                for leftover in self.state.iterdir():
                    leftover.unlink()
                self.python_is(python)

                result = self.run_script()

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len(self.pip_calls()), 1)
                self.assertIn("coverage==" + coverage, self.pip_calls()[0].split())
                self.assertIn("pytest-cov==" + PYTEST_COV, self.pip_calls()[0].split())

    def test_a_notice_printed_before_the_version_does_not_change_the_pin(self) -> None:
        self.python_is("3.9")
        (self.state / "python-is-chatty").write_text("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("coverage==" + COVERAGE_FOR["3.9"], self.pip_calls()[0].split())

    def test_a_python_older_than_3_9_is_skipped_without_calling_pip(self) -> None:
        for python in ("3.8", "3.6", "2.7"):
            with self.subTest(python=python):
                self.python_is(python)

                result = self.run_script()

                self.assertEqual(result.returncode, 0)
                self.assertEqual(self.pip_calls(), [])
                self.assertIn("3.9 or newer", result.stderr)
                self.assertIn(python, result.stderr)

    def test_explicit_pins_are_honoured_on_an_old_python(self) -> None:
        self.python_is("3.8")

        result = self.run_script(env={"COVERAGE_VERSION": "7.6.1", "PYTEST_COV_VERSION": "5.0.0"})

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("coverage==7.6.1", self.pip_calls()[0].split())
        self.assertIn("pytest-cov==5.0.0", self.pip_calls()[0].split())

    def test_a_python3_that_cannot_report_its_version_is_skipped(self) -> None:
        self.python_is("")

        result = self.run_script()

        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.pip_calls(), [])
        self.assertIn("did not report its version", result.stderr)

    def test_a_machine_without_python3_warns_and_exits_zero(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()

        result = self.run_script(path=empty)

        self.assertEqual(result.returncode, 0)
        self.assertIn("python3 not found", result.stderr)
        self.assertEqual(self.pip_calls(), [])

    def test_install_sh_runs_it(self) -> None:
        install = (REPO / "install.sh").read_text()

        line = 'bash "${SCRIPT_DIR}/scripts/setup_coverage.sh"'
        self.assertIn(line, install)
        # `exec` replaces the shell, so anything after the first one never runs.
        self.assertLess(install.index(line), install.index("exec python3"))


if __name__ == "__main__":
    unittest.main()
