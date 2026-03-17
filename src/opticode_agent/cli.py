"""
CLI entry point: run the agent from the command line.
"""
import argparse
import sys

from .agent import OptiCodeAgent


def main() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    import os

    parser = argparse.ArgumentParser(description="OptiCode-Agent: MINLP-controlled LLM code generation (Grok)")
    parser.add_argument("--task", "-t", required=True, help="Natural language coding task")
    parser.add_argument("--max-candidates", type=int, default=5, help="Max candidates to generate")
    parser.add_argument("--max-repair", type=int, default=3, help="Max repair rounds")
    parser.add_argument("--latency-budget", type=float, default=None, help="Max latency (seconds)")
    parser.add_argument("--cost-budget", type=float, default=None, help="Max cost (USD)")
    parser.add_argument("--api-key", default=os.environ.get("XAI_API_KEY"), help="xAI Grok API key (or set XAI_API_KEY)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Print solver-style output (bounds, variables, solution)")
    args = parser.parse_args()

    agent = OptiCodeAgent(
        max_candidates=args.max_candidates,
        max_repair_rounds=args.max_repair,
        latency_budget_sec=args.latency_budget,
        cost_budget_usd=args.cost_budget,
        grok_api_key=args.api_key,
    )
    code, result, state = agent.run_with_state(args.task)
    if args.verbose and getattr(state, "solver_output", None):
        print(state.solver_output, file=sys.stderr)
    if code is not None:
        print(code)
    if not result.success:
        print(result.stderr, file=sys.stderr)
        sys.exit(result.exit_code)


if __name__ == "__main__":
    main()
