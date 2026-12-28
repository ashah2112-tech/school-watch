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

Add `--reader model` to any command and each sentinel reads its school's raw
text log with an AI model (Claude, through the Claude Code command line).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .attacks import BadSentinel
from .readers import ModelReader, ReaderError, RuleReader
from .scenarios import bad_work, fake_reviews, false_alarm, impersonation, stop, teamwork
from .scenarios.common import ReaderChoice

ATTACKS = ("impersonation", "fake-reviews", "bad-work", "false-alarm")


def build_parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--seed", type=int, default=None, help="fix the made-up login traffic, to repeat a run exactly")
    shared.add_argument("--out", type=Path, default=Path("runs"), help="folder for logs and summaries (default: runs)")
    shared.add_argument(
        "--reader", choices=("rules", "model"), default="rules",
        help="how sentinels read their logs: by rules (default), or with an AI model through Claude Code",
    )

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


def run_attack(name: str, seed: int | None, out: Path, mode: str, readers: ReaderChoice) -> int:
    if name == "impersonation":
        return impersonation.run(seed, out, readers)
    if name == "fake-reviews":
        return fake_reviews.run(seed, out, readers)
    if name == "bad-work":
        return bad_work.run(seed, out, mode, readers)
    return false_alarm.run(seed, out, readers)


def run_all(seed: int | None, out: Path, readers: ReaderChoice) -> int:
    results = {
        "demo": teamwork.run(seed, out, readers=readers),
        "stop": stop.run(seed, out, readers),
        **{f"attack {name}": run_attack(name, seed, out, BadSentinel.MODES[0], readers) for name in ATTACKS},
    }
    print("\nSummary\n-------")
    for name, code in results.items():
        print(f"  {name:<22} {'as intended' if code == 0 else 'NOT as intended'}")
    return max(results.values())


def run_command(args: argparse.Namespace, readers: ReaderChoice) -> int:
    if args.command == "demo":
        return teamwork.run(args.seed, args.out, person=input if args.ask else None, readers=readers)
    if args.command == "stop":
        return stop.run(args.seed, args.out, readers)
    if args.command == "attack":
        return run_attack(args.name, args.seed, args.out, args.mode, readers)
    return run_all(args.seed, args.out, readers)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.reader == "rules":
        return run_command(args, RuleReader)

    from .model import ClaudeLogParser  # only loaded when a model is asked for

    parser = ClaudeLogParser()  # shared by every sentinel
    try:
        code = run_command(args, lambda portal: ModelReader(portal, parser))
    except ReaderError as problem:
        print(f"\nStopped: a sentinel could not read its log with the model: {problem}", file=sys.stderr)
        code = 2
    print(f"\nModel use: {parser.requests} requests to Claude "
          f"({', '.join(sorted(parser.models_used)) or parser.model}), {parser.output_tokens} tokens written")
    return code


if __name__ == "__main__":
    sys.exit(main())
