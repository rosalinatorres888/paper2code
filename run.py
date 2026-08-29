#!/usr/bin/env python3
"""Start the server, but validate credentials BEFORE binding the port.

Why this exists rather than just `uvicorn app.main:app`:

uvicorn binds the socket first and runs the lifespan handler second. So a bad
key crashes the worker *after* the port is taken, and with --reload the parent
process survives holding that socket. The next attempt then fails with
"[Errno 48] Address already in use" — an error that says nothing about the
actual problem, which was the key.

Validating here means a misconfigured app never reaches the point of binding,
so it can never leave a zombie behind.
"""
from __future__ import annotations

import argparse
import socket
import sys


def port_owner(port: int, host: str = "127.0.0.1") -> bool:
    """True if something is already listening on host:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the paper2code server.")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--reload", action="store_true", help="restart on file changes")
    args = ap.parse_args()

    # 1. Credentials first — before uvicorn, before the socket.
    from app.config import get_settings  # imported late so the error is ours, not a traceback

    try:
        settings = get_settings()
    except RuntimeError as exc:
        print(f"\nConfiguration problem — not starting:\n\n{exc}\n", file=sys.stderr)
        return 1

    # 2. Then the port, with an actionable message instead of Errno 48.
    if port_owner(args.port, args.host):
        print(
            f"\nPort {args.port} is already in use.\n"
            f"  See what holds it:  lsof -nP -iTCP:{args.port} -sTCP:LISTEN\n"
            f"  Free it:            pkill -f 'uvicorn app.main:app'\n"
            f"  Or pick another:    python run.py --port {args.port + 1}\n",
            file=sys.stderr,
        )
        return 1

    import uvicorn

    print(f"Key OK · model {settings.claude_model} · http://{args.host}:{args.port}")
    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=args.reload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
