"""Check that every number in a commentary also appears in a summary JSON file.

Usage:
    python check_commentary.py                         (default files below)
    python check_commentary.py COMMENTARY.md SUMMARY.json

Defaults: output/commentary.md checked against data/kpi_summary.json.
Neither file is changed.

Each number gets one result:
  VERIFIED    found in the JSON (for a named item: in that item's own fields)
  VERIFIED*   found only if the sign is ignored (text says "lost $433", JSON has -432.76)
  POLICY      not data: a number from the brief, such as the 20% discount
              threshold or the 4 in "4-week average"
  WRONG ITEM  follows a named region/category/segment/state/discount band,
              but only matches a different item in the JSON  -> FAIL
  WRONG FIELD followed by the word "orders", but only matches a field that
              is not an orders field (e.g. lines)             -> FAIL
  NOT FOUND   not in the JSON at all                            -> FAIL

"Allowing for rounding" means a number in the text matches a JSON number
if it is the JSON number rounded to as many decimals as the text shows.
Examples: "12.5%" matches 12.5; "$2.3M" matches 2,297,200.86;
"286K" matches 286,397.02. Like comparing ROUND(json_value, n) in Excel.

Dates: if the JSON has a "chosen_week" section (start_monday / end_sunday),
dates in the commentary such as "Monday 18 to Sunday 24 December 2017"
must fall in one of these periods recorded in the JSON: the chosen week,
the previous week, the previous 4 weeks, the same week last year, or be
the last date in the data. A date in last year's week must include its
year, because "25 Dec" on its own is read as this year. Dates stored as
text in the JSON (like "2017-11-20") are never used as numbers.

Length: the words and bullets are counted and compared with the limits in
the LENGTH SETTINGS below. Too many words, too many bullets, or any
sub-bullet -> FAIL.

Named items: when a line names an item (e.g. "Central", "Furniture",
"Tennessee", "21-40%"), the numbers after the name, up to the next name
or the end of the sentence, must match a field of that same item.
If the name is followed straight away by a bracket, as in "Texas (-$25.7K)",
only the bracket belongs to the name.

Orders: a number followed by the word "orders" (e.g. "10 orders") must
match an orders field, not lines or any other field.
"""

import calendar
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

# ============================================================
# LENGTH SETTINGS - the commentary FAILS if it goes over these
# ============================================================
MAX_WORDS = 250    # most words allowed (symbols on their own, like "-" or "#", are not words)
MAX_BULLETS = 6    # most top-level bullets allowed (sub-bullets are never allowed)
# ============================================================

# Step 1: File locations. Defaults are relative to this script.
BASE = Path(__file__).parent
DEFAULT_COMMENTARY = BASE / "output" / "commentary.md"
DEFAULT_JSON = BASE / "data" / "kpi_summary.json"

# Numbers that come from the brief, not the data:
# (how it must be written, starting at the number, reason)
POLICY_NUMBERS = [
    (r"20%", "discount threshold from the brief"),
    (r"4[-–—]week\b", "4-week average period from the brief"),
]

# Period name for dates in the same week last year
LAST_YEAR = "same week last year"

# JSON keys that hold an item's name, and what kind of item it is
ITEM_KEYS = {
    "region": "region",
    "category": "category",
    "segment": "segment",
    "state": "state",
    "discount_band": "discount band",
    "band": "discount band",
}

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

# A date stored as text in the JSON, like "2017-11-20"
ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")

# Step 3: The pattern that finds a date in the commentary.
# Month names and short forms, e.g. "December" -> 12, "Dec" -> 12
MONTHS = {}
for i in range(1, 13):
    MONTHS[calendar.month_name[i].lower()] = i
    MONTHS[calendar.month_abbr[i].lower()] = i
MON = r"(?:" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b\.?"
WEEKDAY = r"(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s+)?"
DAY = r"\d{1,2}(?:st|nd|rd|th)?\b"
YEAR = r"\b\d{4}\b"
TO = r"\s*(?:to|until|through|–|—|-)\s*"

DATE_PATTERN = re.compile(
    # 2017-12-18
    r"\b\d{4}-\d{2}-\d{2}\b"
    # Monday 18 to Sunday 24 December 2017 / 18 December 2017 / 18-24 Dec
    rf"|(?:{WEEKDAY}{DAY}(?:\s+{MON}(?:,?\s+{YEAR})?)?{TO})?{WEEKDAY}{DAY}\s+{MON}(?:,?\s+{YEAR})?"
    # December 18 to 24, 2017 / Monday, December 18, 2017
    rf"|{WEEKDAY}{MON}\s+{DAY}(?:{TO}(?:{MON}\s+)?{DAY})?(?:,?\s+{YEAR})?",
    re.IGNORECASE,
)

