"""Run the pilot and season in sequence, or rebuild downstream outputs offline."""

import argparse
import subprocess
import sys


def step(module, *args):
    subprocess.run([sys.executable, "-m", "src." + module, *args], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["fetch", "replay"])
    parser.add_argument("--run", default="latest", help="Local season run ID for replay")
    parser.add_argument(
        "--excel", action="store_true", help="Use bundled Codex runtime and Windows Excel"
    )
    args = parser.parse_args()
    if args.mode == "fetch":
        step("ingestion", "10006")
        step("warehouse", "latest")
        step("verify")
        step("ingestion", "season")
        args.run = "latest"
    step("warehouse", args.run)
    step("verify")
    step("strategy")
    step("analysis")
    step("bi")
    if args.excel:
        step("excel", "--native")
