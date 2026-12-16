"""Verify archived models or restore a previously verified release."""

import argparse
import json
from pathlib import Path

from nino_radar.registry.releases import activate
from nino_radar.registry.verify import verify

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "activate"])
    parser.add_argument("--version")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    reports = root / "reports"
    version = args.version or json.loads((reports / "active.json").read_text())["version"]
    verify(root, version)
    if args.action == "activate":
        activate(reports, version)
