"""Audit scope; --integration permits only the explicitly authorized bridge edit."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
REPOSITORY = AGENT.parents[1]
SKIP = {".git", ".venv", "venv", "node_modules", ".next", "__pycache__", ".pytest_cache"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration", action="store_true", help="Allow the authorized resource_agent_bridge.py integration change")
    args = parser.parse_args()
    baseline = json.loads((HERE / "scope_snapshot.json").read_text())
    current = {}
    for parent, directories, files in os.walk(REPOSITORY):
        directories[:] = [d for d in directories if d not in SKIP and Path(parent, d) != AGENT]
        for name in files:
            path = Path(parent, name)
            if not path.is_symlink():
                current[str(path.relative_to(REPOSITORY))] = hashlib.sha256(path.read_bytes()).hexdigest()
    changed = [p for p in baseline.keys() & current.keys() if baseline[p] != current[p]]
    missing = sorted(baseline.keys() - current.keys())
    added = sorted(current.keys() - baseline.keys())
    allowed = {"backend/resource_agent_bridge.py"} if args.integration else set()
    unexpected = sorted(set(changed) - allowed)
    report = {"checked_utc": datetime.now(timezone.utc).isoformat(),
              "outside_component_files_checked": len(baseline), "changed": sorted(changed),
              "missing": missing, "added": added,
              "all_unchanged": not (changed or missing or added),
              "authorized_changes": sorted(set(changed) & allowed),
              "unexpected_changes": unexpected,
              "all_changes_authorized": not (unexpected or missing or added)}
    filename = "integration_scope_verification.json" if args.integration else "scope_verification.json"
    (HERE / filename).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["all_changes_authorized"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
