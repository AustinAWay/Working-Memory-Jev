"""Start the local application, optionally opening its browser page."""
import argparse
import json
import threading
import time
import urllib.request
import webbrowser

import uvicorn

URL = "http://127.0.0.1:8765"


def already_running():
    try:
        with urllib.request.urlopen(URL + "/api/health", timeout=.5) as response:
            health = json.load(response)
            return isinstance(health, dict) and health.get("app") == "passage"
    except (OSError, ValueError, RecursionError):
        return False


def open_when_ready():
    for _ in range(40):
        if already_running():
            webbrowser.open(URL)
            return
        time.sleep(.25)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Passage on this computer.")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if already_running():
        print(f"Passage is already running at {URL}")
        if not args.no_browser:
            webbrowser.open(URL)
    else:
        print(f"Passage: {URL}\nKeep this window open. Press Control-C to stop.", flush=True)
        if not args.no_browser:
            threading.Thread(target=open_when_ready, daemon=True).start()
        uvicorn.run("backend.server:app", host="127.0.0.1", port=8765, log_level="warning", access_log=False)
