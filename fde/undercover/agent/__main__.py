"""Work the queue, or one claim: uv run -m agent [--cap 5] [CLM-1001]."""

import argparse
import sys

from agent.main import request
from agent.queue import run_one, run_queue


def main(argv: list[str]) -> int:
    """Run the agent as the command line asks, and return the exit code."""
    parser = argparse.ArgumentParser(prog="uv run -m agent")
    parser.add_argument("claim_id", nargs="?", help="work this claim only")
    parser.add_argument("--cap", type=int, help="work at most this many claims")
    args = parser.parse_args(argv)
    if args.claim_id:
        return 0 if run_one(args.claim_id) else 1
    cap = args.cap or len(request("GET", "/claims"))
    return 0 if run_queue(cap) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
