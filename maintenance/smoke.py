"""Check the deployed release, real data and both territorial prediction endpoints."""

import argparse
import json
import time
from urllib.request import urlopen


def check(url, version):
    def get(path):
        with urlopen(url.rstrip("/") + path, timeout=45) as response:
            return response.read()

    if json.loads(get("/health"))["status"] != "ok" or json.loads(get("/api/status"))["demo_mode"]:
        raise ValueError("Service is degraded")
    release = json.loads(get("/api/models/active"))
    if version and release["version"] != version:
        raise ValueError("Waiting for the requested release")
    for level, path in [("region", "regions"), ("province", "provinces")]:
        rows = json.loads(get("/api/" + path))[path]
        ids = set(release["territories"][level])
        if not ids or {row[level + "_code"] for row in rows} != ids:
            raise ValueError(f"Missing {level} coverage")
        if any(row["local_model"]["version"] != release["version"] for row in rows):
            raise ValueError("Mixed release")
    if b"Model evaluation" not in get("/static/models.html"):
        raise ValueError("Model evaluation page unavailable")
    print("Serving verified release", release["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--version")
    parser.add_argument("--attempts", type=int, default=1)
    args = parser.parse_args()
    for attempt in range(args.attempts):
        try:
            check(args.url, args.version)
            break
        except (OSError, ValueError, KeyError):
            if attempt + 1 == args.attempts:
                raise
            time.sleep(15)
