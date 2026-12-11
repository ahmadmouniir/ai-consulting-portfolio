"""Send one short test message to Claude and show the reply and token usage.

The API key is read from the .env file and is never printed.
"""

import os
import sys

# Step 1: check the two packages are installed, with a plain-English hint if not
try:
    import anthropic
    from dotenv import load_dotenv
except ImportError:
    print("A required package is missing. Run: python -m pip install anthropic python-dotenv")
    sys.exit(1)

MODEL = "claude-haiku-5-5"
QUESTION = "In one sentence, what is a weekly sales report for?"

# Step 2: load the .env file into environment variables (the key stays hidden)
load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")

if not api_key:
    print("No API key found. Add a line like ANTHROPIC_API_KEY=... to your .env file.")
    sys.exit(1)

# Step 3: send the question to Claude
client = anthropic.Anthropic(api_key=api_key)

try:
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,                  # upper limit on reply length
        output_config={"effort": "low"},  # simple question, so keep thinking light
        messages=[{"role": "user", "content": QUESTION}],
    )
except anthropic.AuthenticationError:
    print("The API key was rejected. Check it is correct and still active.")
    sys.exit(1)
except anthropic.PermissionDeniedError:
    print("The API key does not have permission to use this model.")
    sys.exit(1)
except anthropic.NotFoundError:
    print(f"The model '{MODEL}' was not found. Check the model name.")
    sys.exit(1)
except anthropic.RateLimitError:
    print("Too many requests right now. Wait a minute and try again.")
    sys.exit(1)
except anthropic.APIConnectionError:
    print("Could not reach the Claude API. Check your internet connection.")
    sys.exit(1)
except anthropic.APIStatusError as e:
    # Covers anything else the API sends back, e.g. low credit balance
    print(f"The API returned an error (status {e.status_code}): {e.message}")
    sys.exit(1)

# Step 4: check the model actually answered (it can decline a request)
if response.stop_reason == "refusal":
    print("The model declined to answer this request.")
    sys.exit(1)

# Step 5: print the reply (only the text parts) and the token counts
reply = "".join(block.text for block in response.content if block.type == "text")
print("Reply:", reply.strip())
print("Input tokens: ", response.usage.input_tokens)
print("Output tokens:", response.usage.output_tokens)
