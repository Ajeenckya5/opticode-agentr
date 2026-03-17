# Gap Analysis: Full MINLP Formulation vs. OptiCode-Agent Project

This document compares the **full end-to-end formulation** (spec) to what is **documented** in the paper and **implemented** in the repo. The repo currently contains the paper builder and package metadata; **source code** (controller, parser, generator, verifier, predictor, executor) is **not present** in the workspace (only `egg-info` and `__pycache__` references exist).

---

## 1. Project title and naming

| Spec | In paper / PKG-INFO |
|------|---------------------|
| Hierarchical MINLP-Controlled LAGENT for Budget-Constrained Code Generation and Repair | ✓ Same idea |
| A Hierarchical Mixed-Integer Nonlinear Optimization Framework for Resource-Constrained LLM Code Generation | ✓ **Exact** (paper title) |
| OptiCode-Agent / MINLP-CodeAgent / Budgeted Software Synthesis Agent | ✓ All three mentioned in paper |

**Verdict:** Fully aligned.

---

## 2. Problem statement (6 decisions + balancing)

| Spec | In paper |
|------|----------|
| Which model, how many candidates, which to verify, which to refine, escalate?, which to output | ✓ All in abstract/intro |
| Balance accuracy, latency, cost, compute under hard constraints | ✓ Yes |
| Control policy = hierarchical MINLP, not heuristic retry | ✓ Yes |

**Verdict:** Fully aligned.

---

## 3. High-level architecture (6 modules)

| Module | Spec | Paper / PKG-INFO |
|--------|------|------------------|
| **A. Task parser** | NL + starter code + tests + budgets → structured task | ✓ TaskSpec; budgets only implicit |
| **B. Candidate generator** | Multi-LLM, multi-prompt | ✓ Grok, ChatGPT, Claude × prompt strategies |
| **C. Verifier stack** | Syntax, compile, lint, unit, mutation, coverage, hidden-test proxy, profiling, safety | ⚠ Paper: syntax, compile, lint, unit tests only. **Missing:** mutation, coverage, hidden-test proxy, profiling, safety as first-class |
| **D. Meta-predictor** | Pass prob, latency, cost, compute, repair gain, uncertainty, robustness | ✓ A, L, C, Q, U, H, X, G, V_syn (G = repair gain) |
| **E. Controller** | MINLP: routing, selection, verification, repair, escalation, output | ✓ Described as MILP in practice; MINLP as formulation |
| **F. Executor** | Sandbox, final result | ✓ Sandbox, repair loop, escalation up to R_max |

**Verdict:** Mostly aligned; verifier stack in paper is a subset (no mutation, coverage, profiling, safety called out).

---

## 4. Sets and indices

| Spec | Paper |
|------|--------|
| T, C_t, M, P, V, R | ✓ T (tasks), C_t (candidates), M (models), P (prompts), V (verifiers), R (repair rounds) |

**Verdict:** Aligned.

---

## 5. Decision variables

| Variable | Spec | Paper |
|----------|------|--------|
| z_ti (candidate active) | ✓ | ✓ |
| o_ti (final output) | ✓ | ✓ |
| u_tim (model); u^gen, u^rep split | ✓ | ✓ u_tim only (no gen/rep split) |
| w_tip (prompt) | ✓ | ✓ |
| v_tik (verification) | ✓ | ✓ |
| y_tir (repair) | ✓ | ✓ |
| e_ti (escalation) | ✓ | ✓ |
| a_tiq (action-path) | ✓ Optional | ✗ Not in paper (listed as **extension**) |

**Verdict:** Core variables all present; action-path is future work in paper.

---

## 6. Continuous variables / attributes

| Spec | Paper |
|------|--------|
| A_ti, L_ti, C_ti, Q_ti, U_ti, H_ti, X_ti | ✓ |
| M_ti (memory), D_ti (patch distance), G_ti (repair gain), S_ti (safety), I_ti (interface), R_ti (regression) | ⚠ Paper: A, L, C, Q, U, H, X, G, V_syn. **Not explicit:** M, D, S, I, R as continuous/indicators |

