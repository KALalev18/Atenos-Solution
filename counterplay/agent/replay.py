"""Replay mode (the demo): a fake clock walks day by day from REPLAY_FROM,
feeding CSV rows as if they arrived live, plus the scripted Jan/Feb 2027
tariff events. Quiet days print one line; days with alerts print the digest.

python -m counterplay.agent.replay --from 2026-11-01 --to 2027-02-05 --speed 0.5
(--speed = seconds per simulated day; the brief's live demo uses 60)
"""
from __future__ import annotations

import argparse
import time
from datetime import date, timedelta

from counterplay.agent import watch


def run(start: str, end: str, speed: float, every: int = 1) -> None:
    st = watch.STATE_DIR / "watch_state.json"
    if st.exists():
        st.unlink()
    d, stop = date.fromisoformat(start), date.fromisoformat(end)
    while d <= stop:
        txt = watch.digest(d.isoformat())
        if "! " in txt:
            print("\n" + "=" * 100 + "\n" + txt, flush=True)
        else:
            print(f"{d.isoformat()}  all instruments unchanged", flush=True)
        time.sleep(speed)
        d += timedelta(days=every)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="2026-11-01")
    ap.add_argument("--to", dest="end", default="2027-02-05")
    ap.add_argument("--speed", type=float, default=0.3)
    ap.add_argument("--every", type=int, default=1)
    a = ap.parse_args()
    run(a.start, a.end, a.speed, a.every)
