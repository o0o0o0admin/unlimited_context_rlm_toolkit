"""RLM Progress Tracking System

Visual progress bars, ETA, and status updates.
"""

from __future__ import annotations

import sys
import time
from typing import Optional, List, Dict, Any
from dataclasses import dataclass


@dataclass
class ProgressState:
    """Current progress state."""

    total: int
    completed: int
    current_item: str
    start_time: float
    status: str
    metadata: Dict[str, Any]


class ProgressTracker:
    """
    Visual progress tracking for RLM analysis.

    Features:
    - Progress bars (text-based)
    - ETA calculation
    - Status updates
    - Rate tracking
    """

    def __init__(
        self,
        total: int,
        description: str = "Processing",
        bar_width: int = 40,
        show_eta: bool = True,
        show_rate: bool = True,
    ):
        self.total = total
        self.completed = 0
        self.description = description
        self.bar_width = bar_width
        self.show_eta = show_eta
        self.show_rate = show_rate
        self.start_time = time.time()
        self.last_update_time = self.start_time
        self.current_item = ""
        self.status = "running"
        self.metadata: Dict[str, Any] = {}

        # Print initial state
        self._render()

    def update(
        self,
        completed: Optional[int] = None,
        current_item: Optional[str] = None,
        status: Optional[str] = None,
        metadata_updates: Optional[Dict[str, Any]] = None,
    ):
        """Update progress."""
        if completed is not None:
            self.completed = completed
        if current_item is not None:
            self.current_item = current_item
        if status is not None:
            self.status = status
        if metadata_updates:
            self.metadata.update(metadata_updates)

        self.last_update_time = time.time()
        self._render()

    def increment(self, amount: int = 1, current_item: Optional[str] = None):
        """Increment progress by amount."""
        self.completed += amount
        if current_item:
            self.current_item = current_item
        self.last_update_time = time.time()
        self._render()

    def _render(self):
        """Render progress bar."""
        # Calculate progress
        progress = self.completed / self.total if self.total > 0 else 0
        percentage = progress * 100

        # Build progress bar
        filled = int(self.bar_width * progress)
        bar = "█" * filled + "░" * (self.bar_width - filled)

        # Calculate ETA
        eta_str = ""
        if self.show_eta and self.completed > 0:
            elapsed = self.last_update_time - self.start_time
            rate = self.completed / elapsed
            remaining = self.total - self.completed
            eta_seconds = remaining / rate if rate > 0 else 0

            if eta_seconds > 3600:
                eta_str = (
                    f"ETA: {int(eta_seconds / 3600)}h {int((eta_seconds % 3600) / 60)}m"
                )
            elif eta_seconds > 60:
                eta_str = f"ETA: {int(eta_seconds / 60)}m {int(eta_seconds % 60)}s"
            else:
                eta_str = f"ETA: {int(eta_seconds)}s"

        # Calculate rate
        rate_str = ""
        if self.show_rate:
            elapsed = self.last_update_time - self.start_time
            if elapsed > 0:
                rate = self.completed / elapsed
                rate_str = f"({rate:.1f}/s)"

        # Build status line
        status_parts = [
            f"\r{self.description}",
            f"[{bar}]",
            f"{percentage:5.1f}%",
            f"({self.completed}/{self.total})",
            eta_str,
            rate_str,
        ]

        # Add current item if present
        if self.current_item:
            # Truncate if too long
            item_display = (
                self.current_item[:30] + "..."
                if len(self.current_item) > 33
                else self.current_item
            )
            status_parts.append(f"- {item_display}")

        # Print
        line = " ".join(filter(None, status_parts))
        sys.stdout.write(line[:80] + " " * max(0, 80 - len(line)) + "\r")
        sys.stdout.flush()

    def finish(self, message: str = "Complete"):
        """Finish progress tracking."""
        self.completed = self.total
        self.status = "complete"
        self._render()
        sys.stdout.write(f"\n{message}\n")
        sys.stdout.flush()

    def error(self, message: str):
        """Mark as error."""
        self.status = "error"
        sys.stdout.write(f"\nERROR: {message}\n")
        sys.stdout.flush()

    def get_state(self) -> ProgressState:
        """Get current progress state."""
        return ProgressState(
            total=self.total,
            completed=self.completed,
            current_item=self.current_item,
            start_time=self.start_time,
            status=self.status,
            metadata=self.metadata.copy(),
        )

    def get_elapsed(self) -> float:
        """Get elapsed time in seconds."""
        return time.time() - self.start_time

    def get_eta(self) -> Optional[float]:
        """Get estimated time remaining in seconds."""
        if self.completed == 0:
            return None

        elapsed = time.time() - self.start_time
        rate = self.completed / elapsed
        remaining = self.total - self.completed

        return remaining / rate if rate > 0 else None

    def get_rate(self) -> float:
        """Get processing rate (items per second)."""
        elapsed = time.time() - self.start_time
        if elapsed == 0:
            return 0.0
        return self.completed / elapsed


class MultiStageProgress:
    """Progress tracking across multiple stages."""

    def __init__(
        self,
        stages: List[str],
        description: str = "Analysis",
    ):
        self.stages = stages
        self.current_stage = 0
        self.description = description
        self.stage_trackers: Dict[int, ProgressTracker] = {}

    def start_stage(
        self,
        stage_index: int,
        total: int,
    ) -> ProgressTracker:
        """Start a new stage."""
        self.current_stage = stage_index
        stage_name = (
            self.stages[stage_index]
            if stage_index < len(self.stages)
            else f"Stage {stage_index}"
        )

        print(
            f"\n[{self.description}] Stage {stage_index + 1}/{len(self.stages)}: {stage_name}"
        )

        tracker = ProgressTracker(
            total=total,
            description=f"  {stage_name}",
        )
        self.stage_trackers[stage_index] = tracker
        return tracker

    def get_overall_progress(self) -> float:
        """Get overall progress across all stages."""
        if not self.stage_trackers:
            return 0.0

        total_progress = sum(
            t.completed / t.total if t.total > 0 else 0
            for t in self.stage_trackers.values()
        )
        return total_progress / len(self.stages)


# Convenience function
def track(
    total: int,
    description: str = "Processing",
) -> ProgressTracker:
    """Create a progress tracker.

    Args:
        total: Total number of items
        description: Description of the operation

    Returns:
        ProgressTracker instance

    Example:
        >>> tracker = track(100, "Analyzing chunks")
        >>> for i in range(100):
        ...     # Do work
        ...     tracker.increment()
        >>> tracker.finish("Done!")
    """
    return ProgressTracker(total=total, description=description)
