"""Auto-RLM Fusion System

Makes RLM automatic and invisible to the user.
User just works, RLM handles everything automatically.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable, Tuple
from dataclasses import dataclass, field


@dataclass
class AutoRLMResult:
    """Result from automatic RLM analysis."""

    query: str
    content_type: str
    chunks_analyzed: int
    findings: List[Dict[str, Any]]
    confidence: float
    time_seconds: float
    used_rlm: bool
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ContentProfile:
    """Profile of content characteristics."""

    content_type: str
    avg_line_length: float
    structure_score: float
    code_density: float
    natural_boundary_score: float
    recommended_chunk_size: int
    recommended_overlap: int


class ContentAnalyzer:
    """Analyzes content to determine optimal processing strategy."""

    def __init__(self):
        self.patterns = {
            "code": [
                r"def\s+\w+",
                r"class\s+\w+",
                r"import\s+\w+",
                r"from\s+\w+",
                r"[{;]$",
            ],
            "logs": [
                r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}",
                r"INFO|ERROR|WARN|DEBUG|TRACE",
                r"\[.*?\]",
            ],
            "markdown": [
                r"^#{1,6}\s+",
                r"\*\*.*?\*\*",
                r"\[.*?\]\(.*?\)",
                r"```",
            ],
            "json": [
                r"^\s*[\{\[]",
                r'"\w+":\s*"',
            ],
            "text": [
                r"\n\n+",
                r"Chapter|Section|Part\s+\d+",
            ],
        }

    def detect_content_type(self, content: str) -> str:
        """Detect the type of content."""
        scores: Dict[str, int] = {}

        for content_type, patterns in self.patterns.items():
            score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, content, re.MULTILINE))
                score += matches
            scores[content_type] = score

        # Normalize by content length
        content_len = max(len(content) / 1000, 1)
        for ct in scores:
            scores[ct] = scores[ct] / content_len

        # Find best match
        if not scores:
            return "text"

        best_type = max(scores, key=scores.get)
        best_score = scores[best_type]

        # If all scores are low, default to text
        if best_score < 0.5:
            return "text"

        return best_type

    def analyze_structure(self, content: str) -> ContentProfile:
        """Analyze content structure and create profile."""
        content_type = self.detect_content_type(content)
        lines = content.split("\n")

        # Calculate metrics
        avg_line_length = sum(len(line) for line in lines) / max(len(lines), 1)

        # Structure score: how well organized is it
        headers = len(re.findall(r"\n#+\s+", content))
        paragraphs = len(re.findall(r"\n\n+", content))
        structure_score = min((headers + paragraphs) / max(len(lines) / 100, 1), 1.0)

        # Code density
        code_lines = len(
            [l for l in lines if re.match(r"^\s*(def|class|if|for|while|return)", l)]
        )
        code_density = code_lines / max(len(lines), 1)

        # Natural boundary score
        boundaries = len(re.findall(r"\n\n\n+|\n#+\s+|\n(?:def|class)\s+", content))
        natural_boundary_score = min(boundaries / max(len(content) / 50000, 1), 1.0)

        # Recommendations based on content type
        recommendations = {
            "code": (50000, 500),  # 50KB chunks, 500 overlap
            "logs": (100000, 1000),  # 100KB chunks, 1000 overlap
            "markdown": (150000, 1000),
            "json": (50000, 500),
            "text": (200000, 1000),
        }

        chunk_size, overlap = recommendations.get(content_type, (200000, 1000))

        # Adjust based on structure
        if natural_boundary_score > 0.7:
            # Content has good natural boundaries, can use larger chunks
            chunk_size = int(chunk_size * 1.2)

        if structure_score > 0.5:
            # Well-structured content, smaller overlap sufficient
            overlap = int(overlap * 0.8)

        return ContentProfile(
            content_type=content_type,
            avg_line_length=avg_line_length,
            structure_score=structure_score,
            code_density=code_density,
            natural_boundary_score=natural_boundary_score,
            recommended_chunk_size=chunk_size,
            recommended_overlap=overlap,
        )


class RLMFusionCore:
    """
    Core automatic RLM system.
    User just calls analyze(), RLM does everything.
    """

    RLM_THRESHOLD = 10000  # 10KB - auto-engage RLM

    def __init__(self):
        self.state_dir = Path(".opencode/rlm_state")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.analyzer = ContentAnalyzer()
        self.current_job: Optional[str] = None

    def analyze(
        self,
        content_or_path: str | Path,
        query: Optional[str] = None,
        verbose: bool = True,
    ) -> AutoRLMResult:
        """
        ONE-FUNCTION automatic analysis.

        Args:
            content_or_path: Content string or file path
            query: What to analyze (optional)
            verbose: Show progress

        Returns:
            AutoRLMResult with findings

        Usage:
            result = rlm.analyze("huge_file.txt", "find security issues")
            # Everything automatic: detection, chunking, analysis, synthesis
        """
        start_time = time.time()

        # Step 1: Load content
        content, source = self._load_content(content_or_path)

        if verbose:
            print(f"Analyzing: {source} ({len(content):,} chars)")

        # Step 2: Auto-detect content type and profile
        profile = self.analyzer.analyze_structure(content)

        if verbose:
            print(f"  Detected: {profile.content_type}")
            print(f"  Structure score: {profile.structure_score:.2f}")
            print(f"  Chunk size: {profile.recommended_chunk_size:,} chars")

        # Step 3: Auto-decision - use RLM?
        if len(content) < self.RLM_THRESHOLD:
            # Small file - direct analysis
            if verbose:
                print("  Small file - direct analysis")

            findings = self._direct_analysis(content, query)

            return AutoRLMResult(
                query=query or "",
                content_type=profile.content_type,
                chunks_analyzed=1,
                findings=findings,
                confidence=1.0,
                time_seconds=time.time() - start_time,
                used_rlm=False,
                metadata={"method": "direct", "profile": profile.__dict__},
            )

        # Step 4: RLM workflow for large files
        if verbose:
            print(f"  Large file - using RLM workflow")

        # Chunk the content
        chunks = self._create_chunks(content, profile)

        if verbose:
            print(f"  Created {len(chunks)} chunks")

        # Process chunks
        findings = self._process_chunks(chunks, query, verbose)

        # Synthesize results
        confidence = self._calculate_confidence(findings, len(chunks))

        return AutoRLMResult(
            query=query or "",
            content_type=profile.content_type,
            chunks_analyzed=len(chunks),
            findings=findings,
            confidence=confidence,
            time_seconds=time.time() - start_time,
            used_rlm=True,
            metadata={
                "method": "rlm",
                "profile": profile.__dict__,
                "chunks": len(chunks),
            },
        )

    def _load_content(self, content_or_path: str | Path) -> Tuple[str, str]:
        """Load content from string or file path."""
        if isinstance(content_or_path, Path):
            content = content_or_path.read_text(encoding="utf-8")
            return content, str(content_or_path)

        if isinstance(content_or_path, str):
            # Check if it's a file path
            path = Path(content_or_path)
            if path.exists() and len(content_or_path) < 1000:
                content = path.read_text(encoding="utf-8")
                return content, str(path)

            # It's raw content
            return content_or_path, "inline"

        return str(content_or_path), "unknown"

    def _create_chunks(
        self,
        content: str,
        profile: ContentProfile,
    ) -> List[Tuple[int, int, str]]:
        """Create chunks with smart boundaries."""
        size = profile.recommended_chunk_size
        overlap = profile.recommended_overlap

        chunks = []
        step = size - overlap

        for start in range(0, len(content), step):
            end = min(len(content), start + size)

            # If not at end, try to find natural boundary
            if end < len(content) and profile.natural_boundary_score > 0.3:
                # Look for good boundary within overlap region
                search_start = end - overlap
                search_end = min(len(content), end + overlap)

                # Try to find paragraph or section boundary
                boundary_pattern = r"\n\n|\n#+\s+|\n(?:def|class)\s+"
                match = re.search(boundary_pattern, content[search_start:search_end])

                if match:
                    end = search_start + match.start()

            chunk_content = content[start:end]
            chunks.append((start, end, chunk_content))

            if end >= len(content):
                break

        return chunks

    def _process_chunks(
        self,
        chunks: List[Tuple[int, int, str]],
        query: Optional[str],
        verbose: bool,
    ) -> List[Dict[str, Any]]:
        """Process chunks and collect findings."""
        all_findings: List[Dict[str, Any]] = []

        for i, (start, end, content) in enumerate(chunks):
            if verbose:
                print(f"  Processing chunk {i + 1}/{len(chunks)}...", end="\r")

            # Here we would delegate to sub-LLM
            # For now, collect metadata about chunks
            chunk_findings = self._analyze_chunk(content, query, i, start, end)
            all_findings.extend(chunk_findings)

        if verbose:
            print()  # Newline after progress

        return all_findings

    def _analyze_chunk(
        self,
        content: str,
        query: Optional[str],
        chunk_index: int,
        start: int,
        end: int,
    ) -> List[Dict[str, Any]]:
        """Analyze a single chunk (placeholder for sub-LLM call)."""
        # This would integrate with the subagent system
        # For now, return chunk metadata
        return [
            {
                "chunk_index": chunk_index,
                "start": start,
                "end": end,
                "size": len(content),
                "query": query,
                "preview": content[:200] + "..." if len(content) > 200 else content,
            }
        ]

    def _direct_analysis(
        self,
        content: str,
        query: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Direct analysis for small files."""
        return [
            {
                "type": "direct_analysis",
                "size": len(content),
                "query": query,
                "preview": content[:500] + "..." if len(content) > 500 else content,
            }
        ]

    def _calculate_confidence(
        self,
        findings: List[Dict[str, Any]],
        num_chunks: int,
    ) -> float:
        """Calculate confidence score based on findings."""
        if not findings:
            return 0.0

        # Simple heuristic: more chunks processed = higher confidence
        base_confidence = min(0.5 + (num_chunks * 0.05), 0.95)

        # Adjust based on finding quality
        quality_score = sum(
            1 for f in findings if f.get("chunk_index") is not None
        ) / max(len(findings), 1)

        return base_confidence * quality_score


