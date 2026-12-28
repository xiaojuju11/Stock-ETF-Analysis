"""Local workstation launcher. Reuse a healthy instance, never open an unrelated service."""

import argparse
import json
import os
import socket
import ssl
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


def ready(url, cert=None):
    try:
        ctx = ssl.create_default_context(cafile=str(cert)) if cert else None
        with urllib.request.urlopen(url + "/api/session", timeout=1,context=ctx) as res:
            body = json.load(res)
            return body.get("app") == "stock-etf"
    except (OSError, ValueError):
        return False


def open_after_start(url,cert):
    for _ in range(120):
        if ready(url,cert):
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
    url = f"https://127.0.0.1:{port}"
    if args.demo:
        os.environ["ETF_MODE"] = "demo"
        os.environ["ETF_DB"] = str(Path(__file__).resolve().parent / "data" / "demo.db")
    from app import db, security
    cert,key = security.tls_files(db.db_path())
    print("本机 HTTPS 证书",cert,flush=True)
    if ready(url,cert):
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
            threading.Thread(target=open_after_start, args=(url,cert), daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=port,
                    ssl_certfile=str(cert),ssl_keyfile=str(key),proxy_headers=False)
