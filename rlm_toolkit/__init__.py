"""RLM Toolkit - Recursive Language Model for Unlimited Context

A Python toolkit for processing documents and contexts that exceed
typical LLM context window limits using the RLM (Recursive Language Model)
pattern.

Usage:
    >>> from rlm_toolkit import analyze, chunk
    >>>
    >>> # Simple one-line analysis
    >>> result = analyze("large_file.txt", "find security issues")
    >>> print(f"Found {len(result.findings)} issues")
    >>>
    >>> # Chunk content for parallel processing
    >>> chunks = chunk(content, size=200000)
    >>> print(f"Created {len(chunks)} chunks")

Modules:
    core: REPL and state management
    fusion: Auto-RLM functionality
    validation: Result validation and quality gates
    recovery: Crash recovery and checkpointing
    progress: Progress tracking and ETA
    chunking: Hierarchical and semantic chunking
    search: Vector and temporal search

Example:
    See examples/ directory for detailed usage examples.
"""

from __future__ import annotations

# Core functionality
from rlm_toolkit.core import (
    RLMCore,
    RLMState,
    RlmReplError,
)

# Auto-RLM
from rlm_toolkit.fusion import (
    RLMFusionCore,
    RLMEnforcer,
    ContentAnalyzer,
    ContentProfile,
    AutoRLMResult,
    analyze,
)

# Validation
from rlm_toolkit.validation import (
    ResultValidator,
    ValidationResult,
    ValidationRule,
    validate,
)

# Recovery
from rlm_toolkit.recovery import (
    RecoveryManager,
    Checkpoint,
    start_job,
    resume_job,
)

# Progress tracking
from rlm_toolkit.progress import (
    ProgressTracker,
    MultiStageProgress,
    ProgressState,
    track,
)

# Chunking
from rlm_toolkit.chunking import (
    SemanticChunker,
    HierarchicalChunker,
    AdaptiveChunker,
    Chunk,
    HierarchicalNode,
    chunk,
    chunk_file,
)

# Search
from rlm_toolkit.search import (
    VectorSearch,
    VectorStore,
    SimpleEmbedding,
    TemporalAnalyzer,
    vector_search,
    analyze_temporal,
)

__version__ = "3.0.0"
__author__ = "Brainqub3"
__email__ = "info@brainqub3.com"

# Main exports
__all__ = [
    # Core
    "RLMCore",
    "RLMState",
    "RlmReplError",
    # Auto-RLM
    "RLMFusionCore",
    "RLMEnforcer",
    "ContentAnalyzer",
    "ContentProfile",
    "AutoRLMResult",
    "analyze",
    # Validation
    "ResultValidator",
    "ValidationResult",
    "ValidationRule",
    "validate",
    # Recovery
    "RecoveryManager",
    "Checkpoint",
    "start_job",
    "resume_job",
    # Progress
    "ProgressTracker",
    "MultiStageProgress",
    "ProgressState",
    "track",
    # Chunking
    "SemanticChunker",
    "HierarchicalChunker",
    "AdaptiveChunker",
    "Chunk",
    "HierarchicalNode",
    "chunk",
    "chunk_file",
    # Search
    "VectorSearch",
    "VectorStore",
    "SimpleEmbedding",
    "TemporalAnalyzer",
    "vector_search",
    "analyze_temporal",
    # Metadata
    "__version__",
]


def get_version() -> str:
    """Get RLM Toolkit version."""
    return __version__


def quick_analyze(file_path: str, query: str) -> AutoRLMResult:
    """Quick one-line analysis of a file.

    This is the simplest way to use RLM - just specify the file
    and what you want to find.

    Args:
        file_path: Path to file to analyze
        query: What to look for

    Returns:
        Analysis results

    Example:
        >>> result = quick_analyze("logs.txt", "find all errors")
        >>> for finding in result.findings:
        ...     print(finding)
    """
    return analyze(file_path, query)


def info() -> dict:
    """Get information about the RLM Toolkit.

    Returns:
        Dictionary with version and feature information
    """
    return {
        "version": __version__,
        "author": __author__,
        "features": [
            "unlimited_context",
            "auto_chunking",
            "semantic_boundaries",
            "progress_tracking",
            "crash_recovery",
            "result_validation",
            "vector_search",
            "temporal_analysis",
        ],
        "modules": [
            "core",
            "fusion",
            "validation",
            "recovery",
            "progress",
            "chunking",
            "search",
        ],
    }