**Verdict:** Core set in paper; memory, patch size, safety/interface/regression as first-class variables not fully spelled out.

---

## 7. Parameters (budgets, thresholds, limits, primitives)

| Spec | Paper |
|------|--------|
| L^max, C^max, Q^max, M^max, B^max_test | ✓ L, C, Q budgets mentioned; M^max, B^max_test not explicit |
| A^min, H^min, U^max, X^max, D^max | ✓ Quality floors (A, H, U) mentioned; X^max, D^max not explicit |
| R^max, N^max_model, N^max_cand | ✓ R_max, N_max_cand; N^max_model implicit |
| Primitive costs (l^gen, l^ver, l^rep, c^gen, c^ver, c^rep, q^gen, q^ver, q^rep) | ⚠ High-level “state equations” only; no explicit parameter list |
| Accuracy primitives (a^0, θ, ρ, ψ) | ✓ “base + model + verifiers + repair” |

**Verdict:** Paper has the main limits and idea of primitives; full parameter list is in the spec only.

---

## 8. Nonlinear state equations (MINLP)

| Equation | Spec | Paper |
|----------|------|--------|
| **Accuracy** A_ti: base + ψ·u + θ·v + ρ·y − λ1(Σy)^2 + λ2(verifier synergy) | ✓ Full form | ✓ Described in words (repair^2, verifier synergy) |
| **Latency** L_ti: gen + ver + rep + λ3·log(1+Σy) | ✓ | ✓ |
| **Cost** C_ti: linear + λ4·e (escalation) | ✓ | ✓ “linear and quadratic repair terms” |
| **Compute** Q_ti: linear + λ5(Σy)^2 | ✓ | ✓ |
| **Uncertainty** U_ti: u^0 − λ6·v + λ7·y | ✓ | ✓ “decreases with verification, may increase with repair” |

**Verdict:** Paper describes the same nonlinear structure; **implementation is MILP only** (no nonlinear terms in solver—stated in Limitations).

---

## 9. Objective

| Spec | Paper |
|------|--------|
| Φ_ti = αÃ − βL̃ − γC̃ − δQ̃ − ηŨ − μX̃ | ✓ Same |
| max Σ_i o_ti·Φ_ti | ✓ |
| Default α=0.45, β=0.20, γ=0.15, δ=0.10, η=0.05, μ=0.05 | ✓ **Exact** in paper |

**Verdict:** Fully aligned.

---

## 10. Core constraints (Section 9)

| Constraint | Spec | Paper |
|------------|------|--------|
| Σ_i o_ti = 1 | ✓ | ✓ |
| o_ti ≤ z_ti | ✓ | ✓ |
| Σ_i z_ti ≤ N^max_cand | ✓ | ✓ |
| Σ_m u_tim = z_ti | ✓ | ✗ Not explicit |
| Σ_p w_tip = z_ti | ✓ | ✗ Not explicit |
| y_tir ≤ z_ti, v_tik ≤ z_ti, e_ti ≤ z_ti | ✓ | ✓ “verification and repair limits” (implicit) |

**Verdict:** Selection and candidate budget explicit; one-model-per-candidate and one-prompt-per-candidate not written in paper.

---

## 11. Accuracy and quality constraints (Section 10)

| Constraint | Spec | Paper |
|------------|------|--------|
| A_ti ≥ A^min for selected | ✓ | ✓ “quality floors (A, H, U)” |
| H_ti ≥ H^min | ✓ | ✓ |
| U_ti ≤ U^max | ✓ | ✓ |
| o_ti ≤ V^syn_ti (syntax) | ✓ | ✓ “syntax/regression/interface” |
| o_ti ≤ R_ti (regression-free) | ✓ | ✓ |
| o_ti ≤ I_ti (interface) | ✓ | ✓ |

**Verdict:** All mentioned in paper (some in one phrase).

---

