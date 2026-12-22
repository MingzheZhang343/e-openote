"""CLI entry point for launching e-openote locally."""

from __future__ import annotations

import argparse
import json
import socket
import threading
import urllib.request
import webbrowser

import uvicorn

APP_VERSION = "1.0.4"


def _is_port_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _running_version(host: str, port: int) -> str:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://{host}:{port}/api/health", timeout=1.0) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
            return str(data.get("version", ""))
    except Exception:
        return ""


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch e-openote local Chemistry ELN")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if _is_port_open(args.host, args.port):
        running_ver = _running_version(args.host, args.port)
        if running_ver and running_ver != APP_VERSION:
            print("=" * 60)
            print(f"  [WARNING] An older e-openote server (v{running_ver}) is still")
            print(f"  running at {url} (current version: v{APP_VERSION}).")
            print("  Please close the old minimized e-openote console window")
            print("  and double-click e-openote.lnk again to load updates!")
            print("=" * 60)
        else:
            print(f"e-openote is already running at {url}. Opening browser...")
        if not args.no_browser:
            webbrowser.open(url)
        return

    print("=" * 56)
    print("  e-openote  |  Local-First Personal Chemistry ELN")
    print(f"  Running at :  {url}")
    print("  Mode       :  100% offline (local JSON + attachments)")
    print("  Press Ctrl+C to stop.")
    print("=" * 56)

    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    uvicorn.run("backend.main:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
