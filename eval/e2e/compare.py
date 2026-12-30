"""Compare two finished runs claim by claim (no LLM, no database, starts in about a second).

python -m eval.e2e.compare eval/e2e/results/<A> eval/e2e/results/<B>
"""

import argparse
import sys
from pathlib import Path

from eval.e2e.report import load_result, paired_lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.e2e.compare", description=__doc__)
    p.add_argument("a", type=Path, help="results folder of the baseline")
    p.add_argument("b", type=Path, help="results folder of the candidate")
    args = p.parse_args(argv)
    for folder in (args.a, args.b):
        if not (folder / "scores.json").exists():
            p.error(f"no scores.json in {folder}")
    a, b = (load_result(f) | {"label": f.name} for f in (args.a, args.b))
    sys.stdout.write("\n".join(paired_lines(a, b)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
