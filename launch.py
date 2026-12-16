"""Local workstation launcher. Reuse a healthy instance, never open an unrelated service."""

import argparse
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path


def port_in_use(port, host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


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
    elif port_in_use(port):
        print(
            f"端口 {port} 已被其他程序占用，请关闭占用进程或改用 --port 参数指定其他端口（例如：python launch.py --port {port + 1}）。",
            file=sys.stderr,
        )
        raise SystemExit(1)
    else:
        import uvicorn

        if not args.no_browser:
            threading.Thread(target=open_after_start, args=(url,), daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=port)
