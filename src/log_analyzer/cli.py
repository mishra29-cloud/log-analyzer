"""
Command-line interface for the log analyzer.

Usage:
    python -m src.log_analyzer.cli tests/fixtures/db_timeout.log
    python -m src.log_analyzer.cli tests/fixtures/db_timeout.log --provider openai
    python -m src.log_analyzer.cli tests/fixtures/db_timeout.log --provider anthropic
"""

import argparse
import os
import sys

from .extractors.log_parser import parse_log_file
from .llm.base import AnalysisResult


def get_client(provider: str):
    """
    Create the right LLM client based on provider name.

    This is the Factory Pattern — one function that creates
    the correct object based on a string parameter.
    Swap providers without changing any other code.
    """

    if provider == "ollama":
        from .llm.ollama_client import OllamaClient
        client = OllamaClient()
        if not client.is_available():
            print("Error: Ollama is not running or model not found.")
            print("  1. Install Ollama: https://ollama.ai")
            print("  2. Pull a model:   ollama pull llama3.2")
            print("  3. Verify:         curl http://localhost:11434/api/tags")
            sys.exit(1)
        return client

    elif provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            print("Error: Set ANTHROPIC_API_KEY environment variable")
            print("  export ANTHROPIC_API_KEY='your-key-here'")
            sys.exit(1)
        from .llm.anthropic_client import AnthropicClient
        return AnthropicClient(api_key=api_key)

    elif provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("Error: Set OPENAI_API_KEY environment variable")
            print("  export OPENAI_API_KEY='your-key-here'")
            sys.exit(1)
        from .llm.openai_client import OpenAIClient
        return OpenAIClient(api_key=api_key)

    else:
        print(f"Error: Unknown provider '{provider}'")
        print("Available: ollama (free, local), anthropic, openai")
        sys.exit(1)


def print_result(result: AnalysisResult, filepath: str, extraction_stats: dict):
    """Pretty-print the analysis result."""
    print(f"\n{'='*60}")
    print(f"  LOG ANALYSIS REPORT")
    print(f"{'='*60}")
    print(f"  File:           {filepath}")
    print(f"  Total lines:    {extraction_stats['total_lines']}")
    print(f"  Errors found:   {extraction_stats['errors']}")
    print(f"  Warnings:       {extraction_stats['warnings']}")
    print(f"  Stack traces:   {extraction_stats['stack_traces']}")
    print(f"{'='*60}")
    print(f"  Category:       {result.category}")
    print(f"  Confidence:     {result.confidence}")
    print(f"  Model:          {result.model_used}")
    print(f"  Tokens used:    {result.tokens_used}")
    print(f"\n  ROOT CAUSE:")
    print(f"  {result.root_cause}")
    print(f"\n  DETAILS:")
    print(f"  {result.details}")
    print(f"\n  SUGGESTED FIX:")
    print(f"  {result.suggested_fix}")
    print(f"\n{'='*60}")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze log files using LLM-powered summarization"
    )
    parser.add_argument("logfile", help="Path to the log file to analyze")
    parser.add_argument(
        "--provider", "-p",
        choices=["ollama", "anthropic", "openai"],
        default="ollama",
        help="LLM provider (default: ollama — free, runs locally)"
    )

    args = parser.parse_args()

    # Step 1: Parse the log file (no LLM needed yet)
    print(f"\n[1/3] Parsing {args.logfile}...")
    extraction = parse_log_file(args.logfile)
    print(f"      Found {extraction.error_count} errors, "
          f"{extraction.warn_count} warnings, "
          f"{len(extraction.stack_traces)} stack traces")

    if extraction.error_count == 0:
        print("\nNo errors found in log file. Nothing to analyze.")
        return

    # Step 2: Send to LLM
    print(f"\n[2/3] Sending error region to {args.provider}...")
    print(f"      ({len(extraction.error_region)} chars — "
          f"not the full {extraction.total_lines}-line log)")
    client = get_client(args.provider)
    result = client.summarize_log(extraction.error_region)

    # Step 3: Display result
    print(f"\n[3/3] Analysis complete.")
    print_result(result, args.logfile, extraction.summary_stats)


if __name__ == "__main__":
    main()
