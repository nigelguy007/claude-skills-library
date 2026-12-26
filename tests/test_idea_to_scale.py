"""Tests for the idea-to-scale collection: the calculator and the agent wiring."""
import contextlib
import io
import re
import subprocess
import sys
import types
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "nigelguy007_idea-to-scale" / "idea-to-scale"
AGENTS = REPO / "agents" / "nigelguy007_idea-to-scale"
SCRIPT = SKILL / "scripts" / "venture_math.py"

sys.path.insert(0, str(SCRIPT.parent))
import venture_math as vm  # noqa: E402


def front_matter(path):
    match = re.match(r"\A---\n(.*?)\n---\n", path.read_text(), re.S)
    return dict(line.split(": ", 1) for line in match.group(1).splitlines())


class ViewsTest(unittest.TestCase):
    def test_playbook_example(self):
        self.assertEqual(vm.views_needed(100, 1, 10), 100_000)

    def test_doubling_clicks_halves_views(self):
        self.assertEqual(vm.views_needed(100, 2, 10), 50_000)

    def test_rounds_up_to_a_whole_view(self):
        self.assertEqual(vm.views_needed(1, 3, 100), 34)

    def test_float_noise_does_not_add_a_view(self):
        self.assertEqual(vm.views_needed(7, 0.7, 10), 10_000)

    def test_rejects_rates_outside_0_to_100(self):
        for click, signup in ((0, 10), (1, 0), (101, 10), (-1, 10)):
            with self.assertRaises(ValueError):
                vm.views_needed(100, click, signup)


class QualifyTest(unittest.TestCase):
    def test_bands_at_their_edges(self):
        self.assertEqual(vm.qualify([3, 3, 3, 3, 3, 2]), (17, "not yet"))
        self.assertEqual(vm.qualify([3] * 6), (18, "review carefully"))
        self.assertEqual(vm.qualify([4, 4, 4, 4, 4, 3]), (23, "review carefully"))
        self.assertEqual(vm.qualify([4] * 6), (24, "strong fit"))

    def test_rejects_wrong_count_and_range(self):
        for scores in ([5] * 5, [6, 1, 1, 1, 1, 1], [-1, 5, 5, 5, 5, 5]):
            with self.assertRaises(ValueError):
                vm.qualify(scores)


class PriorityTest(unittest.TestCase):
    def test_formula(self):
        self.assertEqual(vm.priority(8, 5, 5, 4), 50)

    def test_rejects_zero_effort(self):
        with self.assertRaises(ValueError):
            vm.priority(5, 5, 5, 0)


class LightTest(unittest.TestCase):
    def test_edges(self):
        cases = {
            "activation": [(60, "green"), (59.9, "amber"), (40, "amber"), (39.9, "red")],
            "churn": [(1.9, "green"), (2, "amber"), (4, "amber"), (4.1, "red")],
            "nps": [(50, "green"), (49, "amber"), (20, "amber"), (19, "red")],
            "refunds": [(0.9, "green"), (1, "amber"), (3, "amber"), (3.1, "red")],
            "ltv_cac": [(3, "green"), (2.9, "amber"), (2, "amber"), (1.9, "red")],
        }
        for metric, pairs in cases.items():
            for value, expected in pairs:
                with self.subTest(metric=metric, value=value):
                    self.assertEqual(vm.light(metric, value), expected)

    def test_unknown_metric(self):
        with self.assertRaises(ValueError):
            vm.light("vibes", 1)


class FunnelTest(unittest.TestCase):
    def test_rates_and_first_shortfall(self):
        rows = vm.funnel(100_000, 500, 100, 40, 1, 10)
        self.assertEqual([r["rate"] for r in rows], [0.5, 20.0, 40.0])
        self.assertEqual([r["below_plan"] for r in rows], [True, False, None])

    def test_zero_denominator_is_unknown_not_zero(self):
        self.assertIsNone(vm.funnel(10, 0, 0, 0, 1, 10)[1]["rate"])

    def test_rejects_counts_that_grow_down_the_funnel(self):
        with self.assertRaises(ValueError):
            vm.funnel(10, 20, 5, 1, 1, 10)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = vm.main(list(args))
        return types.SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue())

    def test_runs_as_a_script(self):
        out = subprocess.run([sys.executable, str(SCRIPT), "light", "nps", "55"], capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout.strip()), (0, "green"))

    def test_views(self):
        out = self.run_cli("views", "--signups", "100", "--click", "1", "--signup", "10")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("100,000", out.stdout)

    def test_bad_input_exits_2_with_plain_message(self):
        out = self.run_cli("views", "--signups", "100", "--click", "0", "--signup", "10")
        self.assertEqual(out.returncode, 2)
        self.assertNotIn("Traceback", out.stderr)


