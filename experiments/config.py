"""
experiments/config.py
=====================
All experiment settings in one place. Change numbers here, not in the code.

RUN MATRIX (255 runs in total)
------------------------------
Model llama70b (meta-llama/llama-3.3-70b-instruct):
  RQ1  15 tasks x 3 conditions (pipeline, single, hub) x 2 repeats   =  90
  RQ2   5 hard tasks x hub with 1/2/3 review rounds x 2 repeats      =  30
  RQ3  15 tasks x pipeline x verification off/on x 2 repeats         =  60
Model llama8b (meta-llama/llama-3.1-8b-instruct):
  RQ1  15 tasks x 3 conditions x 1 repeat                            =  45
  RQ3  15 tasks x pipeline x verification off/on x 1 repeat          =  30
                                                             TOTAL   = 255

PHASES (the runner does them in this order)
-------------------------------------------
  Phase 1: all PIPELINE runs (RQ1 + RQ3). Their token use sets the budget.
  Phase 2: SINGLE and HUB runs for RQ1, each capped at
           BUDGET_FACTOR x (pipeline's average tokens on the same task + model).
           -> this is the "equal compute" rule.
  Phase 3: RQ2 rounds sweep (hub with 1, 2, 3 review rounds, no token cap,
           because RQ2 measures how cost grows with rounds).
"""
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parent
TASKS_FILE = EXP_DIR / "tasks.json"
CACHE_DIR = EXP_DIR / "cache"
CACHE_FILE = CACHE_DIR / "tool_cache.json"            # real tool data (from cache_tools.py)
MOCK_CACHE_FILE = CACHE_DIR / "tool_cache_mock.json"  # fake tool data for --mock
RESULTS_DIR = EXP_DIR / "results"

# ---- models (same OpenRouter key for both) ------
MODELS = {
    "llama70b": "meta-llama/llama-3.3-70b-instruct",
    "llama8b": "meta-llama/llama-3.1-8b-instruct",
}

# ---- run settings -----
TEMPERATURE = 0.3          # low but not zero, so repeats differ a little
MAX_WORKERS = 5            # runs in parallel (OpenRouter paid models have no hard rate limit)
MAX_SPEND_USD = 6.00       # the runner stops starting new runs once this is spent
BUDGET_FACTOR = 1.25       # equal-compute cap = 1.25 x pipeline's average tokens
DEFAULT_BUDGET = 30000     # used only if no pipeline reference exists yet
HUB_ROUNDS_RQ1 = 1         # hub in RQ1 may review the plan once
HUB_ROUNDS_SWEEP = [1, 2, 3]

# How many repeats per model and experiment
REPEATS = {
    "llama70b": {"rq1": 2, "rq2": 2, "rq3": 2},
    "llama8b": {"rq1": 1, "rq2": 0, "rq3": 1},   # rq2 = 0 -> no rounds sweep for the 8B model
}

# Pilot = a small free-of-surprises test run before the full experiment
PILOT_TASKS = ["E01", "H01"]


def make_run_id(spec: dict) -> str:
    return (f"{spec['experiment']}|{spec['model_key']}|{spec['task_id']}|{spec['condition']}"
            f"|r{spec['max_rounds']}|v{int(spec['verify'])}|i{int(spec['inject'])}|rep{spec['repeat']}")


def build_run_plan(tasks: list, model_keys: list, pilot: bool = False, only: set | None = None) -> list:
    """Return the full list of runs. Each run is a dict ("spec")."""
    runs = []

    def add(phase, experiment, model_key, task, condition, repeat, verify=False, inject=False, max_rounds=0):
        spec = {"phase": phase, "experiment": experiment, "model_key": model_key,
                "task_id": task["id"], "tier": task["tier"], "condition": condition,
                "repeat": repeat, "verify": verify, "inject": inject, "max_rounds": max_rounds}
        spec["run_id"] = make_run_id(spec)
        runs.append(spec)

    if pilot:
        # 6 runs: 2 tasks x 3 conditions, 70B model, RQ1 only
        for task in [t for t in tasks if t["id"] in PILOT_TASKS]:
            add(1, "rq1", "llama70b", task, "pipeline", 1)
            add(2, "rq1", "llama70b", task, "single", 1)
            add(2, "rq1", "llama70b", task, "hub", 1, max_rounds=HUB_ROUNDS_RQ1)
        return runs

    for model_key in model_keys:
        reps = REPEATS[model_key]
        for task in tasks:
            for rep in range(1, reps["rq1"] + 1):
                add(1, "rq1", model_key, task, "pipeline", rep)
                add(2, "rq1", model_key, task, "single", rep)
                add(2, "rq1", model_key, task, "hub", rep, max_rounds=HUB_ROUNDS_RQ1)
            for rep in range(1, reps["rq3"] + 1):
                add(1, "rq3", model_key, task, "pipeline", rep, verify=False, inject=True)
                add(1, "rq3", model_key, task, "pipeline", rep, verify=True, inject=True)
            if task["tier"] == "hard":
                for rep in range(1, reps["rq2"] + 1):
                    for rounds in HUB_ROUNDS_SWEEP:
                        add(3, "rq2", model_key, task, "hub", rep, max_rounds=rounds)

    if only:
        runs = [r for r in runs if r["experiment"] in only]
    return runs
