"""Write a synthetic Forecast Set for a downloaded Question Set.

Usage: make_forecast_set.py QUESTION_SET WORKSPACE VARIANT [--name FILE] [--probability P]

Writes WORKSPACE/forecast-sets/VARIANT/FILE, where FILE defaults to the canonical
<forecast_due_date>.example_org.1.json, so every variant keeps a valid filename.

Every Forecast uses one constant probability (default 0.5), so each scored row of a
Grading has the known Brier Score (P - resolved_to)^2; with 0.5 it is exactly 0.25.
The organization is "Example Org", so the filename slug is example_org.

Variants:
  complete          every requested Forecast             -> PASS
  missing-one       drops the first Dataset Question row -> PASS_WITH_WARNINGS
  unknown-field     complete, plus a top-level "notes"   -> PASS_WITH_WARNINGS
  half              keeps every other row                -> FAIL (Coverage below 95%)
  unknown-question  complete, plus a question not in the Question Set -> FAIL
  bad-probability   complete, first row forecast 1.5     -> FAIL
  malformed         truncated JSON                       -> FAIL

Prints the path of the Forecast Set it wrote.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

VARIANTS = (
    "complete",
    "missing-one",
    "unknown-field",
    "half",
    "unknown-question",
    "bad-probability",
    "malformed",
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question_set", type=Path)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("variant", choices=VARIANTS)
    parser.add_argument("--name", help="Forecast Set filename; default is canonical")
    parser.add_argument("--probability", type=float, default=0.5)
    options = parser.parse_args()

    question_set = json.loads(options.question_set.read_bytes())
    forecast_due_date = question_set["forecast_due_date"]
    rows = []
    for question in question_set["questions"]:
        dates = question["resolution_dates"]
        for resolution_date in [None] if dates == "N/A" else dates:
            rows.append(
                {
                    "id": question["id"],
                    "source": question["source"],
                    "forecast": options.probability,
                    "resolution_date": resolution_date,
                }
            )

    forecast_set: dict[str, object] = {
        "organization": "Example Org",
        "model": f"Constant {options.probability}",
        "model_organization": "fbtk verification",
        "question_set": question_set["question_set"],
    }
    if options.variant == "missing-one":
        first_dataset = next(i for i, r in enumerate(rows) if r["resolution_date"])
        del rows[first_dataset]
    elif options.variant == "unknown-field":
        forecast_set["notes"] = "verification"
    elif options.variant == "half":
        rows = rows[::2]
    elif options.variant == "unknown-question":
        rows.append(
            {
                "id": "fbtk-verify-unknown",
                "source": "manifold",
                "forecast": options.probability,
                "resolution_date": None,
            }
        )
    elif options.variant == "bad-probability":
        rows[0]["forecast"] = 1.5
    forecast_set["forecasts"] = rows

    name = options.name or f"{forecast_due_date}.example_org.1.json"
    path = options.workspace / "forecast-sets" / options.variant / name
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(forecast_set, indent=1)
    if options.variant == "malformed":
        content = content[: len(content) // 2]
    path.write_text(content, encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
