#!/usr/bin/env python3
"""
OptiCode-Agent visualization dashboard.
Run from project root: streamlit run app_viz.py
Uses Grok API (set XAI_API_KEY or enter in UI).
"""
import os
import sys

# Ensure project root and src are on path when run as streamlit run app_viz.py
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)
_src = os.path.join(_here, "src")
if _src not in sys.path:
    sys.path.insert(0, _src)

import streamlit as st
import pandas as pd

# Load .env from project root (where app_viz.py lives)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_here, ".env"))
except ImportError:
    pass

from opticode_agent.agent import OptiCodeAgent, PipelineState


st.set_page_config(page_title="OptiCode-Agent", layout="wide")
st.title("OptiCode-Agent — Grok pipeline visualization")
st.caption("Parse → Generate (Grok) → Verify → Predict → MILP Controller → Execute")

# API key: sidebar or env
api_key = os.environ.get("XAI_API_KEY", "")
with st.sidebar:
    st.subheader("Grok API")
    api_key_input = st.text_input("XAI API Key", value=api_key, type="password", help="Or set XAI_API_KEY env")
    key_to_use = api_key_input.strip() or api_key
    if not key_to_use:
        st.warning("Set XAI_API_KEY or enter above to run the pipeline.")
    max_candidates = st.slider("Max candidates", 2, 8, 5)
    st.divider()
    st.markdown("**Objective** Φ = α·A − β·L − γ·C − δ·Q − η·U − μ·X")
    st.markdown("A=accuracy, L=latency, C=cost, Q=compute, U=uncertainty, X=complexity")

task = st.text_area(
    "Coding task",
    value="Write a Python function that returns the nth Fibonacci number.",
    height=80,
)
run = st.button("Run pipeline")

if run and not key_to_use:
    st.error("Please set the Grok API key (sidebar or XAI_API_KEY).")
    st.stop()

if run and key_to_use:
    with st.spinner("Running pipeline (Grok generation + verify + MILP)…"):
        agent = OptiCodeAgent(max_candidates=max_candidates, grok_api_key=key_to_use)
        code, result, state = agent.run_with_state(task)

    st.session_state["state"] = state
    st.session_state["code"] = code
    st.session_state["result"] = result

state = st.session_state.get("state")
code = st.session_state.get("code")
result = st.session_state.get("result")
if state is None:
    st.info("Enter a task and click **Run pipeline** to see how the agent chooses and optimizes.")
    st.stop()

state: PipelineState = state

# ---- 1. Pipeline overview ----
st.header("1. Pipeline overview")
cols = st.columns(5)
with cols[0]:
    st.metric("Candidates", len(state.candidates))
with cols[1]:
    feasible = sum(state.decision_details.feasible) if state.decision_details else 0
    st.metric("Feasible", feasible)
with cols[2]:
    st.metric("Chosen index", state.chosen_index if state.chosen_index is not None else "—")
with cols[3]:
    st.metric("Initial (naive) index", state.initial_index if state.initial_index is not None else "—")
with cols[4]:
    st.metric("Execution", "OK" if result and result.success else "Fail")

# ---- 2. How the controller chooses (utilities) ----
st.header("2. How the controller chooses")
if state.decision_details:
    details = state.decision_details
    df_choice = pd.DataFrame({
        "Candidate": [f"C{i}" for i in range(len(details.utilities))],
        "Utility Φ": [round(u, 4) for u in details.utilities],
        "Feasible": details.feasible,
        "Chosen": [i == state.chosen_index for i in range(len(details.utilities))],
    })
    st.dataframe(df_choice, use_container_width=True, hide_index=True)

    # Bar chart: utility per candidate
    st.subheader("Utility per candidate")
    chart_df = pd.DataFrame({
        "Candidate": [f"C{i}" for i in range(len(details.utilities))],
        "Utility": details.utilities,
    })
    st.bar_chart(chart_df.set_index("Candidate"), color="#1f77b4")
    st.caption("Higher Φ = better. Controller picks the feasible candidate with max Φ.")

# ---- 2a. Julia / solver output (all bounds & full solution) ----
if getattr(state, "solver_output", None) and state.solver_output:
    with st.expander("Julia / solver output (all bounds, variables, feasibility, solution)"):
        st.text(state.solver_output)
else:
    with st.expander("Julia / solver output (all bounds, variables, feasibility, solution)"):
        st.caption("No solver output (run the pipeline to generate).")

# ---- 2b. Hidden tests (used for accuracy) ----
if getattr(state, "hidden_tests", None) and state.hidden_tests:
    with st.expander("Generated hidden tests (used to decide accuracy per candidate)"):
        st.caption("These assert-based tests were generated from the task and run against each candidate. Pass/fail sets tests_ok and affects accuracy.")
        st.code(state.hidden_tests, language="python")