# The end of a sentence: a full stop followed by a space or the line end
# (so the dot in "7.7%" does not count)
SENTENCE_END = re.compile(r"\.(?=\s|$)")


def parse_numbers(text):
    """Return found numbers: (text as written, value, rounding tolerance, position)."""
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

        found.append((match.group(0).strip(), value, tolerance, match.start()))
    return found


def collect_json_numbers(data, path="json"):
    """Walk through the JSON and list every number with where it sits.
    Numbers written inside text (like the band label "21-40%") are included,
    but dates stored as text (like "2017-11-20") are skipped."""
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
        text = ISO_DATE.sub(" ", data)  # blank out dates before looking for numbers
        for _, value, _, _ in parse_numbers(text):
            numbers.append((value, f"{path} (text)"))
    return numbers


def collect_items(data, path="json", items=None):
    """Find every named item (region, category, ...) in the JSON.
    Returns {name: {"kind": ..., "numbers": [(value, path), ...]}}.
    If the same name appears in several tables (e.g. a state in the top 5 and
    in the loss list), all its numbers are kept together."""
    if items is None:
        items = {}
    if isinstance(data, dict):
        for key, value in data.items():
            kind = ITEM_KEYS.get(key.lower())
            if kind and isinstance(value, str):
                entry = items.setdefault(value, {"kind": kind, "numbers": []})
                # Only real number fields, not numbers inside the item's name
                entry["numbers"] += [(v, p) for v, p in collect_json_numbers(data, path)
                                     if not p.endswith("(text)")]
        for key, value in data.items():
            collect_items(value, f"{path}.{key}", items)
    elif isinstance(data, list):
        for i, value in enumerate(data):
            collect_items(value, f"{path}[{i}]", items)
    return items


def item_name_pattern(names):
    """One pattern that finds any item name in a line. Longest names first,
    so "Office Supplies" wins over a shorter name inside it. Dashes in band
    names ("21-40%") also match the long dashes used in text ("21–40%")."""
    parts = []
    for name in sorted(names, key=len, reverse=True):
        pieces = [re.escape(p) for p in re.split(r"[-–—]", name)]
        parts.append(r"[-–—]".join(pieces))
    return re.compile(r"(?<![\w.,\-–—])(?:" + "|".join(parts) + r")(?!\w)")


def chosen_week_dates(data):
    """Return the 7 dates (Monday to Sunday) of the JSON's chosen week,
    or an empty list if the JSON has no chosen week."""
    week = data.get("chosen_week") if isinstance(data, dict) else None
    if not isinstance(week, dict) or "start_monday" not in week:
        return []
    start = date.fromisoformat(week["start_monday"])
    end = date.fromisoformat(week.get("end_sunday", str(start + timedelta(days=6))))
    return [start + timedelta(days=n) for n in range((end - start).days + 1)]


def collect_allowed_dates(data, week_dates):
    """List every date the commentary may mention, as {date: period name}.
    If a date is in two periods, the first one added keeps it."""
    allowed = {d: "chosen week" for d in week_dates}

    def add_week(start_text, period):
        start = date.fromisoformat(start_text)
        for n in range(7):
            allowed.setdefault(start + timedelta(days=n), period)

    previous = data.get("vs_previous_week", {})
    if "week_start" in previous:
        add_week(previous["week_start"], "previous week")
    for start_text in data.get("vs_previous_4_week_average", {}).get("week_starts", []):
        add_week(start_text, "previous 4 weeks")
    # The last date in the data is recorded inside the "reason" sentence
    last = re.search(r"Latest order date in the data is (\d{4}-\d{2}-\d{2})",
                     data["chosen_week"].get("reason", ""))
    if last:
        allowed.setdefault(date.fromisoformat(last.group(1)), "last date in data")
    last_year = data.get("vs_same_week_last_year", {})
    if "week_start" in last_year:
        add_week(last_year["week_start"], LAST_YEAR)
    return allowed


def check_date(phrase, allowed_dates):
    """Check one date phrase against the allowed dates.
    Returns a list of (number as written, matching date or None)."""
    # ISO date like 2017-12-18: the whole date must be allowed
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", phrase):
        d = date.fromisoformat(phrase)
        match = d if d in allowed_dates else None
        return [(part, match) for part in phrase.split("-")]

    months = {MONTHS[m.lower().rstrip(".")] for m in re.findall(MON, phrase, re.IGNORECASE)}
    numbers = re.findall(r"\d+", phrase)
    years = {int(n) for n in numbers if len(n) == 4}

    results = []
    for n in numbers:
        if len(n) == 4:
            # A year: must be the year of an allowed date
            match = next((d for d in allowed_dates if d.year == int(n)), None)
        else:
            # A day: must be an allowed date with that day, in a month (and year) named
            # in the phrase. With no year written, last year's week does not count.
            match = next((d for d, period in allowed_dates.items()
                          if d.day == int(n) and d.month in months
                          and (d.year in years if years else period != LAST_YEAR)), None)
        results.append((n, match))
    return results


