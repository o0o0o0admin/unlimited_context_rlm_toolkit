"""RLM Toolkit CLI

Command-line interface for RLM Toolkit.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from rlm_toolkit import (
    analyze,
    chunk,
    get_version,
    info,
)
from rlm_toolkit.core import RLMCore, DEFAULT_STATE_PATH


def cmd_init(args: argparse.Namespace) -> int:
    """Initialize RLM context."""
    core = RLMCore()
    result = core.init(args.path, args.state_path)
    print(result)
    return 0


def cmd_exec(args: argparse.Namespace) -> int:
    """Execute Python code with RLM context."""
    core = RLMCore()

    code = args.code
    if args.file:
        code = Path(args.file).read_text(encoding="utf-8")

    result = core.exec(code, max_output_chars=args.max_output)
    print(result)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Show RLM status."""
    core = RLMCore()
    try:
        core.state.load()
        print(f"Context path: {core.state.context.get('path', 'None')}")
        print(f"Content size: {len(core.state.get_content()):,} characters")
        print(f"Buffers: {len(core.state.buffers)}")
    except Exception as e:
        print(f"Status: {e}")
        return 1
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """Analyze a file with RLM."""
    try:
        result = analyze(args.file, args.query, verbose=args.verbose)

        print(f"\nAnalysis complete:")
        print(f"  Content type: {result.content_type}")
        print(f"  Chunks analyzed: {result.chunks_analyzed}")
        print(f"  Confidence: {result.confidence:.1%}")
        print(f"  Time: {result.time_seconds:.2f}s")
        print(f"  Used RLM: {result.used_rlm}")

        if args.verbose and result.findings:
            print(f"\nFindings ({len(result.findings)}):")
            for i, finding in enumerate(result.findings[:10]):
                print(f"  {i + 1}. {finding}")

            if len(result.findings) > 10:
                print(f"  ... and {len(result.findings) - 10} more")

        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_chunk(args: argparse.Namespace) -> int:
    """Chunk a file."""
    try:
        path = Path(args.file)
        content = path.read_text(encoding="utf-8")

        chunks = chunk(
            content,
            size=args.size,
            overlap=args.overlap,
            semantic=args.semantic,
        )

        print(f"Created {len(chunks)} chunks:")
        for i, c in enumerate(chunks):
            boundary = c.metadata.get("boundary", "none")
            print(f"  Chunk {i}: {c.size:,} chars [{boundary}]")

        # Save chunks if requested
        if args.output:
            output_dir = Path(args.output)
            output_dir.mkdir(parents=True, exist_ok=True)

            for c in chunks:
                chunk_path = output_dir / f"chunk_{c.index:04d}.txt"
                chunk_path.write_text(c.content, encoding="utf-8")

            print(f"\nSaved to: {output_dir}")

        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_version(args: argparse.Namespace) -> int:
    """Show version information."""
    print(f"RLM Toolkit v{get_version()}")
    print("Recursive Language Model for Unlimited Context")
    print()
    print("Features:")
    for feature in info()["features"]:
        print(f"  - {feature}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        prog="rlm",
        description="RLM Toolkit - Recursive Language Model for Unlimited Context",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Init command
    init_parser = subparsers.add_parser("init", help="Initialize RLM context")
    init_parser.add_argument("path", type=str, help="Path to context file")
    init_parser.add_argument(
        "--state-path",
        type=str,
        default=None,
        help="Custom state file path",
    )
    init_parser.set_defaults(func=cmd_init)

    # Exec command
    exec_parser = subparsers.add_parser("exec", help="Execute Python code")
    exec_group = exec_parser.add_mutually_exclusive_group(required=True)
    exec_group.add_argument("-c", "--code", type=str, help="Code to execute")
    exec_group.add_argument("-f", "--file", type=str, help="File containing code")
    exec_parser.add_argument(
        "--max-output",
        type=int,
        default=8000,
        help="Maximum output characters",
    )
    exec_parser.set_defaults(func=cmd_exec)

    # Status command
    status_parser = subparsers.add_parser("status", help="Show RLM status")
    status_parser.set_defaults(func=cmd_status)

    # Analyze command
    analyze_parser = subparsers.add_parser("analyze", help="Analyze a file")
    analyze_parser.add_argument("file", type=str, help="File to analyze")
    analyze_parser.add_argument("query", type=str, help="What to analyze for")
    analyze_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose output",
    )
    analyze_parser.set_defaults(func=cmd_analyze)

    # Chunk command
    chunk_parser = subparsers.add_parser("chunk", help="Chunk a file")
    chunk_parser.add_argument("file", type=str, help="File to chunk")
    chunk_parser.add_argument(
        "-s",
        "--size",
        type=int,
        default=200_000,
        help="Target chunk size",
    )
    chunk_parser.add_argument(
        "-o",
        "--overlap",
        type=int,
        default=1000,
        help="Overlap between chunks",
    )
    chunk_parser.add_argument(
        "--semantic",
        action="store_true",
        default=True,
        help="Use semantic boundaries",
    )
    chunk_parser.add_argument(
        "--output",
        type=str,
        help="Output directory for chunks",
    )
    chunk_parser.set_defaults(func=cmd_chunk)

    # Version command
    version_parser = subparsers.add_parser("version", help="Show version")
    version_parser.set_defaults(func=cmd_version)

    args = parser.parse_args(argv)

    if not hasattr(args, "func"):
        parser.print_help()
        return 1

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
