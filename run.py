"""Launch the Clypeus Vigilans local dashboard."""
from __future__ import annotations

import argparse
import socket
import threading
import webbrowser

from sentinel.server import SentinelServer


def main() -> None:
    parser = argparse.ArgumentParser(description="Clypeus Vigilans local security dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    url = f"http://{args.host}:{args.port}"
    # The login task keeps one sensor alive. Opening the shortcut again should
    # focus the existing local dashboard instead of failing on a busy port.
    try:
        with socket.create_connection((args.host, args.port), timeout=0.25):
            if not args.no_browser:
                webbrowser.open(url)
            return
    except OSError:
        pass
    server = SentinelServer((args.host, args.port))
    print(f"Clypeus Vigilans available at {url}")
    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nClosing Clypeus Vigilans...")
        server.shutdown()


if __name__ == "__main__":
    main()
