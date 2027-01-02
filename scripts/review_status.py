"""Read-only coordinator check of the frozen v0.1 review plan."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scope_checker.data.review import _read_dataset, review_summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sidecar", type=Path,
                        default=ROOT / "data/review/phase1_review_sidecar_v0.1.json")
    parser.add_argument("--roster", type=Path, help="Private verified IDs, one per line")
    args = parser.parse_args()
    try:
        records, _ = _read_dataset(ROOT / "data/raw/cynaps_batches_001_002_003_004_v1.2.0.jsonl")
        roster = args.roster.read_text(encoding="utf-8-sig").splitlines() if args.roster else []
        if len(roster) != len(set(roster)):
            raise ValueError("Duplicate roster entries.")
        raw = args.sidecar.read_bytes()
        result = review_summary(json.loads(raw), records, set(roster))
        result["sidecar_sha256"] = hashlib.sha256(raw).hexdigest()
    except (ValueError, OSError, RecursionError):
        parser.error("Invalid or unreadable source, roster or review sidecar.")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
