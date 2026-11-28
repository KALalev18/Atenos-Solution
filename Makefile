.PHONY: demo test simulate report agent replay

demo:            ## everything on cached results, offline, < 1 min
	python -m counterplay.demo

test:
	python -m pytest -q

simulate:        ## Monte Carlo (uses the LLM; cached calls are free)
	python -m counterplay.engine.montecarlo --moves M1 M2 M3 --runs 6
	python -m counterplay.engine.compare --make-m4
	python -m counterplay.engine.montecarlo --moves M4 --runs 6
	python -m counterplay.engine.montecarlo --moves M1 --runs 6 --outside-only
	python -m counterplay.engine.montecarlo --moves M1 --runs 3 --tariff hold
	python -m counterplay.engine.montecarlo --moves M1 --runs 3 --tariff us_assembly
	python -m counterplay.engine.montecarlo --moves M1 M2 --runs 3 --force-deal
	python -m counterplay.engine.compare

report:
	python -m counterplay.report.preread

agent:           ## the Maritime HTTP agent locally (PORT=8080)
	python -m counterplay.agent.server

replay:          ## live-style replay for the demo video (2 s per simulated day)
	python -m counterplay.agent.replay --from 2026-11-01 --to 2027-02-05 --speed 2

robustness:      ## assumption sweep (free) + cross-model + counterfactual (~$0.15)
	python -m counterplay.engine.robustness --llm