def find_match(value, tolerance, numbers):
    """Look for the value in a list of (value, path).
    Returns (path, sign_differs) or (None, False)."""
    for v, p in numbers:
        if abs(v - value) <= tolerance:
            return p, False
    for v, p in numbers:
        if abs(abs(v) - abs(value)) <= tolerance:
            return p, True
    return None, False


def policy_reason(text_from_number):
    """Return the reason if the number at the start of this text is on the
    allowed list from the brief (e.g. "20%", or "4" written as "4-week")."""
    for pattern, reason in POLICY_NUMBERS:
        if re.match(pattern, text_from_number):
            return reason
    return None


def is_orders_field(path):
    """True if a JSON path is an orders field, e.g. ...region[3].last_year.orders"""
    return path.endswith(".orders")


def name_scopes(line, named, sentence_ends):
    """Work out which part of the line belongs to each named item.
    Normal case: from the end of the name to the next name or the end of the sentence.
    Bracket case: if the name is followed straight away by a bracket,
    as in "Texas (-$25.7K)", only the bracket belongs to the name."""
    scopes = []  # (from, to, item name)
    for i, (start, end, key) in enumerate(named):
        bracket = re.match(r"\s*\(([^)]*)\)", line[end:])
        if bracket:
            scopes.append((end, end + bracket.end(), key))
            continue
        stop = len(line)
        if i + 1 < len(named):
            stop = named[i + 1][0]
        stop = min([stop] + [s for s in sentence_ends if s >= end])
        scopes.append((end, stop, key))
    return scopes


def count_words(text):
    """Count pieces of text between spaces, ignoring markdown symbols on their own."""
    return sum(1 for piece in text.split() if re.search(r"\w", piece))


def count_bullets(text):
    """Return (top-level bullets, sub-bullets). A bullet is a line starting with
    -, *, + or • and a space. Indented by 2+ spaces or a tab = sub-bullet."""
    top = sub = 0
    for indent in re.findall(r"^([ \t]*)[-*+•][ \t]+", text, re.MULTILINE):
        if len(indent.expandtabs(4)) >= 2:
            sub += 1
        else:
            top += 1
    return top, sub


# Step 4: Choose the files: from the command line, or the defaults
args = sys.argv[1:]
if len(args) not in (0, 2):
    print("Usage: python check_commentary.py [COMMENTARY.md SUMMARY.json]")
    sys.exit(2)
commentary_file = Path(args[0]) if args else DEFAULT_COMMENTARY
json_file = Path(args[1]) if args else DEFAULT_JSON
for f in (commentary_file, json_file):
    if not f.exists():
        print(f"File not found: {f}")
        sys.exit(2)
print(f"Checking {commentary_file} against {json_file}\n")

# Step 5: Load both files
commentary = commentary_file.read_text(encoding="utf-8")
json_data = json.loads(json_file.read_text(encoding="utf-8"))
json_numbers = collect_json_numbers(json_data)
week_dates = chosen_week_dates(json_data)
allowed_dates = collect_allowed_dates(json_data, week_dates) if week_dates else {}
items = collect_items(json_data)
name_finder = item_name_pattern(items) if items else None

