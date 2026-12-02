"""
VideoForge Blender Renderer Adapter - Process Management

Manages Blender background processes for rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any
from pathlib import Path
import subprocess
import threading
import time
import signal
import os
import json
import shlex
import queue
import atexit

from .version import BlenderExecutable, BlenderDetector


@dataclass
class BlenderProcessConfig:
    """Configuration for Blender process."""
    blender_executable: BlenderExecutable
    script_path: Path
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    working_dir: Optional[Path] = None
    timeout: float = 3600.0  # 1 hour default
    capture_output: bool = True


@dataclass
class ProcessResult:
    """Result of Blender process execution."""
    returncode: int
    stdout: str = ""
    stderr: str = ""
    duration: float = 0.0
    timed_out: bool = False
    crashed: bool = False


class BlenderProcess:
    """Manages a single Blender background process."""

    def __init__(self, config: BlenderProcessConfig):
        self.config = config
        self.process: Optional[subprocess.Popen] = None
        self._stdout_queue: queue.Queue = queue.Queue()
        self._stderr_queue: queue.Queue = queue.Queue()
        self._stdout_thread: Optional[threading.Thread] = None
        self._stderr_thread: Optional[threading.Thread] = None
        self._result: Optional[ProcessResult] = None
        self._start_time: float = 0
        self._cancelled: bool = False

    def start(self) -> None:
        """Start the Blender process."""
        cmd = self._build_command()
        env = os.environ.copy()
        env.update(self.config.env)

        # Ensure working directory exists
        work_dir = self.config.working_dir or Path.cwd()
        work_dir.mkdir(parents=True, exist_ok=True)

        self._start_time = time.time()
        self._cancelled = False

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE if self.config.capture_output else None,
                stderr=subprocess.PIPE if self.config.capture_output else None,
                stdin=subprocess.DEVNULL,
                env=env,
                cwd=str(work_dir),
                text=True,
                bufsize=1,  # Line buffered
            )

            # Start output capture threads
            if self.config.capture_output:
                self._stdout_thread = threading.Thread(
                    target=self._read_stream, args=(self.process.stdout, self._stdout_queue), daemon=True
                )
                self._stderr_thread = threading.Thread(
                    target=self._read_stream, args=(self.process.stderr, self._stderr_queue), daemon=True
                )
                self._stdout_thread.start()
                self._stderr_thread.start()

        except Exception as e:
            self._result = ProcessResult(
                returncode=-1,
                stderr=str(e),
                duration=time.time() - self._start_time,
                crashed=True,
            )
            raise

    def _build_command(self) -> List[str]:
        """Build command line for Blender."""
        cmd = [
            str(self.config.blender_executable.path),
            "-b",  # Background mode
            "-P", str(self.config.script_path),  # Python script
        ]
        cmd.extend(self.config.args)
        return cmd

    def _read_stream(self, stream, q: queue.Queue) -> None:
        """Read stream into queue."""
        try:
            for line in iter(stream.readline, ''):
                q.put(line)
        except Exception:
            pass

    def wait(self, timeout: Optional[float] = None) -> ProcessResult:
        """Wait for process to complete."""
        if not self.process:
            return ProcessResult(returncode=-1, stderr="Process not started", crashed=True)

        timeout = timeout or self.config.timeout
        start_wait = time.time()

        try:
            returncode = self.process.wait(timeout=timeout)
            duration = time.time() - self._start_time

            # Collect remaining output
            stdout_lines = []
            stderr_lines = []
            while not self._stdout_queue.empty():
                stdout_lines.append(self._stdout_queue.get_nowait())
            while not self._stderr_queue.empty():
                stderr_lines.append(self._stderr_queue.get_nowait())

            self._result = ProcessResult(
                returncode=returncode,
                stdout="".join(stdout_lines),
                stderr="".join(stderr_lines),
                duration=duration,
                crashed=(returncode != 0 and returncode != -signal.SIGTERM),
            )
            return self._result

        except subprocess.TimeoutExpired:
            self.cancel()
            duration = time.time() - self._start_time
            self._result = ProcessResult(
                returncode=-1,
                stdout="".join(list(self._stdout_queue.queue)),
                stderr="".join(list(self._stderr_queue.queue)),
                duration=duration,
                timed_out=True,
            )
            return self._result

    def cancel(self) -> bool:
        """Cancel the process."""
        if self.process and self.process.poll() is None:
            self._cancelled = True
            try:
                # Try graceful termination first
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # Force kill
                    self.process.kill()
                    self.process.wait(timeout=2)
                return True
            except Exception:
                return False
        return False

    def is_running(self) -> bool:
        """Check if process is still running."""
        return self.process is not None and self.process.poll() is None

    def get_pid(self) -> Optional[int]:
        """Get process PID."""
        return self.process.pid if self.process else None

    def get_output(self) -> Tuple[str, str]:
        """Get captured stdout and stderr."""
        stdout = []
        stderr = []
        while not self._stdout_queue.empty():
            stdout.append(self._stdout_queue.get_nowait())
        while not self._stderr_queue.empty():
            stderr.append(self._stderr_queue.get_nowait())
        return "".join(stdout), "".join(stderr)

    def get_result(self) -> Optional[ProcessResult]:
        """Get process result."""
        return self._result


class BlenderProcessManager:
    """Manages multiple Blender processes."""

    def __init__(self, max_concurrent: int = 1):
        self.max_concurrent = max_concurrent
        self._active_processes: Dict[str, BlenderProcess] = {}
        self._process_lock = threading.Lock()
        self._completed: Dict[str, ProcessResult] = {}
        atexit.register(self.cleanup_all)

    def start_render(self, job_id: str, config: BlenderProcessConfig) -> BlenderProcess:
        """Start a render job."""
        with self._process_lock:
            if len(self._active_processes) >= self.max_concurrent:
                raise RuntimeError(f"Max concurrent processes ({self.max_concurrent}) reached")

            process = BlenderProcess(config)
            process.start()
            self._active_processes[job_id] = process
            return process

    def wait_for_job(self, job_id: str, timeout: Optional[float] = None) -> ProcessResult:
        """Wait for a specific job to complete."""
        process = self._active_processes.get(job_id)
        if not process:
            if job_id in self._completed:
                return self._completed[job_id]
            raise KeyError(f"Job {job_id} not found")

        result = process.wait(timeout)

        with self._process_lock:
            self._active_processes.pop(job_id, None)
            self._completed[job_id] = result

        return result

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a running job."""
        with self._process_lock:
            process = self._active_processes.get(job_id)
            if process:
                result = process.cancel()
                if result:
                    self._active_processes.pop(job_id, None)
                return result
            return False

    def get_job_status(self, job_id: str) -> str:
        """Get job status."""
        with self._process_lock:
            if job_id in self._active_processes:
                process = self._active_processes[job_id]
                if process.is_running():
                    return "running"
                else:
                    return "completed"
            if job_id in self._completed:
                result = self._completed[job_id]
                if result.timed_out:
                    return "timeout"
                if result.crashed:
                    return "crashed"
                return "success"
        return "unknown"

    def get_active_jobs(self) -> List[str]:
        """Get list of active job IDs."""
        with self._process_lock:
            return list(self._active_processes.keys())

    def wait_all(self, timeout: Optional[float] = None) -> Dict[str, ProcessResult]:
        """Wait for all active jobs."""
        results = {}
        for job_id in list(self._active_processes.keys()):
            try:
                results[job_id] = self.wait_for_job(job_id, timeout)
            except Exception as e:
                results[job_id] = ProcessResult(
                    returncode=-1,
                    stderr=str(e),
                    crashed=True,
                )
        return results

    def cleanup_all(self) -> None:
        """Cancel all running processes."""
        with self._process_lock:
            for job_id, process in self._active_processes.items():
                try:
                    process.cancel()
                except Exception:
                    pass
            self._active_processes.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get manager statistics."""
        with self._process_lock:
            return {
                "active_jobs": len(self._active_processes),
                "completed_jobs": len(self._completed),
                "max_concurrent": self.max_concurrent,
            }


def run_blender_script(
    blender_exe: BlenderExecutable,
    script_path: Path,
    args: List[str] = None,
    working_dir: Path = None,
    timeout: float = 3600,
    env: Dict[str, str] = None,
) -> ProcessResult:
    """Convenience function to run a Blender script."""
    config = BlenderProcessConfig(
        blender_executable=blender_exe,
        script_path=script_path,
        args=args or [],
        working_dir=working_dir,
        timeout=timeout,
        env=env or {},
    )
    process = BlenderProcess(config)
    process.start()
    return process.wait(timeout)


__all__ = [
    "BlenderProcessConfig",
    "ProcessResult",
    "BlenderProcess",
    "BlenderProcessManager",
    "run_blender_script",
]