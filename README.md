# Counterplay: a strategic response simulator (Atenos challenge, PromptHack 05)

Counterplay war-games a leadership team's move against grounded outside **and** inside actors. It follows Atenos' six steps: choose move → actors react → update world → company responds → next round → compare. It runs 24/7 on Maritime as a watch over the decision's tripwires.

- **The entry:** [WRITEUP.md](WRITEUP.md)
- **The leadership pre-read:** `outputs/preread.html` (open in a browser; diagrams need internet for mermaid)
- **Notes:** [data map](notes/data_map.md), [planted findings, verified](notes/planted_findings.md), [one verbose run (Checkpoint 3)](notes/cp3_timeline.md)

## Quick start

```bash
pip install -r requirements.txt
python -m counterplay.demo      # offline, cached: tests -> compare -> pre-read -> replay (~10 s)
```

On Windows without `make`, run the module commands listed in the [Makefile](Makefile).

## Layout

```
counterplay/
  data.py               load CSVs; evidence_exists() validates every citation
  llm.py                OpenRouter/Anthropic wrapper: disk cache, retries, pydantic JSON, cost ledger, budget guard
  world/                state.py (WorldState + causal trace), economics.py (deterministic), calibrate.py, params.py
  actors/               cards/*.yaml (14 actors), actor.py (LLM contract + validation)
  engine/               moves.yaml, levers.py, surprises.py, company.py, round.py, montecarlo.py, compare.py
  report/               preread.py, cascades.py (mermaid)
  agent/                server.py (Maritime /health + /chat), watch.py, chat.py, replay.py
tests/                  test_economics.py, test_planted_findings.py
outputs/                runs/, compare.json, preread.{md,html}, llm_cost.json, cache/
```

## Environment

`.env` (never committed): `OPENROUTER_API_KEY`, `PROVIDER=openrouter`, `MODEL_ACTOR=anthropic/claude-haiku-5.5`, `MODEL_SYNTH=anthropic/claude-sonnet-5.5`, `BUDGET_USD=10`.

## Maritime

```bash
maritime login
# create (secrets as env; state, cache and cost ledger on the persistent /data disk)
maritime create counterplay --repo https://github.com/<you>/counterplay -b main --disk 5   -e OPENROUTER_API_KEY=... -e PROVIDER=openrouter -e MODEL_ACTOR=anthropic/claude-haiku-5.5   -e MODEL_SYNTH=anthropic/claude-sonnet-5.5 -e BUDGET_USD=2 -e COUNTERPLAY_STATE=/data/counterplay   -e CACHE_DIR=/data/counterplay/cache -e COST_FILE=/data/counterplay/llm_cost.json
maritime triggers create counterplay --type cron --cron "0 5 * * *" --prompt "daily watch"   # 07:00 Helsinki
maritime triggers create counterplay --type webhook
# redeploy after a push: rebuild from GitHub (plain `maritime deploy counterplay` restarts the old image)
maritime deploy counterplay --source github --repo https://github.com/<you>/counterplay --branch main -w
maritime chat counterplay "replay start 2026-11-01"
maritime logs counterplay -f
```

Connect Telegram in the Maritime dashboard. Messages the agent understands: `daily watch`, `replay start <date>`, `tick [n]`, `what if ...`, `results`, `pre-read`.
