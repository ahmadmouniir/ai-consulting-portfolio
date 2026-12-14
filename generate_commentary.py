"""Ask Claude to write the weekly sales commentary, save it, and log the cost.

Reads:   prompts/weekly_commentary.md (instructions), data/weekly_summary.json (numbers)
Writes:  output/weekly_commentary_<week start>_<model>.md, plus one row in output/run_log.csv

Run:     python generate_commentary.py
         python generate_commentary.py --model claude-sonnet-5-5

The API key is read from the .env file and is never printed.
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    import anthropic
    from dotenv import load_dotenv
except ImportError:
    print("A required package is missing. Run: python -m pip install anthropic python-dotenv")
    sys.exit(1)

# ============================================================
# SETTINGS - check prices at:
# https://platform.claude.com/docs/en/about-claude/pricing
# Prices last checked: 2026-12-14
# ============================================================
DEFAULT_MODEL = "claude-sonnet-5-5"

# US dollars per 1 million tokens: (input price, output price)
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-fable-5-2": (8.00, 40.00),
}

# Haiku 5.5 costs more when the input is over 100,000 tokens.
# Our input is far smaller, but this keeps the cost right if it ever grows.
LONG_INPUT_LIMIT = 100_000
LONG_INPUT_PRICES = {"claude-haiku-5-5": (0.50, 2.50)}

TIMEOUT_SECONDS = 60       # give up if there is no reply after this long
MAX_OUTPUT_TOKENS = 16000  # safety cap on output (includes the model's thinking)
# ============================================================

FOLDER = Path(__file__).parent
PROMPT_FILE = FOLDER / "prompts" / "weekly_commentary.md"
DATA_FILE = FOLDER / "data" / "weekly_summary.json"
OUTPUT_FOLDER = FOLDER / "output"
LOG_FILE = OUTPUT_FOLDER / "run_log.csv"
LOG_HEADER = ["run_time", "week_start", "model", "input_tokens", "output_tokens", "cost_usd"]


def stop(message):
    """Show a plain-English message and end the script."""
    print(message)
    sys.exit(1)


def calculate_cost(model, input_tokens, output_tokens):
    """Cost in dollars = tokens x price per million / 1,000,000."""
    input_price, output_price = PRICES[model]
    if input_tokens > LONG_INPUT_LIMIT and model in LONG_INPUT_PRICES:
        input_price, output_price = LONG_INPUT_PRICES[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def ask_claude(api_key, model, message):
    """Send the message to Claude, explaining any failure in plain English."""
    # max_retries=0: try once only, so the wait is never several times 60 seconds
    client = anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0)
    try:
        # No effort level is set, so the model uses its own default
        return client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": message}],
        )
    # The timeout check must come before the connection check,
    # because a timeout is a special type of connection error
    except anthropic.APITimeoutError:
        stop(f"No reply after {TIMEOUT_SECONDS} seconds, so I stopped waiting. Try again in a few minutes.")
    except anthropic.APIConnectionError:
        stop("Could not reach Claude. Check your internet connection and try again.")
    except anthropic.AuthenticationError:
        stop("Your API key was refused. Check the key in your .env file is correct and still active.")
    except anthropic.PermissionDeniedError:
        stop(f"Your API key is not allowed to use '{model}'. Check its permissions in the Claude Console.")
    except anthropic.NotFoundError:
        stop(f"The model '{model}' was not found. Check the model name.")
    except anthropic.RateLimitError:
        stop("Too many requests, or a usage limit was reached. Wait a minute and try again.")
    except anthropic.APIStatusError as error:
        # Low credit arrives as a general error, so we recognise it by code or wording
        if error.status_code == 402 or "credit balance" in str(error.message).lower():
            stop("Your API credit is too low. Add credit under Billing in the Claude Console, then try again.")
        if error.status_code >= 500:
            stop("Claude is having a temporary problem or is very busy. Try again in a few minutes.")
        stop(f"Claude could not process the request (error {error.status_code}): {error.message}")


def main():
    # Step 1: choose the model (only models with a known price are allowed)
    parser = argparse.ArgumentParser(description="Write the weekly sales commentary with Claude.")
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=list(PRICES),
                        help=f"which Claude model to use (default: {DEFAULT_MODEL})")
    model = parser.parse_args().model

    # Step 2: read the instructions and the data
    try:
        instructions = PROMPT_FILE.read_text(encoding="utf-8")
        data_text = DATA_FILE.read_text(encoding="utf-8")
        week_start = json.loads(data_text)["chosen_week"]["start_monday"]
    except FileNotFoundError as error:
        stop(f"File not found: {error.filename}")
    except (json.JSONDecodeError, KeyError):
        stop("weekly_summary.json is damaged or has no week start date. Run prepare_weekly_summary.py again.")

    # Step 3: load the API key (it stays hidden)
    load_dotenv(FOLDER / ".env")
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        stop("No API key found. Add a line like ANTHROPIC_API_KEY=... to your .env file.")

    # Step 4: check the log can be written BEFORE paying for a reply
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    try:
        LOG_FILE.open("a").close()
    except PermissionError:
        stop("Cannot write to output/run_log.csv. If it is open in Excel, close it and try again.")

    # Step 5: send the instructions and the data together
    print(f"Asking {model} to write the commentary for the week starting {week_start}...")
    message = f"{instructions}\n\n# Data (weekly_summary.json)\n{data_text}"
    response = ask_claude(api_key, model, message)

    # Step 6: log the run first, because it is charged even if the reply is unusable
    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens
    cost = calculate_cost(model, input_tokens, output_tokens)
    row = [datetime.now().strftime("%Y-%m-%d %H:%M:%S"), week_start, model,
           input_tokens, output_tokens, f"{cost:.6f}"]
    is_new_log = LOG_FILE.stat().st_size == 0
    with LOG_FILE.open("a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if is_new_log:
            writer.writerow(LOG_HEADER)
        writer.writerow(row)

    # Step 7: check the reply is complete before saving it
    if response.stop_reason == "refusal":
        stop("The model declined to write this commentary. Nothing was saved, but the run was logged.")
    if response.stop_reason == "max_tokens":
        stop("The reply was cut off before the end. Nothing was saved, but the run was logged.")
    commentary = "".join(block.text for block in response.content if block.type == "text").strip()
    if not commentary:
        stop("The reply was empty. Nothing was saved, but the run was logged.")

    # Step 8: save the commentary (the same week and model replaces the earlier version)
    output_file = OUTPUT_FOLDER / f"weekly_commentary_{week_start}_{model}.md"
    output_file.write_text(commentary + "\n", encoding="utf-8")
    print(f"Saved: output/{output_file.name}")
    print(f"Tokens: {input_tokens} in, {output_tokens} out. Cost: ${cost:.6f}")


if __name__ == "__main__":
    main()
