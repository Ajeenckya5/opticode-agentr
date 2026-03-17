# OptiCode-Agent

**A Hierarchical Mixed-Integer Nonlinear Optimization Framework for Resource-Constrained LLM Code Generation**

## Code layout (neat labels)

```
src/
└── opticode_agent/
    ├── __init__.py
    ├── agent.py              # Orchestration: full pipeline
    ├── cli.py                # Command-line entry point
    ├── parser/               # Module A: Task Parser
    │   ├── __init__.py
    │   └── task_parser.py
    ├── generator/            # Module B: Candidate Generator
    │   ├── __init__.py
    │   └── candidate_generator.py
    ├── verifier/             # Module C: Verifier Stack
    │   ├── __init__.py
    │   └── verifier_stack.py
    ├── predictor/            # Module D: Meta-Predictor
    │   ├── __init__.py
    │   └── meta_predictor.py
    ├── controller/          # Module E: MILP Controller
    │   ├── __init__.py
    │   └── milp_controller.py
    └── executor/             # Module F: Executor / Sandbox
        ├── __init__.py
        └── sandbox.py
docs/
├── paper/                    # IEEE-style paper builder
│   └── build_pdf.py
└── FORMULATION_GAP_ANALYSIS.md
```

## Install

```bash
pip install -e ".[opt]"
```

## Run

**CLI (Grok API):** set `XAI_API_KEY` or pass `--api-key`:

```bash
PYTHONPATH=src python -m opticode_agent.cli --task "Implement binary search in Python"
# or
opticode-agent --task "Implement binary search in Python"
```

**Visualization dashboard:** see how the agent chooses candidates, utility scores, and initial vs optimized comparison:

```bash
pip install -e ".[viz]"   # streamlit, pandas
PYTHONPATH=src streamlit run app_viz.py
```

Then open the URL (e.g. http://localhost:8501), optionally set the Grok API key in the sidebar (or use `.env` / `XAI_API_KEY`), and click **Run pipeline**.

## License

MIT.
