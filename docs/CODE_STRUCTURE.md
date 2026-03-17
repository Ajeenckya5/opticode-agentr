# OptiCode-Agent — code layout and locations

All code for the project lives in this folder. Summary of where everything is:

## Source code (`src/opticode_agent/`)

| Folder / file | Label | Purpose |
|---------------|--------|---------|
| `__init__.py` | Package root | Version, exports |
| `agent.py` | Orchestration | Full pipeline: parse → generate → verify → predict → decide → execute |
| `cli.py` | CLI | Entry point: `opticode-agent --task "..."` |
| **parser/** | Module A: Task Parser | NL + starter/tests/budgets → `TaskSpec` |
| **generator/** | Module B: Candidate Generator | Multi-LLM, multi-prompt candidates |
| **verifier/** | Module C: Verifier Stack | Syntax → compile → lint → unit tests |
| **predictor/** | Module D: Meta-Predictor | A, L, C, Q, U, H, X, G, V_syn per candidate |
| **controller/** | Module E: MILP Controller | Normalize, filter feasible, argmax Φ |
| **executor/** | Module F: Executor | Sandbox run, repair loop, escalation |

## Tests (`tests/`)

- `test_parser_and_controller.py` — parser and controller
- `test_verifier.py` — verifier stack

## Docs (`docs/`)

- `paper/build_pdf.py` — build IEEE-style paper PDF
- `FORMULATION_GAP_ANALYSIS.md` — full spec vs. project gap analysis
- `CODE_STRUCTURE.md` — this file

## Config and project root

- `pyproject.toml` — package config, deps, script entry point
- `README.md` — install and run
- `config/` — optional env (e.g. API keys)

## Other locations checked

- **`/Users/aj/opticode-agent`** — duplicate project copy; code was synced from here into this folder (Downloads).
- **`site-packages/opticode_agent-0.1.0.dist-info`** — editable install points at one of the project copies.

Use this folder as the single project directory so all code and docs stay in one place.