## 12. Resource and budget constraints (Section 11)

| Constraint | Spec | Paper |
|------------|------|--------|
| Σ o_ti·L_ti ≤ L^max | ✓ | ✓ |
| Σ o_ti·C_ti ≤ C^max | ✓ | ✓ |
| Σ o_ti·Q_ti ≤ Q^max | ✓ | ✓ |
| Σ o_ti·M_ti ≤ M^max | ✓ | ✗ Not explicit |
| Verification budget Σ c^ver·v ≤ B^max_test | ✓ | ✗ Not explicit |

**Verdict:** Latency, cost, compute budgets in paper; memory and verification budgets are spec-only.

---

## 13. Agent-control constraints (Section 12)

| Constraint | Spec | Paper |
|------------|------|--------|
| Σ_r y_tir ≤ R^max·z_ti | ✓ | ✓ “repair limits”, R_max |
| Σ u_tim ≤ N^max_model | ✓ | Implicit |
| v_ti,d ≤ v_ti,s (static before dynamic) | ✓ | ✓ “static-before-dynamic verification” |
| Escalation gating (e_ti ≤ 𝟙(a^cheap < τ^esc)) | ✓ | ✗ Not in paper |
| Repair-worthiness G_ti·y_tir ≥ g^min·y_tir | ✓ | ✗ Not in paper |

**Verdict:** Main repair and verification order in paper; escalation gating and repair-worthiness are spec-only.

---

## 14. Code-structure constraints (Section 13)

| Constraint | Spec | Paper |
|------------|------|--------|
| X_ti ≤ X^max, D_ti ≤ D^max | ✓ | ✗ Not explicit |
| o_ti ≤ 1 − F_ti (forbidden import) | ✓ | ✗ “safety constraints not fully enforced” |
| Dep_ti ≤ Dep^max | ✓ | ✗ Not in paper |

**Verdict:** Not in paper; spec is richer.

---

## 15. Diversity constraints (Section 14)

| Constraint | Spec | Paper |
|------------|------|--------|
| Σ_i w_tip ≥ 1 for p ∈ P^req (strategy diversity) | ✓ | ✗ |
| Σ_{i<j} d_ij·z_ti·z_tj ≥ D^min (pairwise) | ✓ | ✗ |

**Verdict:** Not in paper; listed as possible extension in spec.

---

## 16. Hierarchical decomposition (Section 16)

| Stage | Spec | Paper |
|-------|------|--------|
| Stage 1: Generation planning | ✓ | ✓ Mentioned as **extension** (“hierarchical decomposition”) |
| Stage 2: Verification planning | ✓ | ✓ |
| Stage 3: Repair planning | ✓ | ✓ |
| Stage 4: Final selection | ✓ | ✓ |

**Verdict:** Paper says current system is single-stage; hierarchical is future work.

---

## 17. Action-path formulation (Section 17)

| Spec | Paper |
|------|--------|
| a_tq ∈ {0,1}, Σ_q a_tq = 1, max Σ_q a_tq·Φ_tq | ✓ | ✗ Listed as **extension** (“action-path formulation”) |

**Verdict:** Not in paper; spec-only / future.

---

## 18. Learning components (Section 18)

| Predictor | Spec | Paper |
|------------|------|--------|
| Correctness, latency, cost, compute, repair gain, uncertainty | ✓ | ✓ Meta-predictor outputs A, L, C, Q, U, H, X, G, V_syn |
| Learned models (LR, XGBoost, LightGBM, Bayesian) | ✓ | ✗ Paper: “heuristic predictors” |

**Verdict:** Outputs aligned; paper does not commit to learned models.

---

## 19. Default weights (Section 19)

| Spec | Paper |
|------|--------|
| α=0.45, β=0.20, γ=0.15, δ=0.10, η=0.05, μ=0.05 | ✓ **Exact** |

**Verdict:** Aligned.

---

## 20. Baselines (Section 20)