else:
    with st.expander("Generated hidden tests (used to decide accuracy per candidate)"):
        st.caption("No hidden tests were generated or provided (accuracy is from syntax/compile/lint only).")

# ---- 3. Attributes table (A, L, C, Q, U, X) ----
st.header("3. Candidate attributes (raw)")
if state.attributes:
    rows = []
    for i, a in enumerate(state.attributes):
        rows.append({
            "Candidate": f"C{i}",
            "Accuracy (A)": round(a.accuracy, 3),
            "Latency (L)": round(a.latency, 4),
            "Cost (C)": round(a.cost, 6),
            "Compute (Q)": round(a.compute, 4),
            "Uncertainty (U)": round(a.uncertainty, 3),
            "Complexity (X)": round(a.complexity, 3),
            "Syntax OK": a.syntax_valid,
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ---- 4. Initial vs optimized comparison ----
st.header("4. Initial vs optimized comparison")
init_attr = state.initial_attributes
chosen_attr = state.chosen_attributes
if init_attr is not None and chosen_attr is not None:
    compare = pd.DataFrame({
        "Metric": ["Accuracy (A)", "Latency (L)", "Cost (C)", "Compute (Q)", "Uncertainty (U)", "Complexity (X)", "Syntax OK"],
        "Initial (first feasible)": [
            round(init_attr.accuracy, 3), round(init_attr.latency, 4), round(init_attr.cost, 6),
            round(init_attr.compute, 4), round(init_attr.uncertainty, 3), round(init_attr.complexity, 3), init_attr.syntax_valid,
        ],
        "Optimized (MILP chosen)": [
            round(chosen_attr.accuracy, 3), round(chosen_attr.latency, 4), round(chosen_attr.cost, 6),
            round(chosen_attr.compute, 4), round(chosen_attr.uncertainty, 3), round(chosen_attr.complexity, 3), chosen_attr.syntax_valid,
        ],
    })
    st.dataframe(compare, use_container_width=True, hide_index=True)
    if state.decision_details:
        u_init = state.decision_details.utilities[state.initial_index] if state.initial_index < len(state.decision_details.utilities) else None
        u_chosen = state.decision_details.utilities[state.chosen_index] if state.chosen_index < len(state.decision_details.utilities) else None
        if u_init is not None and u_chosen is not None:
            st.metric("Utility: Initial vs Optimized", f"{u_init:.4f} → {u_chosen:.4f}", f"Δ = {u_chosen - u_init:+.4f}")
else:
    st.write("No initial/chosen comparison (single candidate or no feasible).")

# ---- 5. Generation details (how each candidate was produced) ----
st.header("5. How each candidate was produced")
for i, c in enumerate(state.candidates):
    with st.expander(f"Candidate {i}: {c.prompt_strategy} · {c.model_id}"):
        st.metric("Latency (s)", round(c.latency_sec, 3))
        st.metric("Cost (USD)", f"{c.cost_usd:.6f}")
        ver = state.verification_results[i] if i < len(state.verification_results) else None
        if ver:
            st.write("Verification:", "Syntax ✓" if ver.syntax_ok else "Syntax ✗", "| Compile ✓" if ver.compile_ok else "Compile ✗", "| Lint ✓" if ver.lint_ok else "Lint ✗", "| Tests ✓" if ver.tests_ok else "Tests ✗")
        st.code(c.code[:2000] + ("..." if len(c.code) > 2000 else ""), language="python")

# ---- 6. Both codes (initial vs optimized) ----
st.header("6. Both codes: Initial vs Optimized")
initial_code = None
optimized_code = state.chosen_code  # same as code
if state.initial_index is not None and state.initial_index < len(state.candidates):
    initial_code = state.candidates[state.initial_index].code
if initial_code is not None or optimized_code is not None:
    col_init, col_opt = st.columns(2)
    with col_init:
        st.subheader("Initial (first feasible)")
        if initial_code:
            st.caption(f"Candidate {state.initial_index}")
            st.code(initial_code, language="python")
        else:
            st.write("—")
    with col_opt:
        st.subheader("Optimized (MILP chosen)")
        if optimized_code:
            st.caption(f"Candidate {state.chosen_index}")
            st.code(optimized_code, language="python")
        else:
            st.write("—")
else:
    st.write("No initial or chosen code to show.")

# ---- 7. Execution result ----
st.header("7. Execution result")
if result:
    st.write("**Status:**", "Success" if result.success else "Failed")
    if result.stdout:
        st.text(result.stdout)
    if result.stderr:
        st.text(result.stderr)
else:
    st.write("No execution result.")
