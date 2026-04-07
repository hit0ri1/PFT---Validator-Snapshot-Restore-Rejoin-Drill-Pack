from __future__ import annotations

import json
from pathlib import Path

from validator_drill_pack.drill import evaluate_drill_files


ROOT = Path(__file__).resolve().parent
FIXTURES_DIR = ROOT / "fixtures"
OUTPUT_DIR = ROOT / "demo_output"


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)

    for case_dir in sorted(path for path in FIXTURES_DIR.iterdir() if path.is_dir()):
        report = evaluate_drill_files(
            case_dir / "pre_failure_state.json",
            case_dir / "snapshot_manifest.json",
            case_dir / "restored_node_state.json",
            case_dir / "post_rejoin_checks.json",
        )
        output_path = OUTPUT_DIR / f"{case_dir.name}_report.json"
        output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {output_path}")


if __name__ == "__main__":
    main()
