"""Run the fictional Inklint task without editing its inputs or a UniMM space."""
import json
from pathlib import Path


def check(cases):
    flagged, extra, missed = [], 0, 0
    for number, case in enumerate(cases, start=1):
        actual = case["text"].endswith((" ", "\t"))
        if actual:
            flagged.append(number)
        if actual and not case["trailing_space"]:
            extra += 1
        if not actual and case["trailing_space"]:
            missed += 1
    return {
        "passed": len(cases) - extra - missed,
        "cases": len(cases),
        "flagged": len(flagged),
        "false_positives": extra,
        "false_negatives": missed,
        "flagged_rows": flagged,
    }


if __name__ == "__main__":
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    result = check(cases)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if cases and result["passed"] == len(cases) else 1)
