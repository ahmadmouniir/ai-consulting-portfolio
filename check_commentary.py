"""Check that every number in the commentary also appears in the KPI summary.

Reads:  output/commentary.md, data/kpi_summary.json  (neither is changed)
Prints: each number as VERIFIED or NOT FOUND, then PASS or FAIL.

"Allowing for rounding" means a number in the text matches a JSON number
if it is the JSON number rounded to as many decimals as the text shows.
Examples: "12.5%" matches 12.5; "$2.3M" matches 2,297,200.86;
"286K" matches 286,397.02. Like comparing ROUND(json_value, n) in Excel.
"""

import json
import re
import sys
from pathlib import Path

# Step 1: File locations (relative to this script)
BASE = Path(__file__).parent
COMMENTARY_FILE = BASE / "output" / "commentary.md"
JSON_FILE = BASE / "data" / "kpi_summary.json"

# Let Windows print dashes and other symbols without errors
sys.stdout.reconfigure(encoding="utf-8")

# Step 2: The pattern that finds a number in text.
# - optional minus sign (only if it is not part of a range like "21-40")
# - optional $ sign
# - digits, with or without thousands commas, and optional decimals
# - optional ending: %, K, M, B, or the words thousand / million / billion
NUMBER_PATTERN = re.compile(
    r"(?<![\w.,])"                       # not glued to a word, digit or comma
    r"(?P<neg>[-−])?"                # minus (normal or typographic)
    r"(?P<cur>\$)?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?P<suf>%|[KMB]\b|k\b|\s(?:thousand|million|billion)\b)?"
)

MULTIPLIERS = {"k": 1_000, "thousand": 1_000, "m": 1_000_000,
               "million": 1_000_000, "b": 1_000_000_000, "billion": 1_000_000_000}


def parse_numbers(text):
    """Return a list of found numbers: (text as written, value, rounding tolerance)."""
    found = []
    for match in NUMBER_PATTERN.finditer(text):
        digits = match.group("num").replace(",", "")
        suffix = (match.group("suf") or "").strip().lower()
        multiplier = MULTIPLIERS.get(suffix, 1)

        value = float(digits) * multiplier
        if match.group("neg"):
            value = -value

        # Tolerance = half of the last digit shown. "12.5" -> 0.05, "$2.3M" -> 50,000
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        tolerance = 0.5 * (10 ** -decimals) * multiplier + 1e-9

        found.append((match.group(0).strip(), value, tolerance))
    return found


def collect_json_numbers(data, path="json"):
    """Walk through the JSON and list every number with where it sits.
    Numbers written inside text (like the band label "21-40%") are included too."""
    numbers = []
    if isinstance(data, dict):
        for key, item in data.items():
            numbers += collect_json_numbers(item, f"{path}.{key}")
    elif isinstance(data, list):
        for i, item in enumerate(data):
            numbers += collect_json_numbers(item, f"{path}[{i}]")
    elif isinstance(data, bool):
        pass  # true/false are not numbers
    elif isinstance(data, (int, float)):
        numbers.append((float(data), path))
    elif isinstance(data, str):
        for _, value, _ in parse_numbers(data):
            numbers.append((value, f"{path} (text)"))
    return numbers


# Step 3: Load both files
commentary = COMMENTARY_FILE.read_text(encoding="utf-8")
json_numbers = collect_json_numbers(json.loads(JSON_FILE.read_text(encoding="utf-8")))

# Step 4: Check each number in the commentary against the JSON
not_found = 0
sign_notes = 0
for line_no, line in enumerate(commentary.splitlines(), start=1):
    for written, value, tolerance in parse_numbers(line):
        # First try an exact match, sign included
        match = next((p for v, p in json_numbers if abs(v - value) <= tolerance), None)
        if match:
            print(f"VERIFIED   line {line_no:>2}  {written:<16} -> {match}")
            continue

        # Then try ignoring the sign (e.g. text says "lost $35,817.47", JSON has -35817.47)
        match = next((p for v, p in json_numbers if abs(abs(v) - abs(value)) <= tolerance), None)
        if match:
            sign_notes += 1
            print(f"VERIFIED*  line {line_no:>2}  {written:<16} -> {match}  (sign differs in JSON)")
            continue

        not_found += 1
        print(f"NOT FOUND  line {line_no:>2}  {written}")

# Step 5: Final result
print()
if sign_notes:
    print(f"* {sign_notes} number(s) match only if the sign is ignored. "
          "Check the wording says 'lost' or similar.")
if not_found:
    print(f"FAIL: {not_found} number(s) not found in the JSON.")
    sys.exit(1)
print("PASS: every number in the commentary is in the JSON.")
