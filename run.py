#!/usr/bin/env python3
"""Single-command launcher for Qwen Book Studio (opens at http://127.0.0.1:8000/studio)."""

from __future__ import annotations

import os
import sys
from pathlib import Path
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn


def main() -> None:
    host = os.getenv("BOOK_STUDIO_HOST", "127.0.0.1")
    port = int(os.getenv("BOOK_STUDIO_PORT", "8000"))
    url = f"http://{host}:{port}/studio"
    print(f"Qwen Book Studio starting at {url}")
    if os.getenv("BOOK_STUDIO_NO_BROWSER", "").lower() not in ("1", "true", "yes"):
        def _open():
            time.sleep(1.2)
            try:
                webbrowser.open(url)
            except Exception:
                pass
        threading.Thread(target=_open, daemon=True).start()
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
