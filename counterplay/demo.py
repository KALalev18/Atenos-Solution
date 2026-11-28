"""make demo: the whole thing on cached results, offline, in under a minute.

1. deterministic economics + planted-findings tests
2. STEP 6 COMPARE from the saved Monte Carlo runs
3. leadership pre-read (verdict from the LLM cache)
4. replay of the always-on watch from 2026-11-01 to 2027-02-05
"""
import os
import subprocess
import sys
import time

os.environ["COUNTERPLAY_OFFLINE"] = "1"  # never call an LLM; cache only
os.environ.setdefault("COUNTERPLAY_STATE", "outputs/agent_demo")


def main():
    t0 = time.time()
    print("== 1. tests (economics + planted findings)")
    subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True)
    print("\n== 2. STEP 6 COMPARE from saved runs")
    from counterplay.engine import compare
    out = compare.build()
    for m, s in out["main"].items():
        k = s["kpis"]
        print(f"  {m}: growth {k['revenue_growth_pct']['median']:.2f}% | SEA uplift {k['sea_uplift_vs_plan_pct']['median']:.0f}% of plan"
              f" | renewals {k['renewal_rate_pct']['median']:.0f}% | findings {s['findings']}")
    print("\n== 3. pre-read")
    from counterplay.report import preread
    preread.render()
    print("\n== 4. replay: the always-on watch, 2026-11-01 -> 2027-02-05")
    from counterplay.agent import replay
    replay.run("2026-11-01", "2027-02-05", speed=0, every=1)
    print(f"\nDone in {time.time()-t0:.0f}s. Open outputs/preread.html")


if __name__ == "__main__":
    main()
