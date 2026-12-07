"""
fetch_rates.py
Gets the latest USD exchange rates (EUR, JPY, ZAR, GBP) from the free
Frankfurter API and adds them to data/exchange_rates.csv.

Each run ADDS new rows to the file (it never deletes old ones), so over
time the file becomes a history of rates you can pivot in Excel.
"""

import csv
import json
import os
import socket
import sys
import urllib.error
import urllib.request
from datetime import datetime

# --- Step 1: Settings -------------------------------------------------------
BASE = "USD"
WANTED = ["EUR", "JPY", "ZAR", "GBP"]
URL = f"https://api.frankfurter.dev/v2/rates?base={BASE}&quotes={','.join(WANTED)}"
OUTPUT_FILE = os.path.join("data", "exchange_rates.csv")
COLUMNS = ["rate_date", "base", "currency", "rate", "fetched_at"]


def fetch_data():
    """Step 2: Ask the API for the rates. Returns the data, or None if it failed."""
    request = urllib.request.Request(URL, headers={"User-Agent": "fetch-rates-script"})
    try:
        # timeout=15 means: give up after 15 seconds instead of waiting forever
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as e:
        # We reached the website, but it answered with an error code
        if e.code >= 500:
            print(f"The exchange-rate service is having problems right now (error {e.code}). Try again later.")
        else:
            print(f"The exchange-rate service rejected the request (error {e.code}). The web address may have changed.")
    except urllib.error.URLError as e:
        # We could not reach the website at all
        if isinstance(e.reason, socket.timeout):
            print("The exchange-rate service took too long to answer. Check your connection and try again.")
        else:
            print("Could not connect to the exchange-rate service. Check your internet connection.")
    except (socket.timeout, TimeoutError):
        print("The exchange-rate service took too long to answer. Check your connection and try again.")
    except json.JSONDecodeError:
        print("The service answered, but not in the expected format. Nothing was saved.")
    return None


def extract_rates(data):
    """Step 3: Pick out the rows we need and check every currency is there."""
    # The API sends a list like: [{"date": "...", "quote": "EUR", "rate": 0.92}, ...]
    if not isinstance(data, list):
        print("The service answered, but the data looked different from usual. Nothing was saved.")
        return []

    fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # when this script ran
    rows = []
    for item in data:
        currency = item.get("quote")
        rate = item.get("rate")
        if currency not in WANTED:
            continue
        # Flag (not silently drop) any rate that isn't a real number
        if not isinstance(rate, (int, float)):
            print(f"Warning: the rate for {currency} was not a number ({rate!r}). Skipped that currency.")
            continue
        rows.append({
            "rate_date": item.get("date"),
            "base": item.get("base", BASE),
            "currency": currency,
            "rate": rate,
            "fetched_at": fetched_at,
        })

    # Tell the user about any currency that did not come back
    found = {row["currency"] for row in rows}
    missing = [c for c in WANTED if c not in found]
    if missing:
        print(f"Warning: no rate was returned for: {', '.join(missing)}. "
              f"The other currencies are still saved.")
    return rows


def load_saved_keys():
    """Step 4a: Read the CSV and list every (rate_date, currency) already saved.
    Like building a lookup column of 'date & currency' to check with COUNTIF."""
    if not os.path.exists(OUTPUT_FILE):
        return set()
    with open(OUTPUT_FILE, newline="", encoding="utf-8") as f:
        return {(row["rate_date"], row["currency"]) for row in csv.DictReader(f)}


def remove_already_saved(rows):
    """Step 4b: Keep only rows not saved before, and say which ones were skipped."""
    saved = load_saved_keys()
    new_rows = []
    for row in rows:
        if (row["rate_date"], row["currency"]) in saved:
            print(f"Already saved: {row['currency']} for {row['rate_date']} - skipped.")
        else:
            new_rows.append(row)
    return new_rows


def save_rates(rows):
    """Step 4c: Add the rows to the CSV (create it with headers if it's new)."""
    is_new_file = not os.path.exists(OUTPUT_FILE)
    try:
        with open(OUTPUT_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            if is_new_file:
                writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        print(f"Could not write to {OUTPUT_FILE}. Is it open in Excel? Close it and run again.")
        return False
    return True


def main():
    print(f"Fetching latest {BASE} exchange rates...")
    data = fetch_data()
    if data is None:
        sys.exit(1)

    rows = extract_rates(data)
    if not rows:
        print("No usable rates were received, so nothing was saved.")
        sys.exit(1)

    try:
        rows = remove_already_saved(rows)
    except (PermissionError, KeyError):
        print(f"Could not read {OUTPUT_FILE} to check for duplicates "
              f"(is it open in Excel, or were its column headers changed?). Nothing was saved.")
        sys.exit(1)

    if not rows:
        print("All rates for this date are already in the file. Nothing new to save.")
        return

    if save_rates(rows):
        # Step 5: Show the user what was saved
        print(f"\nSaved {len(rows)} rates to {OUTPUT_FILE}:")
        for row in rows:
            print(f"  1 {row['base']} = {row['rate']} {row['currency']}  (rate date {row['rate_date']})")
        print(f"Script ran at {rows[0]['fetched_at']}")


if __name__ == "__main__":
    main()
