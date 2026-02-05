"""RLM Chunking System

Hierarchical and semantic chunking for optimal content splitting.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any


@dataclass
class Chunk:
    """A content chunk with metadata."""

    index: int
    start: int
    end: int
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def size(self) -> int:
        """Size of chunk in characters."""
        return self.end - self.start


@dataclass
class HierarchicalNode:
    """A node in the hierarchical analysis tree."""

    level: int
    title: str
    start: int
    end: int
    children: List["HierarchicalNode"] = field(default_factory=list)
    summary: Optional[str] = None
    key_points: Optional[List[str]] = None
    parent: Optional["HierarchicalNode"] = None

    @property
    def size(self) -> int:
        return self.end - self.start

    def get_content(self, full_text: str) -> str:
        """Get the actual text content of this node."""
        return full_text[self.start : self.end]

    def add_child(self, child: "HierarchicalNode"):
        """Add a child node and set parent reference."""
        child.parent = self
        self.children.append(child)

    def get_path(self) -> str:
        """Get the hierarchical path to this node."""
        if self.parent is None:
            return self.title
        return f"{self.parent.get_path()} > {self.title}"

    def get_leaf_nodes(self) -> List["HierarchicalNode"]:
        """Get all leaf nodes under this node."""
        if not self.children:
            return [self]

        leaves: List[HierarchicalNode] = []
        for child in self.children:
            leaves.extend(child.get_leaf_nodes())
        return leaves


class SemanticChunker:
    """Creates semantically coherent chunks respecting natural boundaries."""

    def __init__(
        self,
        target_size: int = 200_000,
        overlap: int = 1000,
        respect_boundaries: bool = True,
    ):
        self.target_size = target_size
        self.overlap = min(overlap, target_size // 2)  # Ensure overlap < target_size/2
        self.respect_boundaries = respect_boundaries

    def chunk(self, content: str) -> List[Chunk]:
        """
        Create semantic chunks from content.

        Args:
            content: Text content to chunk

        Returns:
            List of Chunk objects
        """
        if not content:
            return []

        if self.respect_boundaries:
            return self._chunk_with_boundaries(content)
        else:
            return self._chunk_simple(content)

    def _chunk_simple(self, content: str) -> List[Chunk]:
        """Simple fixed-size chunking."""
        chunks: List[Chunk] = []
        n = len(content)
        step = max(1, self.target_size - self.overlap)

        for i, start in enumerate(range(0, n, step)):
            end = min(n, start + self.target_size)
            chunk = Chunk(
                index=i,
                start=start,
                end=end,
                content=content[start:end],
                metadata={"method": "simple"},
            )
            chunks.append(chunk)

            if end >= n:
                break

        return chunks

    def _chunk_with_boundaries(self, content: str) -> List[Chunk]:
        """Chunk with respect to natural boundaries."""
        # Boundary patterns in priority order
        boundary_patterns = [
            (r"\n\n\n+", "section", 10),  # Major sections
            (r"\n#{1,2}\s+.+?(?:\n|$)", "header", 9),  # Headers
            (r"\n(?:def|class)\s+\w+", "code_block", 8),  # Code blocks
            (r"\n\n", "paragraph", 5),  # Paragraphs
            (r"[.!?]\s+", "sentence", 2),  # Sentences
        ]

        chunks: List[Chunk] = []
        n = len(content)
        start = 0
        chunk_index = 0

        while start < n:
            target_end = min(n, start + self.target_size)

            # If at end, use remaining content
            if target_end >= n:
                chunk = Chunk(
                    index=chunk_index,
                    start=start,
                    end=n,
                    content=content[start:n],
                    metadata={
                        "method": "semantic",
                        "boundary": "end_of_content",
                    },
                )
                chunks.append(chunk)
                break

            # Find best boundary near target
            best_end = target_end
            best_score = 0
            best_boundary_type = "none"

            # Search within overlap region for best boundary
            search_start = max(start, target_end - self.overlap)
            search_end = min(n, target_end + self.overlap)
            search_region = content[search_start:search_end]

            for pattern, btype, score in boundary_patterns:
                for match in re.finditer(pattern, search_region):
                    pos = search_start + match.start()
                    # Prefer boundaries closer to target
                    distance = abs(pos - target_end)
                    adjusted_score = score - (distance / 1000)

                    if adjusted_score > best_score:
                        best_score = adjusted_score
                        best_end = pos
                        best_boundary_type = btype

            # Create chunk
            chunk = Chunk(
                index=chunk_index,
                start=start,
                end=best_end,
                content=content[start:best_end],
                metadata={
                    "method": "semantic",
                    "boundary": best_boundary_type,
                    "boundary_score": best_score,
                },
            )
            chunks.append(chunk)

            # Move to next chunk with overlap
            start = best_end - self.overlap
            chunk_index += 1

            if best_end >= n:
                break

        return chunks

    def chunk_file(self, file_path: Path) -> List[Chunk]:
        """Chunk content from a file."""
        content = file_path.read_text(encoding="utf-8")
        return self.chunk(content)


class HierarchicalChunker:
    """
    Creates a hierarchical tree of chunks for progressive analysis.

    Level 0: Entire document (root)
    Level 1: Major sections (chapters/articles)
    Level 2: Subsections (topics)
    Level 3: Details (paragraphs/functions)
    """

    def __init__(
        self,
        level1_size: int = 500_000,
        level2_size: int = 100_000,
        level3_size: int = 20_000,
    ):
        self.level_sizes = {
            1: level1_size,
            2: level2_size,
            3: level3_size,
        }

    def detect_boundaries(
        self,
        content: str,
        level: int,
    ) -> List[Tuple[int, str]]:
        """
        Detect natural boundaries based on content type.

        Returns list of (position, boundary_type) tuples.
        """
        boundaries = [(0, "start")]

        if level == 1:
            patterns = [
                (r"\n#{1,2}\s+(.+?)(?:\n|$)", "header"),
                (r"\n(?:CHAPTER|ARTICLE)\s+\d+", "chapter"),
                (r"\n={5,}\s*\n", "separator"),
                (r"\n\[.*?\]\s*\n", "marker"),
            ]
        elif level == 2:
            patterns = [
                (r"\n#{3,4}\s+(.+?)(?:\n|$)", "subsection"),
                (r"\n\d+\.\s+\w+", "numbered_section"),
                (r"\n(?:Section|Topic)\s*[:\d]", "section"),
                (r"\n-{3,}\s*\n", "minor_separator"),
            ]
        else:
            patterns = [
                (r"\n\n+", "paragraph"),
                (r"\n(?:def|class)\s+\w+", "code_block"),
                (r"\n\*\s+", "bullet"),
                (r"\n\d{4}-\d{2}-\d{2}", "timestamp"),
            ]

        for pattern, btype in patterns:
            for match in re.finditer(pattern, content, re.MULTILINE):
                pos = match.start()
                title = btype
                if match.groups():
                    title = match.group(1).strip()[:50]
                boundaries.append((pos, title))

        # Sort and deduplicate
        boundaries = sorted(set(boundaries), key=lambda x: x[0])
        boundaries.append((len(content), "end"))

        return boundaries

    def create_hierarchy(
        self,
        content: str,
        max_levels: int = 3,
    ) -> HierarchicalNode:
        """
        Create a hierarchical tree of chunks.

        Args:
            content: Full text content
            max_levels: How many levels deep to create (1-3)

        Returns:
            Root node containing the full hierarchy
        """
        root = HierarchicalNode(
            level=0,
            title="Document Root",
            start=0,
            end=len(content),
            children=[],
        )

        # Build hierarchy level by level
        current_level_nodes: List[HierarchicalNode] = [root]

        for level in range(1, min(max_levels + 1, 4)):
            next_level_nodes: List[HierarchicalNode] = []

            for parent in current_level_nodes:
                parent_content = content[parent.start : parent.end]

                # If parent is smaller than target size, don't subdivide
                if parent.size < self.level_sizes.get(level, 20000):
                    continue

                # Find boundaries within this parent
                parent_boundaries = self.detect_boundaries(parent_content, level)

                # Adjust positions to be relative to full content
                adjusted_boundaries = [
                    (parent.start + pos, title)
                    for pos, title in parent_boundaries[1:-1]  # Exclude start/end
                ]

                # Add start and end
                adjusted_boundaries = (
                    [(parent.start, "start")]
                    + adjusted_boundaries
                    + [(parent.end, "end")]
                )

                # Create children
                for i in range(len(adjusted_boundaries) - 1):
                    start_pos = adjusted_boundaries[i][0]
                    end_pos = adjusted_boundaries[i + 1][0]
                    title = adjusted_boundaries[i][1]

                    if end_pos > start_pos:
                        child = HierarchicalNode(
                            level=level,
                            title=title if title != "start" else f"Section {i + 1}",
                            start=start_pos,
                            end=end_pos,
                            children=[],
                            parent=parent,
                        )
                        parent.add_child(child)
                        next_level_nodes.append(child)

            current_level_nodes = next_level_nodes

        return root

    def get_chunks_at_level(
        self,
        root: HierarchicalNode,
        level: int,
        content: str,
    ) -> List[Chunk]:
        """Get all chunks at a specific hierarchy level."""
        chunks: List[Chunk] = []

        def collect_nodes(node: HierarchicalNode, current_level: int):
            if current_level == level:
                chunk = Chunk(
                    index=len(chunks),
                    start=node.start,
                    end=node.end,
                    content=node.get_content(content),
                    metadata={
                        "level": node.level,
                        "title": node.title,
                        "path": node.get_path(),
                        "children_count": len(node.children),
                    },
                )
                chunks.append(chunk)
            else:
                for child in node.children:
                    collect_nodes(child, current_level + 1)

        for child in root.children:
            collect_nodes(child, 1)

        return chunks


class AdaptiveChunker:
    """Adaptive chunking based on content characteristics."""

    def __init__(self):
        self.semantic_chunker = SemanticChunker()
        self.hierarchical_chunker = HierarchicalChunker()

    def chunk(
        self,
        content: str,
        method: str = "auto",
    ) -> List[Chunk]:
        """
        Chunk content using adaptive method selection.

        Args:
            content: Text content
            method: 'auto', 'semantic', 'hierarchical', or 'simple'

        Returns:
            List of chunks
        """
        if method == "auto":
            method = self._select_method(content)

        if method == "hierarchical":
            root = self.hierarchical_chunker.create_hierarchy(content)
            return self.hierarchical_chunker.get_chunks_at_level(root, 2, content)
        elif method == "semantic":
            return self.semantic_chunker.chunk(content)
        else:
            return self.semantic_chunker._chunk_simple(content)

    def _select_method(self, content: str) -> str:
        """Select best chunking method based on content."""
        # Check for strong hierarchical structure
        header_count = len(re.findall(r"\n#+\s+", content))

        if header_count > len(content) / 10000:  # Headers every ~10KB
            return "hierarchical"

        # Check for natural boundaries
        boundary_count = len(re.findall(r"\n\n\n+|\n(?:def|class)\s+", content))

        if boundary_count > len(content) / 50000:  # Boundaries every ~50KB
            return "semantic"

        return "simple"


# Convenience functions
def chunk(
    content: str,
    size: int = 200_000,
    overlap: Optional[int] = None,
    semantic: bool = True,
) -> List[Chunk]:
    """Convenience function for chunking.

    Args:
        content: Text to chunk
        size: Target chunk size
        overlap: Overlap between chunks (auto-calculated if None)
        semantic: Use semantic boundaries

    Returns:
        List of chunks
    """
    # Auto-calculate overlap if not specified (max 1000 or 10% of size)
    if overlap is None:
        overlap = min(1000, size // 10)

    chunker = SemanticChunker(
        target_size=size,
        overlap=overlap,
        respect_boundaries=semantic,
    )
    return chunker.chunk(content)


def chunk_file(
    path: Path,
    size: int = 200_000,
    overlap: Optional[int] = None,
) -> List[Chunk]:
    """Chunk content from a file.

    Args:
        path: Path to file
        size: Target chunk size
        overlap: Overlap between chunks (auto-calculated if None)

    Returns:
        List of chunks
    """
    if overlap is None:
        overlap = min(1000, size // 10)

    chunker = SemanticChunker(target_size=size, overlap=overlap)
    return chunker.chunk_file(path)
