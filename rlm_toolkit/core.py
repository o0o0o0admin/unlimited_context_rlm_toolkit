"""Core REPL and state management for RLM.

This module provides the foundational REPL (Read-Eval-Print Loop) functionality
for managing unlimited context across the entire conversation.
"""

from __future__ import annotations

import argparse
import io
import os
import pickle
import re
import sys
import textwrap
import time
import traceback
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional, Callable


DEFAULT_STATE_PATH = Path(".opencode/rlm_state/state.pkl")
DEFAULT_MAX_OUTPUT_CHARS = 8000


class RlmReplError(RuntimeError):
    """Exception raised for REPL-related errors."""

    pass


class RLMState:
    """Manages persistent state for RLM operations."""

    def __init__(self, state_path: Path = DEFAULT_STATE_PATH):
        self.state_path = state_path
        self._state: Dict[str, Any] = {}
        self.buffers: List[str] = []
        self.context: Dict[str, Any] = {
            "path": None,
            "loaded_at": None,
            "content": "",
        }

    def load(self) -> Dict[str, Any]:
        """Load state from disk."""
        if not self.state_path.exists():
            raise RlmReplError(
                f"No state found at {self.state_path}. Run: rlm init <context_path>"
            )
        with self.state_path.open("rb") as f:
            self._state = pickle.load(f)
        if not isinstance(self._state, dict):
            raise RlmReplError(f"Corrupt state file: {self.state_path}")

        # Restore context reference
        self.context = self._state.get("context", self.context)
        self.buffers = self._state.get("buffers", [])
        return self._state

    def save(self) -> None:
        """Save state to disk."""
        self._ensure_parent_dir(self.state_path)

        # Filter to only pickleable objects
        state_to_save, dropped = self._filter_pickleable(self._state)
        if dropped:
            print(f"Warning: Dropped non-pickleable keys: {dropped}", file=sys.stderr)

        tmp_path = self.state_path.with_suffix(self.state_path.suffix + ".tmp")
        with tmp_path.open("wb") as f:
            pickle.dump(state_to_save, f, protocol=pickle.HIGHEST_PROTOCOL)
        tmp_path.replace(self.state_path)

    def init_context(self, file_path: Path, max_bytes: Optional[int] = None) -> None:
        """Initialize context from a file."""
        if not file_path.exists():
            raise RlmReplError(f"Context file does not exist: {file_path}")

        data: bytes
        with file_path.open("rb") as f:
            data = f.read() if max_bytes is None else f.read(max_bytes)

        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            content = data.decode("utf-8", errors="replace")

        self.context = {
            "path": str(file_path),
            "loaded_at": time.time(),
            "content": content,
        }
        self._state["context"] = self.context
        self._state["buffers"] = self.buffers
        self.save()

    def get_content(self) -> str:
        """Get the current context content."""
        return self.context.get("content", "")

    @staticmethod
    def _ensure_parent_dir(path: Path) -> None:
        """Ensure parent directory exists."""
        path.parent.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _is_pickleable(value: Any) -> bool:
        """Check if a value can be pickled."""
        try:
            pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL)
            return True
        except Exception:
            return False

    @staticmethod
    def _filter_pickleable(d: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """Filter dictionary to only pickleable values."""
        kept: Dict[str, Any] = {}
        dropped: List[str] = []
        for k, v in d.items():
            if RLMState._is_pickleable(v):
                kept[k] = v
            else:
                dropped.append(k)
        return kept, dropped


class RLMCore:
    """Core RLM functionality with helper methods."""

    def __init__(self, state: Optional[RLMState] = None):
        self.state = state or RLMState()
        self._helpers: Optional[Dict[str, Any]] = None

    def init(self, file_path: str, state_path: Optional[str] = None) -> str:
        """Initialize RLM with a context file.

        Args:
            file_path: Path to the context file
            state_path: Optional custom state file path

        Returns:
            Status message
        """
        if state_path:
            self.state = RLMState(Path(state_path))

        path = Path(file_path)
        self.state.init_context(path)

        content = self.state.get_content()
        return (
            f"Initialized RLM state at: {self.state.state_path}\n"
            f"Context: {path} ({len(content):,} characters)"
        )

    def exec(
        self,
        code: str,
        max_output_chars: int = DEFAULT_MAX_OUTPUT_CHARS,
    ) -> str:
        """Execute Python code with access to RLM context.

        Args:
            code: Python code to execute
            max_output_chars: Maximum output length

        Returns:
            Execution output as string
        """
        # Load current state
        try:
            self.state.load()
        except RlmReplError:
            return "Error: No state initialized. Run 'rlm init <file>' first."

        # Prepare execution environment
        content_ref = self.state.context
        buffers_ref = self.state.buffers

        # Build helper functions
        helpers = self._build_helpers(content_ref, buffers_ref)

        # Create execution namespace
        exec_ns: Dict[str, Any] = {
            "context": content_ref,
            "content": content_ref.get("content", ""),
            "buffers": buffers_ref,
            "__builtins__": __builtins__,
        }
        exec_ns.update(helpers)

        # Capture output
        out = io.StringIO()
        err = io.StringIO()

        try:
            with redirect_stdout(out), redirect_stderr(err):
                exec(code, exec_ns)
        except Exception as e:
            err.write(f"Error: {e}\n")
            err.write(traceback.format_exc())

        # Save any modified state back
        self.state.context = exec_ns.get("context", content_ref)
        self.state.buffers = exec_ns.get("buffers", buffers_ref)
        self.state.save()

        # Build output
        output = out.getvalue()
        error_output = err.getvalue()

        result = output
        if error_output:
            result += f"\n[Errors]:\n{error_output}"

        # Truncate if needed
        if len(result) > max_output_chars:
            result = result[:max_output_chars] + (
                f"\n... [truncated to {max_output_chars} chars] ..."
            )

        return result

    def _build_helpers(
        self,
        context_ref: Dict[str, Any],
        buffers_ref: List[str],
    ) -> Dict[str, Any]:
        """Build helper functions for code execution."""

        def peek(start: int = 0, end: int = 1000) -> str:
            """View a slice of the context content."""
            content = context_ref.get("content", "")
            return content[start:end]

        def grep(
            pattern: str,
            max_matches: int = 20,
            window: int = 120,
            flags: int = 0,
        ) -> List[Dict[str, Any]]:
            """Search for pattern in content with context windows.

            Args:
                pattern: Regex pattern to search for
                max_matches: Maximum number of matches to return
                window: Characters of context around each match
                flags: Regex flags (e.g., re.IGNORECASE)

            Returns:
                List of match dictionaries with 'match', 'span', and 'snippet'
            """
            content = context_ref.get("content", "")
            out: List[Dict[str, Any]] = []
            for m in re.finditer(pattern, content, flags):
                start, end = m.span()
                snippet_start = max(0, start - window)
                snippet_end = min(len(content), end + window)
                out.append(
                    {
                        "match": m.group(0),
                        "span": (start, end),
                        "snippet": content[snippet_start:snippet_end],
                    }
                )
                if len(out) >= max_matches:
                    break
            return out

        def chunk_indices(
            size: int = 200_000,
            overlap: int = 0,
        ) -> List[Tuple[int, int]]:
            """Calculate chunk boundaries.

            Args:
                size: Characters per chunk
                overlap: Overlapping characters between chunks

            Returns:
                List of (start, end) tuples
            """
            if size <= 0:
                raise ValueError("size must be > 0")
            if overlap < 0:
                raise ValueError("overlap must be >= 0")
            if overlap >= size:
                raise ValueError("overlap must be < size")

            content = context_ref.get("content", "")
            n = len(content)
            spans: List[Tuple[int, int]] = []
            step = size - overlap

            for start in range(0, n, step):
                end = min(n, start + size)
                spans.append((start, end))
                if end >= n:
                    break

            return spans

        def write_chunks(
            out_dir: str | os.PathLike,
            size: int = 200_000,
            overlap: int = 0,
            prefix: str = "chunk",
            encoding: str = "utf-8",
        ) -> List[str]:
            """Write context content to chunk files.

            Args:
                out_dir: Output directory for chunks
                size: Characters per chunk
                overlap: Overlapping characters
                prefix: Filename prefix
                encoding: Text encoding

            Returns:
                List of written file paths
            """
            content = context_ref.get("content", "")
            spans = chunk_indices(size=size, overlap=overlap)
            out_path = Path(out_dir)
            out_path.mkdir(parents=True, exist_ok=True)

            paths: List[str] = []
            for i, (s, e) in enumerate(spans):
                p = out_path / f"{prefix}_{i:04d}.txt"
                p.write_text(content[s:e], encoding=encoding)
                paths.append(str(p))

            return paths

        def add_buffer(text: str) -> None:
            """Add text to the buffers list."""
            buffers_ref.append(str(text))

        # Semantic chunking with natural boundaries
        def semantic_chunk_indices(
            size: int = 200_000,
            overlap: int = 1000,
        ) -> List[Tuple[int, int]]:
            """Create chunks at natural boundaries (paragraphs, sections).

            Args:
                size: Target chunk size
                overlap: Overlapping characters

            Returns:
                List of (start, end) tuples respecting natural boundaries
            """
            content = context_ref.get("content", "")
            n = len(content)

            # Boundary patterns in priority order
            boundary_patterns = [
                r"\n\n\n+",  # Multiple newlines (major sections)
                r"\n#{1,4}\s+",  # Markdown headers
                r"\n(?:def|class)\s+",  # Python definitions
                r"\n\n",  # Paragraph breaks
                r"[.!?]\s+",  # Sentence endings
            ]

            spans: List[Tuple[int, int]] = []
            step = size - overlap
            start = 0

            while start < n:
                target_end = min(n, start + size)

                # If at end, just use remaining content
                if target_end >= n:
                    spans.append((start, n))
                    break

                # Find best boundary near target
                best_end = target_end
                best_score = 0

                search_start = max(start + size // 2, target_end - overlap)
                search_end = min(n, target_end + overlap)
                search_region = content[search_start:search_end]

                for pattern in boundary_patterns:
                    for m in re.finditer(pattern, search_region):
                        pos = search_start + m.start()
                        # Score based on boundary quality
                        score = len(boundary_patterns) - boundary_patterns.index(
                            pattern
                        )
                        if score > best_score:
                            best_score = score
                            best_end = pos

                spans.append((start, best_end))
                start = best_end - overlap

                if best_end >= n:
                    break

            return spans

        def status() -> str:
            """Get current RLM status."""
            content = context_ref.get("content", "")
            path = context_ref.get("path", "None")
            loaded_at = context_ref.get("loaded_at")

            status_str = f"Context path: {path}\n"
            status_str += f"Content size: {len(content):,} characters\n"
            status_str += f"Buffers: {len(buffers_ref)}\n"

            if loaded_at:
                age = time.time() - loaded_at
                status_str += f"Loaded: {age:.1f}s ago\n"

            return status_str

        return {
            "peek": peek,
            "grep": grep,
            "chunk_indices": chunk_indices,
            "semantic_chunk_indices": semantic_chunk_indices,
            "write_chunks": write_chunks,
            "add_buffer": add_buffer,
            "status": status,
        }


# CLI interface functions
def cmd_init(args: argparse.Namespace) -> int:
    """Initialize RLM with a context file."""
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
        print(core.state.context.get("path", "No context loaded"))
        print(f"Content: {len(core.state.get_content()):,} characters")
        print(f"Buffers: {len(core.state.buffers)}")
    except RlmReplError as e:
        print(f"Status: {e}")
        return 1
    return 0


def main() -> int:
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        prog="rlm-core",
        description="RLM Core - REPL and state management",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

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
        default=DEFAULT_MAX_OUTPUT_CHARS,
        help="Maximum output characters",
    )
    exec_parser.set_defaults(func=cmd_exec)

    # Status command
    status_parser = subparsers.add_parser("status", help="Show RLM status")
    status_parser.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
