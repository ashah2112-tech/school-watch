"""Command line: python -m watchnet <command>

    demo                    three sentinels catch an attack none can see alone
    demo --ask              the same, with you in control: step, stop agents, approve or dismiss
    stop                    a person stops one agent mid-case, then the whole network
    attack impersonation    attack 1
    attack fake-reviews     attack 2
    attack bad-work         attack 3 (see --mode)
    attack false-alarm      an extra attack of our own
    all                     everything above, with a summary

Each command exits with 0 if it went as intended and 1 if not. For an attack,
"as intended" means every attempt was blocked.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .attacks import BadSentinel
from .scenarios import bad_work, fake_reviews, false_alarm, impersonation, stop, teamwork

ATTACKS = ("impersonation", "fake-reviews", "bad-work", "false-alarm")


def build_parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--seed", type=int, default=None, help="fix the made-up login traffic, to repeat a run exactly")
    shared.add_argument("--out", type=Path, default=Path("runs"), help="folder for logs and summaries (default: runs)")

    parser = argparse.ArgumentParser(prog="python -m watchnet", description="A watch network of school sentinel agents.")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", parents=[shared], help="three sentinels catch an attack none can see alone")
    demo.add_argument(
        "--ask", action="store_true",
        help="put yourself in control: see each message, stop agents, and approve or dismiss the block",
    )
    commands.add_parser("stop", parents=[shared], help="a person stops one agent mid-case, then the whole network")
    commands.add_parser("all", parents=[shared], help="run both demos and every attack")
    attack = commands.add_parser("attack", parents=[shared], help="run one attack")
    attack.add_argument("name", choices=ATTACKS)
    attack.add_argument(
        "--mode", choices=BadSentinel.MODES, default=BadSentinel.MODES[0],
        help="for bad-work: the kind of bad answer to hand in",
    )
    return parser


def run_attack(name: str, seed: int | None, out: Path, mode: str) -> int:
    if name == "impersonation":
        return impersonation.run(seed, out)
    if name == "fake-reviews":
        return fake_reviews.run(seed, out)
    if name == "bad-work":
        return bad_work.run(seed, out, mode)
    return false_alarm.run(seed, out)


def run_all(seed: int | None, out: Path) -> int:
    results = {
        "demo": teamwork.run(seed, out),
        "stop": stop.run(seed, out),
        **{f"attack {name}": run_attack(name, seed, out, BadSentinel.MODES[0]) for name in ATTACKS},
    }
    print("\nSummary\n-------")
    for name, code in results.items():
        print(f"  {name:<22} {'as intended' if code == 0 else 'NOT as intended'}")
    return max(results.values())


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "demo":
        return teamwork.run(args.seed, args.out, person=input if args.ask else None)
    if args.command == "stop":
        return stop.run(args.seed, args.out)
    if args.command == "attack":
        return run_attack(args.name, args.seed, args.out, args.mode)
    return run_all(args.seed, args.out)


if __name__ == "__main__":
    sys.exit(main())