class BadInputTest(unittest.TestCase):
    def test_light_rejects_missing_and_impossible_values(self):
        nan = float("nan")
        for metric, value in (("activation", nan), ("churn", -5), ("activation", 5200),
                              ("refunds", 101), ("nps", 101), ("nps", -101), ("ltv_cac", -1)):
            with self.subTest(metric=metric, value=value):
                with self.assertRaises(ValueError):
                    vm.light(metric, value)

    def test_nps_can_be_negative(self):
        self.assertEqual(vm.light("nps", -20), "red")

    def test_priority_rejects_scores_outside_1_to_10(self):
        for scores in ((float("nan"), 5, 5, 4), (5, 5, 5, float("nan")), (1e200, 5, 5, 4),
                       (-8, 6, 5, 4), (0, 5, 5, 5), (5, 5, 5, 11)):
            with self.subTest(scores=scores):
                with self.assertRaises(ValueError):
                    vm.priority(*scores)

    def test_priority_keeps_two_decimals(self):
        self.assertEqual(vm.priority(1, 1, 7, 9), 0.78)

    def test_funnel_rejects_negative_counts_and_bad_plan(self):
        for args in ((-1, -2, -3, -4, 1, 10), (10, 5, 1, 0, 0, 10), (10, 5, 1, 0, 1, 101)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    vm.funnel(*args)

    def test_rate_exactly_on_plan_is_not_below(self):
        self.assertFalse(vm.funnel(1000, 10, 1, 0, 1, 10)[0]["below_plan"])
        self.assertFalse(vm.funnel(1000, 10, 1, 0, 1, 10)[1]["below_plan"])

    def test_shown_rate_never_contradicts_the_flag(self):
        row = vm.funnel(20_000_000, 199_999, 0, 0, 1, 10)[0]
        self.assertTrue(row["below_plan"])
        self.assertEqual(row["shown"], "0.99999")
        self.assertEqual(vm.funnel(1_000_000, 1, 0, 0, 1, 10)[0]["shown"], "0.0001")
        self.assertEqual(vm.funnel(100_000, 500, 100, 40, 1, 10)[1]["shown"], "20")


class CliOutputTest(CliTest):
    def test_qualify(self):
        self.assertEqual(self.run_cli("qualify", "3", "3", "3", "3", "3", "2").stdout.strip(), "17/30: not yet")

    def test_light(self):
        self.assertEqual(self.run_cli("light", "activation", "39").stdout.strip(), "red")

    def test_priority_argument_order(self):
        out = self.run_cli("priority", "--impact", "8", "--evidence", "6", "--confidence", "5", "--effort", "4")
        self.assertEqual(out.stdout.strip(), "60.0")

    def test_funnel_flags_the_right_step(self):
        out = self.run_cli("funnel", "--views", "100000", "--clicks", "5000", "--signups", "250",
                           "--returned", "0", "--plan-click", "1", "--plan-signup", "10")
        lines = out.stdout.splitlines()
        self.assertNotIn("BELOW PLAN", lines[0])
        self.assertIn("= 5% (plan 10%) BELOW PLAN", lines[1])
        self.assertNotIn("BELOW PLAN", lines[2])

    def test_nan_exits_2(self):
        self.assertEqual(self.run_cli("light", "churn", "nan").returncode, 2)


class WiringTest(unittest.TestCase):
    def setUp(self):
        self.files = sorted(p for p in AGENTS.rglob("*.md") if p.name != "README.md")
        self.pipeline = (SKILL / "references" / "pipeline.md").read_text()

    def test_one_agent_per_playbook_stage(self):
        counts = {d: len(list((AGENTS / d).glob("*.md"))) for d in ("discover", "build", "launch", "grow")}
        self.assertEqual(counts, {"discover": 6, "build": 6, "launch": 9, "grow": 6})

    def test_name_matches_file_and_division(self):
        for path in self.files:
            meta = front_matter(path)
            self.assertEqual(meta["name"], path.stem)
            self.assertTrue(path.stem.startswith(path.parent.name + "-"))
            self.assertLessEqual(len(meta["description"]), 300, path.stem)

    def test_orchestrator_lists_every_agent_and_no_others(self):
        listed = set(re.findall(r"`((?:discover|build|launch|grow)-[a-z-]+)`", self.pipeline))
        self.assertEqual(listed, {p.stem for p in self.files})

    def test_each_agent_writes_the_file_the_orchestrator_expects(self):
        for path in self.files:
            row = next(line for line in self.pipeline.splitlines() if f"`{path.stem}`" in line)
            output = re.search(r"`(venture/[^`]+)`", row).group(1)
            with self.subTest(agent=path.stem):
                self.assertIn(f"`{output}`", path.read_text())

    def test_every_input_file_is_produced_by_some_step(self):
        made = set(re.findall(r"`(venture/[^`]+\.(?:md|csv))`", self.pipeline))
        made |= {"venture/brief.md", "venture/STATUS.md"}
        for path in self.files:
            used = set(re.findall(r"`(venture/[^`]+\.(?:md|csv))`", path.read_text()))
            with self.subTest(agent=path.stem):
                self.assertEqual(used - made, set())

    def test_names_do_not_clash_with_other_collections(self):
        others = {p.stem for p in (REPO / "agents").rglob("*.md") if AGENTS not in p.parents}
        self.assertEqual({p.stem for p in self.files} & others, set())


if __name__ == "__main__":
    unittest.main()
