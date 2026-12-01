"""Command line interface for Regresscope.

Exit codes for ``regresscope compare``:
    0  analysis completed and no regressions were found
    1  analysis completed and regressions were found
    2  analysis could not be completed
"""

import argparse
import json
import sys
from pathlib import Path

from regresscope.graph import DependencyGraph
from regresscope.pipeline import AnalysisPipeline
from regresscope.scanner import ProjectScanner

EXIT_OK = 0
EXIT_REGRESSIONS = 1
EXIT_FAILURE = 2


def build_parser():
    parser = argparse.ArgumentParser(
        prog="regresscope", description="Dependency Upgrade Impact Analysis"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="Create the .regresscope workspace directory")

    subparsers.add_parser("analyze", help="Scan project dependencies")

    subparsers.add_parser(
        "graph",
        help=(
            "Show the dependency graph of the Python environment "
            "Regresscope is running in (not the project's own environment)"
        ),
    )

    compare_parser = subparsers.add_parser(
        "compare", help="Compare dependency upgrade impact"
    )
    compare_parser.add_argument("--package", required=True)
    compare_parser.add_argument("--version", required=True)

    return parser


def _print_list(label, symbol, items):
    print(f"\n{label}: {len(items)}")

    for item in items:
        print(f"  {symbol} {item}")


def _run_compare(args):
    try:
        report = AnalysisPipeline(".").analyze(args.package, args.version)
    except Exception as exc:
        print(f"\nAnalysis failed: {exc}", file=sys.stderr)
        return EXIT_FAILURE

    comparison = report["comparison"]

    print("\nRegresscope Comparison Report")
    print("--------------------------")
    print(f"Package: {report['package']}")
    print(f"Candidate version: {report['candidate_version']}")

    _print_list("Regressions", "-", comparison["regressions"])
    _print_list(
        "Test modules that fail to import",
        "!",
        comparison.get("collection_errors", []),
    )
    _print_list(
        "Newly skipped (passed before)",
        "~",
        comparison.get("newly_skipped", []),
    )
    _print_list("Recovered", "+", comparison["recovered"])

    print("\nFull report: .regresscope/dependency-analysis/comparison.json")

    has_problems = comparison["regressions"] or comparison.get("collection_errors")

    return EXIT_REGRESSIONS if has_problems else EXIT_OK


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.command == "init":
        Path(".regresscope").mkdir(exist_ok=True)
        print("Regresscope initialized successfully.")

    elif args.command == "analyze":
        result = ProjectScanner(".").scan()

        print(f"\nProject: {result['project_name']}")
        print(f"Path: {result['project_path']}")
        print(f"Python: {result['python_requirement']}")

        print("\nDependencies:")
        for dependency in result["dependencies"]:
            print(dependency)

    elif args.command == "graph":
        graph = DependencyGraph.from_environment().build()
        print(json.dumps(graph.to_dict(), indent=4))

    elif args.command == "compare":
        return _run_compare(args)

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