class RLMEnforcer:
    """
    Enforcement layer - intercepts file operations.
    Automatically uses RLM for files >10KB.
    User never thinks about RLM.
    """

    def __init__(self):
        self.fusion = RLMFusionCore()
        self._installed = False

    def install(self):
        """Install enforcement hooks."""
        if self._installed:
            return

        print("RLM Auto-Fusion: Enabled")
        print(f"  Threshold: {RLMFusionCore.RLM_THRESHOLD:,} chars")
        print("  Large files will automatically use RLM")

        self._installed = True

    def read_file(self, file_path: str | Path, **kwargs) -> AutoRLMResult:
        """
        Read file with automatic RLM for large files.

        Args:
            file_path: Path to file
            **kwargs: Additional arguments passed to analyze()

        Returns:
            AutoRLMResult with file analysis
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Get file size
        size = path.stat().st_size

        # Auto-decision: RLM or direct read?
        if size > RLMFusionCore.RLM_THRESHOLD:
            print(f"Auto-RLM: {path.name} ({size:,} bytes) -> RLM workflow")
            return self.fusion.analyze(path, **kwargs)
        else:
            # Small file - read directly
            content = path.read_text(encoding="utf-8")
            return AutoRLMResult(
                query=kwargs.get("query", ""),
                content_type="text",
                chunks_analyzed=1,
                findings=[{"content": content}],
                confidence=1.0,
                time_seconds=0,
                used_rlm=False,
                metadata={"method": "direct_read", "size": size},
            )


# Convenience function
def analyze(
    content_or_path: str | Path,
    query: Optional[str] = None,
    verbose: bool = True,
) -> AutoRLMResult:
    """Convenience function for one-line RLM analysis.

    Args:
        content_or_path: Content string or file path to analyze
        query: What to look for (optional)
        verbose: Show progress output

    Returns:
        AutoRLMResult containing all findings

    Example:
        >>> result = analyze("large_file.txt", "find security issues")
        >>> print(f"Found {len(result.findings)} issues")
        >>> print(f"Confidence: {result.confidence:.1%}")
    """
    fusion = RLMFusionCore()
    return fusion.analyze(content_or_path, query, verbose)
