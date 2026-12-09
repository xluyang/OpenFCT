"""Run the complete hardware-free mock FCT suite.

Usage:
    python -m examples.mock_suite.run
    python -m examples.mock_suite.run --case MOCK-CAN-001
"""

from __future__ import annotations

import argparse
from pathlib import Path

from examples.mock_suite.simulator import SimulatedBench
from openfct import Session, SessionOptions, Status, load_batch, run_batch
from openfct.registry import Registry

ROOT = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Hardware-free OpenFCT mock suite")
    parser.add_argument("--case", action="append", default=[], help="case id/tag/prefix")
    parser.add_argument("--plan", action="store_true", help="print the plan only")
    parser.add_argument("--batch", action="store_true", help="run grouped batch steps")
    args = parser.parse_args(argv)

    if args.batch:
        outcome = run_batch(
            load_batch(ROOT / "batch.json"),
            channel_factory=SimulatedBench,
            no_pause=True,
            print_progress=False,
        )
        for item in outcome.steps:
            status = item.result.status.value if item.result is not None else "ERROR"
            print(f"{status:<5} {item.step.label}")
        return 0 if outcome.status is Status.PASS else 1

    registry = Registry()
    options = SessionOptions(
        case_dirs=[ROOT / "cases"],
        case_tokens=list(args.case),
        select_all=not args.case,
        config_path=ROOT / "config.json",
        use_db=False,
        preflight_abort=False,
    )
    session = Session(options, registry=registry, channel=SimulatedBench())
    plan = session.prepare()
    if not plan.ok:
        print("[!] " + "; ".join(plan.errors))
        return 2

    for row in plan.rows:
        print(f"{row['order']:>4}  {row['case_id']:<16} {row['title']}")
    if args.plan:
        return 0

    result = session.run()
    print()
    print(session.render_text())
    return 0 if result.status is Status.PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
