"""RLM Crash Recovery System

Checkpoint and resume capability - never lose work.
"""

from __future__ import annotations

import json
import time
import signal
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Checkpoint:
    """A checkpoint of analysis progress."""

    timestamp: float
    job_id: str
    content_path: str
    query: Optional[str]
    chunks_total: int
    chunks_completed: int
    findings: List[Dict[str, Any]]
    metadata: Dict[str, Any]
    status: str  # 'in_progress', 'completed', 'failed'


class RecoveryManager:
    """
    Automatic checkpoint and resume system.

    Features:
    - Automatic checkpoints every N chunks
    - Signal handling for graceful shutdown
    - Resume from last checkpoint
    - Job history tracking
    """

    def __init__(
        self,
        checkpoint_dir: Path = Path(".opencode/rlm_state/checkpoints"),
        checkpoint_every: int = 10,
    ):
        self.checkpoint_dir = checkpoint_dir
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoint_every = checkpoint_every
        self.current_job: Optional[str] = None
        self.current_checkpoint: Optional[Checkpoint] = None
        self._old_sigint: Optional[Callable] = None
        self._old_sigterm: Optional[Callable] = None

    def setup_signal_handlers(self):
        """Setup handlers for graceful shutdown on interrupt."""
        # Save current handlers
        self._old_sigint = signal.getsignal(signal.SIGINT)
        self._old_sigterm = signal.getsignal(signal.SIGTERM)

        # Install new handlers
        signal.signal(signal.SIGINT, self._handle_interrupt)
        signal.signal(signal.SIGTERM, self._handle_interrupt)

    def restore_signal_handlers(self):
        """Restore original signal handlers."""
        if self._old_sigint:
            signal.signal(signal.SIGINT, self._old_sigint)
        if self._old_sigterm:
            signal.signal(signal.SIGTERM, self._old_sigterm)

    def _handle_interrupt(self, signum: int, frame: Any):
        """Handle interrupt signal - save checkpoint before exiting."""
        print(f"\nReceived signal {signum}, saving checkpoint...")

        if self.current_checkpoint:
            self._save_checkpoint_sync(self.current_checkpoint)
            print(f"Checkpoint saved: {self.current_job}")
            print(
                f"  Progress: {self.current_checkpoint.chunks_completed}/"
                f"{self.current_checkpoint.chunks_total}"
            )
            print(f"  Resume with: recovery.resume_job('{self.current_job}')")

        # Restore original handler and re-raise
        self.restore_signal_handlers()
        raise KeyboardInterrupt()

    def start_job(
        self,
        job_id: str,
        content_path: str,
        query: Optional[str],
        chunks_total: int,
    ) -> Checkpoint:
        """Start a new job with checkpointing."""
        checkpoint = Checkpoint(
            timestamp=time.time(),
            job_id=job_id,
            content_path=content_path,
            query=query,
            chunks_total=chunks_total,
            chunks_completed=0,
            findings=[],
            metadata={"started_at": datetime.now().isoformat(), "version": "1.0"},
            status="in_progress",
        )

        self.current_job = job_id
        self.current_checkpoint = checkpoint

        # Save initial checkpoint
        self._save_checkpoint_sync(checkpoint)

        print(f"Job started: {job_id}")
        print(f"  Checkpoints: every {self.checkpoint_every} chunks")

        return checkpoint

    def update_progress(
        self,
        chunks_completed: int,
        findings: Optional[List[Dict[str, Any]]] = None,
        metadata_updates: Optional[Dict[str, Any]] = None,
    ):
        """Update progress - saves checkpoint if needed."""
        if not self.current_checkpoint:
            return

        # Update checkpoint
        self.current_checkpoint.chunks_completed = chunks_completed
        if findings is not None:
            self.current_checkpoint.findings.extend(findings)
        if metadata_updates:
            self.current_checkpoint.metadata.update(metadata_updates)
        self.current_checkpoint.timestamp = time.time()

        # Save checkpoint if it's time
        if chunks_completed % self.checkpoint_every == 0:
            self._save_checkpoint_sync(self.current_checkpoint)
            progress_pct = (
                (chunks_completed / self.current_checkpoint.chunks_total * 100)
                if self.current_checkpoint.chunks_total > 0
                else 0
            )
            print(
                f"Checkpoint saved: {chunks_completed}/"
                f"{self.current_checkpoint.chunks_total} ({progress_pct:.0f}%)"
            )

    def complete_job(self, final_findings: List[Dict[str, Any]]):
        """Mark job as completed."""
        if not self.current_checkpoint:
            return

        self.current_checkpoint.status = "completed"
        self.current_checkpoint.chunks_completed = self.current_checkpoint.chunks_total
        self.current_checkpoint.findings = final_findings
        self.current_checkpoint.metadata["completed_at"] = datetime.now().isoformat()

        self._save_checkpoint_sync(self.current_checkpoint)
        print(f"Job completed: {self.current_job}")

    def fail_job(self, error: str):
        """Mark job as failed."""
        if not self.current_checkpoint:
            return

        self.current_checkpoint.status = "failed"
        self.current_checkpoint.metadata["error"] = error
        self.current_checkpoint.metadata["failed_at"] = datetime.now().isoformat()

        self._save_checkpoint_sync(self.current_checkpoint)
        print(f"Job failed: {self.current_job}")
        print(f"  Error: {error}")

    def resume_job(self, job_id: str) -> Optional[Checkpoint]:
        """Resume a job from its last checkpoint."""
        checkpoint = self._load_checkpoint(job_id)
        if not checkpoint:
            return None

        if checkpoint.status == "completed":
            print(f"Job {job_id} already completed")
            return checkpoint

        if checkpoint.status == "failed":
            print(f"Job {job_id} failed previously, reset and retry")
            checkpoint.status = "in_progress"
            checkpoint.metadata["retried_at"] = datetime.now().isoformat()

        # Set as current job
        self.current_job = job_id
        self.current_checkpoint = checkpoint

        print(f"Resumed job: {job_id}")
        print(f"  Progress: {checkpoint.chunks_completed}/{checkpoint.chunks_total}")
        print(f"  Findings so far: {len(checkpoint.findings)}")

        return checkpoint

    def list_checkpoints(self) -> List[Dict[str, Any]]:
        """List all available checkpoints."""
        checkpoints = []

        for checkpoint_file in self.checkpoint_dir.glob("*.json"):
            try:
                with checkpoint_file.open("r") as f:
                    data = json.load(f)
                    checkpoints.append(
                        {
                            "job_id": data.get("job_id"),
                            "status": data.get("status"),
                            "progress": f"{data.get('chunks_completed', 0)}/{data.get('chunks_total', 0)}",
                            "timestamp": data.get("timestamp"),
                            "path": str(checkpoint_file),
                        }
                    )
            except Exception:
                continue

        return sorted(checkpoints, key=lambda x: x.get("timestamp", 0), reverse=True)

    def cleanup_old_checkpoints(self, keep_last: int = 5):
        """Remove old checkpoints, keeping only the most recent."""
        checkpoints = list(self.checkpoint_dir.glob("*.json"))

        if len(checkpoints) <= keep_last:
            return

        # Sort by modification time (oldest first)
        checkpoints.sort(key=lambda p: p.stat().st_mtime)

        # Remove oldest
        to_remove = checkpoints[:-keep_last]
        for checkpoint_file in to_remove:
            try:
                checkpoint_file.unlink()
                print(f"Removed old checkpoint: {checkpoint_file.name}")
            except Exception:
                pass

    def _save_checkpoint_sync(self, checkpoint: Checkpoint):
        """Save checkpoint to disk synchronously."""
        checkpoint_file = self.checkpoint_dir / f"{checkpoint.job_id}.json"

        with checkpoint_file.open("w") as f:
            json.dump(asdict(checkpoint), f, indent=2)

    def _load_checkpoint(self, job_id: str) -> Optional[Checkpoint]:
        """Load a checkpoint from disk."""
        checkpoint_file = self.checkpoint_dir / f"{job_id}.json"

        if not checkpoint_file.exists():
            return None

        try:
            with checkpoint_file.open("r") as f:
                data = json.load(f)
                return Checkpoint(**data)
        except Exception as e:
            print(f"Error loading checkpoint: {e}")
            return None

    def get_recovery_summary(self) -> Dict[str, Any]:
        """Get summary of recovery system status."""
        checkpoints = self.list_checkpoints()

        in_progress = [c for c in checkpoints if c.get("status") == "in_progress"]
        completed = [c for c in checkpoints if c.get("status") == "completed"]
        failed = [c for c in checkpoints if c.get("status") == "failed"]

        return {
            "total_checkpoints": len(checkpoints),
            "in_progress_jobs": len(in_progress),
            "completed_jobs": len(completed),
            "failed_jobs": len(failed),
            "checkpoint_dir": str(self.checkpoint_dir),
            "recent_jobs": checkpoints[:5],
        }


# Convenience functions
def start_job(
    job_id: str,
    content_path: str,
    query: Optional[str],
    chunks_total: int,
    checkpoint_every: int = 10,
) -> Checkpoint:
    """Start a recoverable job.

    Args:
        job_id: Unique identifier for the job
        content_path: Path to content being analyzed
        query: Query being executed
        chunks_total: Total number of chunks to process
        checkpoint_every: Save checkpoint every N chunks

    Returns:
        Checkpoint object with initial state
    """
    recovery = RecoveryManager(checkpoint_every=checkpoint_every)
    recovery.setup_signal_handlers()
    return recovery.start_job(job_id, content_path, query, chunks_total)


def resume_job(job_id: str) -> Optional[Checkpoint]:
    """Resume a job from its last checkpoint.

    Args:
        job_id: Job identifier to resume

    Returns:
        Checkpoint with current state, or None if not found
    """
    recovery = RecoveryManager()
    return recovery.resume_job(job_id)
