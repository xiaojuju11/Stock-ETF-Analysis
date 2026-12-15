"""Local workstation launcher. Reuse a healthy instance, never open an unrelated service."""

import argparse
import json
import os
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path


def ready(url):
    try:
        with urllib.request.urlopen(url + "/api/state", timeout=1) as res:
            body = json.load(res)
            return "sectors" in body and "runs" in body and "schedule" in body
    except (OSError, ValueError):
        return False


def open_after_start(url):
    for _ in range(120):
        if ready(url):
            webbrowser.open(url)
            return
        time.sleep(0.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use a separate, clearly labeled synthetic database",
    )
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    port = args.port or (8766 if args.demo else 8765)
    url = f"http://127.0.0.1:{port}"
    if args.demo:
        os.environ["ETF_MODE"] = "demo"
        os.environ["ETF_DB"] = str(Path(__file__).resolve().parent / "data" / "demo.db")
    if ready(url):
        print("Already running at", url)
        if not args.no_browser:
            webbrowser.open(url)
    else:
        import uvicorn

        if not args.no_browser:
            threading.Thread(target=open_after_start, args=(url,), daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=port)