| Spec | Paper |
|------|--------|
| 1. Single-shot LLM | ✓ |
| 2. Best-of-n | ✓ Best-of-5 |
| 3. Heuristic retry/repair | ✓ |
| 4. Critic-guided repair (no opt) | ✓ Not in experiments |
| 5. MILP approximation | ✓ OptiCode-Agent (MILP) |
| 6. Full hierarchical MINLP | ✓ Future work |

**Verdict:** 1, 2, 3, 5 in paper; 4 and 6 not implemented.

---

## 21. Evaluation metrics (Section 21)

| Spec | Paper |
|------|--------|
| pass@1, full test success, regression-free, hidden-test proxy | ✓ pass@1, full-test success; regression/hidden not explicit |
| Latency, cost, compute, repair rounds, model calls | ✓ Latency, cost, model calls |
| Success under budget, success/$, success/s, Pareto | ✓ success/$, success/s, Pareto accuracy–cost |

**Verdict:** Largely aligned; some metrics not broken out.

---

## 22. Solver strategy (Section 22)

| Spec | Paper |
|------|--------|
| Version 1: MILP/MIQCP approximation | ✓ “MILP approximation”, “optional Pyomo/GLPK” |
| Version 2: Full MINLP | ✓ “Future work: full MINLP” |
| Pyomo, MindtPy, Gurobi/SCIP/Ipopt | ✓ Pyomo only in paper |

**Verdict:** Aligned; only MILP/Pyomo in current scope.

---

## 23. Implementation status (code in repo)

| Component | In repo (workspace) |
|-----------|----------------------|
| Task parser (A) | ❌ No source .py (only egg-info references) |
| Candidate generator (B) | ❌ No source .py |
| Verifier stack (C) | ❌ No source .py |
| Meta-predictor (D) | ❌ No source .py |
| MILP/MINLP controller (E) | ❌ No source .py |
| Executor (F) | ❌ No source .py |
| CLI, agent orchestration | ❌ No source .py |
| Paper builder | ✓ docs/paper/build_pdf.py |
| Package metadata | ✓ src/opticode_agent.egg-info/* |

**Verdict:** No implementation files present in this workspace; only paper and metadata.

---

## Summary: Is “all of it” there?

| Dimension | In spec | In paper | In code (this repo) |
|-----------|---------|----------|----------------------|
| **Formulation (conceptual)** | Full | Subset (core + some constraints; no diversity, no action-path, no escalation/repair gating, no M^max/B^max_test, no code-structure/diversity) | N/A |
| **Nonlinear state equations** | Full MINLP | Described; implemented as **MILP only** | Not visible (no controller source) |
| **All constraints (9–14)** | Yes | 9.1–9.3, 10, 11.1–11.3, 12.1, 12.3; others missing | Not visible |
| **Hierarchical / action-path** | Yes | As extensions | No |
| **6 modules** | Yes | Yes | Not present (no .py) |
| **Baselines 1–6** | Yes | 1, 2, 3, 5; 4 and 6 not | No code to run |
| **Learned predictors** | Yes | Heuristic only | No code |

**Bottom line:**  
- **No.** The project does **not** contain “all” of the full formulation.  
- The **paper** contains a **subset**: core variables, objective, main constraints, and state equations in narrative form, but omits or leaves as “extensions”: action-path, full hierarchical decomposition, diversity, escalation/repair gating, memory/verification budgets, code-structure constraints, and learned predictors.  
- The **implementation** is described as **MILP only** (no nonlinear terms) and **safety not fully enforced**.  
- The **source code** for the six modules and controller is **not in this workspace**, so implementation cannot be checked constraint-by-constraint.

To make the project match the full spec you would need to:
1. Add the missing constraints and parameters to the written formulation (and optionally to the paper).
2. Restore or add the controller (and related) source and implement the full constraint set and, if desired, full MINLP (e.g. with Pyomo + MindtPy).
3. Add hierarchical decomposition and/or action-path formulation if desired.
4. Add learned predictors and the missing baselines (4 and 6) and metrics.
