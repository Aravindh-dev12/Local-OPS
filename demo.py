from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from urllib.request import Request, urlopen

EVENTS = [
    {
        "source_app": "Slack",
        "title": "Priya — Acme workspace",
        "body": "Client wants the revised pricing by 4 PM today."
    },
    {
        "source_app": "Outlook",
        "title": "Acme contract",
        "body": "Please send the updated contract together with the revised proposal."
    },
    {
        "source_app": "Microsoft Teams",
        "title": "Finance approval — Acme",
        "body": "Finance approved ₹4,20,000 for the Acme proposal."
    },
    {
        "source_app": "Outlook",
        "title": "Invoice #NS-204",
        "body": "Payment is blocked until the GST number is corrected. Please send the invoice today."
    },
    {
        "source_app": "Slack",
        "title": "GreenGrid monitoring",
        "body": "Urgent: inverter monitoring stopped updating and operations cannot see today's data."
    },
]


def post(event):
    data = json.dumps(event).encode()
    req = Request(
        "http://127.0.0.1:7860/api/demo-event",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=5) as r:
        r.read()


if __name__ == "__main__":
    proc = subprocess.Popen([sys.executable, "run.py"])
    try:
        time.sleep(2)
        for event in EVENTS:
            post(event)
            time.sleep(1.2)
        print("Demo events injected. Open http://127.0.0.1:7860")
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
