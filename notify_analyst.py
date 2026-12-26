"""Send a short Slack message to the analyst, through the n8n webhook.

Used by run_weekly_report.py:
  from notify_analyst import notify
  notify("The report is waiting for review.")

A message counts as sent only if n8n replies HTTP 200 and the reply says "ok": true.
A Slack problem never stops the script that called notify(): it prints one line and returns False.
n8n's raw reply is never printed.
"""

import json
import socket
import urllib.error
import urllib.request

# SETTING: the n8n webhook address that posts the Slack message
N8N_WEBHOOK_URL = "http://localhost:5678/webhook/analyst-alert"
TIMEOUT_SECONDS = 15


def reply_is_ok(reply_text):
    """True only if n8n's reply has "ok": true. The reply may be one object or a list holding one."""
    try:
        reply = json.loads(reply_text)
    except ValueError:
        return False
    if isinstance(reply, list) and len(reply) == 1:
        reply = reply[0]
    return isinstance(reply, dict) and reply.get("ok") is True


def post_to_n8n(text):
    """POST the text to n8n. Returns "" if it was sent, otherwise a short fixed reason."""
    body = json.dumps({"text": text}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(N8N_WEBHOOK_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
            reply_text = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError:
        # n8n answered, but with an error code (e.g. 404 webhook not active, 500 workflow error)
        return "n8n replied with an error"
    except urllib.error.URLError as error:
        # A timeout while connecting is reported here too
        if isinstance(error.reason, (TimeoutError, socket.timeout)):
            return "no answer in time"
        return "n8n could not be reached"
    except (TimeoutError, socket.timeout):
        return "no answer in time"

    if status != 200:
        return "n8n replied with an error"
    if not reply_is_ok(reply_text):
        return "n8n did not confirm it"
    return ""


def notify(text):
    """Send one Slack message. Returns True if it was sent, False if not. Never raises an error."""
    try:
        problem = post_to_n8n(text)
    except Exception:
        # Safety net: whatever went wrong, the caller must be able to carry on
        problem = "unexpected problem"

    if problem:
        print(f"SLACK: message NOT sent ({problem})")
        return False
    print("SLACK: message sent")
    return True