# Step 6: Check each line of the commentary
counts = {"NOT FOUND": 0, "WRONG ITEM": 0, "WRONG FIELD": 0, "VERIFIED*": 0}
for line_no, line in enumerate(commentary.splitlines(), start=1):
    results = []  # (position in line, status, number as written, detail)

    # 6a: Dates (only if the JSON has a chosen week). Checked against the
    # allowed periods, then blanked out so their numbers are not checked again.
    if week_dates:
        for m in DATE_PATTERN.finditer(line):
            for written, matched_date in check_date(m.group(0), allowed_dates):
                if matched_date:
                    results.append((m.start(), "VERIFIED", written, f"{allowed_dates[matched_date]}: {matched_date}"))
                else:
                    results.append((m.start(), "NOT FOUND", written,
                                    "(date outside every period recorded in the JSON)"))
        line = DATE_PATTERN.sub(lambda m: " " * len(m.group(0)), line)

    # 6b: Item names. Remember where each one sits, then blank it out
    # (so the numbers inside a band name like "21-40%" are not checked as data).
    named = []  # (start, end, item name as in JSON)
    if name_finder:
        for m in name_finder.finditer(line):
            # Find which JSON item this is (the text may use a different dash)
            key = next(n for n in items if re.sub(r"[-–—]", "-", n) == re.sub(r"[-–—]", "-", m.group(0)))
            named.append((m.start(), m.end(), key))
            if re.search(r"\d", key):
                results.append((m.start(), "VERIFIED", m.group(0), f"{items[key]['kind']} name in JSON"))
        line = name_finder.sub(lambda m: " " * len(m.group(0)), line)
    sentence_ends = [m.start() for m in SENTENCE_END.finditer(line)]

    scopes = name_scopes(line, named, sentence_ends)

    # 6c: All other numbers
    for written, value, tolerance, pos in parse_numbers(line):
        # Which item does this number belong to? The item whose part of the line holds it.
        owner = next((key for start, stop, key in scopes if start <= pos < stop), None)

        # A number followed by the word "orders" may only match an orders field
        after = line[pos + len(written):]
        wants_orders = re.match(r"\s+orders?\b", after, re.IGNORECASE) is not None

        def only_allowed(numbers):
            return [(v, p) for v, p in numbers if is_orders_field(p)] if wants_orders else numbers

        field_note = " (orders field)" if wants_orders else ""

        if owner:
            label = f"{owner} ({items[owner]['kind']})"
            # 1) A matching field of the named item
            path, sign_differs = find_match(value, tolerance, only_allowed(items[owner]["numbers"]))
            if path:
                status = "VERIFIED*" if sign_differs else "VERIFIED"
                results.append((pos, status, written, f"{label}: {path}"))
                continue
            # 2) A number from the brief
            reason = policy_reason(line[pos:])
            if reason:
                results.append((pos, "POLICY", written, reason))
                continue
            # 3) The named item has the number, but in the wrong kind of field
            path, _ = find_match(value, tolerance, items[owner]["numbers"])
            if path:
                results.append((pos, "WRONG FIELD", written,
                                f"follows {label}, needs an orders field, but only matches {path}"))
                continue
            # 4) Another item has it
            path, _ = find_match(value, tolerance, only_allowed(json_numbers))
            if path:
                results.append((pos, "WRONG ITEM", written,
                                f"follows {label}, but only matches {path}"))
            else:
                results.append((pos, "NOT FOUND", written, f"(follows {label}{field_note})"))
            continue

        # No named item: allowed list first, then anywhere in the JSON
        reason = policy_reason(line[pos:])
        if reason:
            results.append((pos, "POLICY", written, reason))
            continue
        path, sign_differs = find_match(value, tolerance, only_allowed(json_numbers))
        if path:
            status = "VERIFIED*" if sign_differs else "VERIFIED"
            results.append((pos, status, written, path))
            continue
        path, _ = find_match(value, tolerance, json_numbers) if wants_orders else (None, False)
        if path:
            results.append((pos, "WRONG FIELD", written, f"needs an orders field, but only matches {path}"))
        else:
            results.append((pos, "NOT FOUND", written, field_note.strip()))

    # 6d: Print this line's results in the order they appear in the text
    for _, status, written, detail in sorted(results, key=lambda r: r[0]):
        if status in counts:
            counts[status] += 1
        arrow = "-> " if status in ("VERIFIED", "VERIFIED*", "POLICY") else ""
        print(f"{status:<11} line {line_no:>2}  {written:<16} {arrow}{detail}")

# Step 7: Length check
words = count_words(commentary)
bullets, sub_bullets = count_bullets(commentary)
print()
print(f"LENGTH      words: {words} (limit {MAX_WORDS}), bullets: {bullets} (limit {MAX_BULLETS}), "
      f"sub-bullets: {sub_bullets} (none allowed)")

# Step 8: Final result. The PASS/FAIL line must stay last, because run_eval.py reads it.
problems = []
if counts["VERIFIED*"]:
    print(f"* {counts['VERIFIED*']} number(s) match only if the sign is ignored. "
          "Check the wording says 'lost', 'fell' or similar.")
if counts["NOT FOUND"] or counts["WRONG ITEM"] or counts["WRONG FIELD"]:
    problems.append(f"{counts['NOT FOUND']} number(s) not found, "
                    f"{counts['WRONG ITEM']} matched the wrong item, "
                    f"{counts['WRONG FIELD']} matched the wrong field")
if words > MAX_WORDS:
    problems.append(f"too long ({words} words, limit {MAX_WORDS})")
if bullets > MAX_BULLETS:
    problems.append(f"too many bullets ({bullets}, limit {MAX_BULLETS})")
if sub_bullets:
    problems.append(f"{sub_bullets} sub-bullet(s), none allowed")
if problems:
    print(f"FAIL: {'; '.join(problems)}.")
    sys.exit(1)
print("PASS: every number in the commentary is in the JSON, against the right item, "
      "and the length is within the limits.")
