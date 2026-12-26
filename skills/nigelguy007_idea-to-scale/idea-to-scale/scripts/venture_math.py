#!/usr/bin/env python3
"""The sums the idea-to-scale agents need, so no agent does them by eye.

    venture_math.py views    --signups 100 --click 1 --signup 10
    venture_math.py funnel   --views 80000 --clicks 500 --signups 60 --returned 20 --plan-click 1 --plan-signup 10
    venture_math.py qualify  4 3 5 4 3 4
    venture_math.py priority --impact 8 --evidence 6 --confidence 5 --effort 4
    venture_math.py light    activation 52

Rates are percentages: 1 means 1%.
"""
import argparse
import math
import sys
from fractions import Fraction
from typing import List, Optional, Tuple

QUALIFY_AREAS = 6
STRONG_FIT = 24
REVIEW = 18

# metric: (green threshold, amber threshold, higher is better, lowest valid, highest valid)
LIGHTS = {
    "activation": (60, 40, True, 0, 100),
    "churn": (2, 4, False, 0, 100),
    "nps": (50, 20, True, -100, 100),
    "refunds": (1, 3, False, 0, 100),
    "ltv_cac": (3, 2, True, 0, math.inf),
}
SCORE_MIN, SCORE_MAX = 1, 10


def _rate(name: str, value: float) -> Fraction:
    if not 0 < value <= 100:
        raise ValueError(f"{name} must be above 0 and at most 100 (a percentage), got {value}")
    return Fraction(str(value)) / 100


def views_needed(signups: int, click_pct: float, signup_pct: float) -> int:
    if signups <= 0:
        raise ValueError("signups must be above 0")
    return math.ceil(signups / (_rate("click rate", click_pct) * _rate("sign-up rate", signup_pct)))


def qualify(scores: List[int]) -> Tuple[int, str]:
    if len(scores) != QUALIFY_AREAS:
        raise ValueError(f"need {QUALIFY_AREAS} scores, got {len(scores)}")
    if any(not 0 <= s <= 5 for s in scores):
        raise ValueError("each score must be 0 to 5")
    total = sum(scores)
    if total >= STRONG_FIT:
        return total, "strong fit"
    return total, "review carefully" if total >= REVIEW else "not yet"


def priority(impact: float, evidence: float, confidence: float, effort: float) -> float:
    scores = {"impact": impact, "evidence": evidence, "confidence": confidence, "effort": effort}
    for name, value in scores.items():
        if not SCORE_MIN <= value <= SCORE_MAX:  # also false for nan
            raise ValueError(f"{name} must be {SCORE_MIN} to {SCORE_MAX}, got {value}")
    return round(impact * evidence * confidence / effort, 2)


def light(metric: str, value: float) -> str:
    if metric not in LIGHTS:
        raise ValueError(f"unknown metric '{metric}': use one of {', '.join(LIGHTS)}")
    green, amber, higher_is_better, lowest, highest = LIGHTS[metric]
    if not lowest <= value <= highest:  # also false for nan
        raise ValueError(f"{metric} must be {lowest} to {highest}, got {value}")
    if higher_is_better:
        return "green" if value >= green else "amber" if value >= amber else "red"
    return "green" if value < green else "amber" if value <= amber else "red"


def _shown(exact: float, plan: Optional[float]) -> str:
    """The rate with just enough decimals that it can't read as zero or as on plan when it isn't."""
    for places in range(2, 12):
        rounded = round(exact, places)
        if (exact > 0 and rounded == 0) or (plan is not None and rounded == plan and exact != plan):
            continue
        break
    return f"{rounded:.{places}f}".rstrip("0").rstrip(".")


def funnel(views: int, clicks: int, signups: int, returned: int,
           plan_click: float, plan_signup: float) -> List[dict]:
    """Each step's rate; below_plan is None when there is no plan or no data."""
    counts = [views, clicks, signups, returned]
    if min(counts) < 0 or any(b > a for a, b in zip(counts, counts[1:])):
        raise ValueError("counts must be 0 or more and cannot grow from one step to the next")
    _rate("planned click rate", plan_click)
    _rate("planned sign-up rate", plan_signup)
    steps = [("views to clicks", views, clicks, plan_click),
             ("clicks to sign-ups", clicks, signups, plan_signup),
             ("sign-ups to came back", signups, returned, None)]
    rows = []
    for name, start, end, plan in steps:
        exact = 100 * end / start if start else None
        rows.append({
            "step": name,
            "from": start,
            "to": end,
            "rate": None if exact is None else round(exact, 2),
            "shown": None if exact is None else _shown(exact, plan),
            "plan": plan,
            "below_plan": None if exact is None or plan is None else exact < plan,
        })
    return rows


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("views", help="views needed for a sign-up target")
    p.add_argument("--signups", type=int, required=True)
    p.add_argument("--click", type=float, required=True)
    p.add_argument("--signup", type=float, required=True)
    p = sub.add_parser("funnel", help="actual launch rates against the plan")
    for name in ("views", "clicks", "signups", "returned"):
        p.add_argument(f"--{name}", type=int, required=True)
    p.add_argument("--plan-click", type=float, required=True)
    p.add_argument("--plan-signup", type=float, required=True)
    p = sub.add_parser("qualify", help="six idea scores, 0 to 5 each")
    p.add_argument("scores", type=int, nargs="+")
    p = sub.add_parser("priority", help="impact x evidence x confidence / effort")
    for name in ("impact", "evidence", "confidence", "effort"):
        p.add_argument(f"--{name}", type=float, required=True)
    p = sub.add_parser("light", help="traffic light for one metric")
    p.add_argument("metric")
    p.add_argument("value", type=float)
    return parser


def _report(args: argparse.Namespace) -> str:
    if args.command == "views":
        return f"{views_needed(args.signups, args.click, args.signup):,} views"
    if args.command == "qualify":
        total, band = qualify(args.scores)
        return f"{total}/30: {band}"
    if args.command == "priority":
        return str(priority(args.impact, args.evidence, args.confidence, args.effort))
    if args.command == "light":
        return light(args.metric, args.value)
    lines = []
    for row in funnel(args.views, args.clicks, args.signups, args.returned, args.plan_click, args.plan_signup):
        rate = "no data" if row["shown"] is None else f"{row['shown']}%"
        plan = "" if row["plan"] is None else f" (plan {row['plan']:g}%)"
        flag = " BELOW PLAN" if row["below_plan"] else ""
        lines.append(f"{row['step']}: {row['to']:,} of {row['from']:,} = {rate}{plan}{flag}")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    args = _parser().parse_args(argv)
    try:
        print(_report(args))
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
