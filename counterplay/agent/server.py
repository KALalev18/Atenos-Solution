"""Maritime custom-agent contract: GET /health, POST /chat on $PORT.
Replies are the HTTP body (plain text), within 30 s. State lives on /data.

Messages:
  "daily watch ..."        (cron trigger)   -> watch digest for today (or the replay clock)
  "replay start 2026-11-01"                  -> start a replay clock; each "tick"/"daily watch" advances days
  "tick [n]"                                 -> advance the replay clock n days (default 1) and digest
  "next"                                     -> jump the replay clock to the next day with an alert
  "what if ..."                              -> parse into a move variant, instant answer + background Monte Carlo
  "results"                                  -> result of the last what-if
  "pre-read" / "summary"                     -> the leadership pre-read headline
  anything else                              -> help
"""
from __future__ import annotations

import json
import os
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from counterplay.agent import chat, watch

ROOT = Path(__file__).resolve().parents[2]
_lock = threading.Lock()


def _clock_file() -> Path:
    return watch.STATE_DIR / "replay_clock.json"


def _today() -> str:
    f = _clock_file()
    if f.exists():
        return json.loads(f.read_text())["date"]
    return os.getenv("COUNTERPLAY_TODAY", date.today().isoformat())


def _set_clock(d: str) -> None:
    watch.STATE_DIR.mkdir(parents=True, exist_ok=True)
    _clock_file().write_text(json.dumps({"date": d}))


def _advance(n: int) -> str:
    d = date.fromisoformat(_today()) + timedelta(days=n)
    _set_clock(d.isoformat())
    return d.isoformat()


def _preread_headline() -> str:
    p = ROOT / "outputs" / "preread.md"
    if not p.exists():
        return "No pre-read generated yet (run: python -m counterplay.report.preread)."
    txt = p.read_text(encoding="utf-8")
    return txt[:3500]


def handle(message: str, source: str = "") -> str:
    m = (message or "").strip()
    low = m.lower()
    with _lock:
        if low.startswith("replay start"):
            parts = m.split()
            d = parts[2] if len(parts) > 2 else "2026-11-01"
            st = watch.STATE_DIR / "watch_state.json"
            if st.exists():
                st.unlink()
            _set_clock(d)
            return f"Replay clock set to {d}.\n" + watch.digest(d)
        if low.startswith("replay stop"):
            if _clock_file().exists():
                _clock_file().unlink()
            return "Replay stopped; watching the real calendar."
        if low.startswith("next"):
            for _ in range(120):
                d = _advance(1)
                txt = watch.digest(d)
                if "! " in txt:
                    return txt
            return f"No alerts up to {d}."
        if low.startswith("tick") or (low.startswith("daily watch") and _clock_file().exists()):
            n = int(m.split()[1]) if low.startswith("tick") and len(m.split()) > 1 and m.split()[1].isdigit() else 1
            d = _advance(n)
            txt = watch.digest(d)
            if "! " not in txt and source != "scheduled":
                return (f"{d}: all instruments unchanged (Brno {watch.latest('brno-assembly-hours', d)[0]:g} h/wk, "
                        f"tariff-end {watch.latest('tariffs-end-probability', d)[0]:g}%). Send 'next' to jump to the next alert.")
            return txt
        if low.startswith("daily watch") or source == "scheduled":
            return watch.digest(_today())
    if low.startswith("what if") or low.startswith("what-if"):
        return chat.ask(m)
    if low.startswith("result"):
        return chat.results()
    if low.startswith("pre-read") or low.startswith("preread") or low.startswith("summary"):
        return _preread_headline()
    return __doc__.split("Messages:")[1]


class H(BaseHTTPRequestHandler):
    def _send(self, code: int, body: str, ctype="text/plain; charset=utf-8"):
        b = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/health"):
            return self._send(200, "ok")
        return self._send(404, "not found")

    def do_POST(self):
        if not self.path.startswith("/chat"):
            return self._send(404, "not found")
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n).decode("utf-8") if n else "{}"
        try:
            j = json.loads(raw)
        except json.JSONDecodeError:
            j = {"message": raw}
        msg = j.get("message") or j.get("prompt") or j.get("text") or json.dumps(j)[:500]
        try:
            reply = handle(msg, j.get("source", ""))
        except Exception as e:  # noqa: BLE001
            reply = f"Counterplay error: {e}"
        return self._send(200, json.dumps({"response": reply}), "application/json")

    def log_message(self, *a):  # quieter logs
        pass


def main():
    port = int(os.getenv("PORT", "8080"))
    print(f"Counterplay agent on 0.0.0.0:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
