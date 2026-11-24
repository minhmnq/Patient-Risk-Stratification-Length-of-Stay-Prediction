"""Run experiment jobs sequentially, record status and bound worker resources."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from patient_risk.io import write_json


@contextmanager
def queue_lock(root):
    folder = root / "artifacts/pretrained"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "queue.lock").open("a+b") as handle:
        if handle.seek(0, 2) == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another pretrained queue is running in this workspace; follow queue.json instead of starting a duplicate.") from error
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def record_worker_failure(root, log_file, reason):
    text = log_file.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"^Pretrained experiment ([a-f0-9]{12}):", text, flags=re.MULTILINE)
    if not matches:
        return
    status_file = root / "reports/extensions/pretrained" / matches[-1] / "status.json"
    if status_file.is_file():
        status = json.loads(status_file.read_text(encoding="utf-8"))
        if status.get("state") == "running":
            write_json(status_file, {"state": "failed", "stop_reason": reason,
                                    "test_evaluated": False, "resume_from_verified_batches": True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", action="append", required=True)
    parser.add_argument("--timeout-minutes", type=float, default=180)
    parser.add_argument("--max-rss-gib", type=float, default=2.5)
    args = parser.parse_args()
    artifacts = ROOT / "artifacts/pretrained"
    artifacts.mkdir(parents=True, exist_ok=True)
    state_file = artifacts / "queue.json"
    state = {"state": "running", "queue_pid": os.getpid(), "jobs": [], "started_utc": time.time()}
    python = ROOT / ".venv-pretrained/Scripts/python.exe"
    for config_name in args.config:
        config = (ROOT / config_name).resolve()
        config.relative_to(ROOT)
        if not config.is_file():
            raise FileNotFoundError(config)
        log_file = artifacts / (config.stem + ".log")
        job = {"config": str(config.relative_to(ROOT).as_posix()), "state": "running", "log": str(log_file.relative_to(ROOT).as_posix())}
        state["jobs"].append(job)
        with log_file.open("a", encoding="utf-8") as log:
            worker = subprocess.Popen([str(python), "-X", "utf8", "-u", "-m", "patient_risk.experiments.pretrained", "--config", str(config)],
                cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if os.name == "nt":
                try:
                    psutil.Process(worker.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            job.update(pid=worker.pid, started_utc=time.time())
            write_json(state_file, state)
            reason = None
            peak = 0
            while worker.poll() is None:
                try:
                    process = psutil.Process(worker.pid)
                    rss = process.memory_info().rss + sum(child.memory_info().rss for child in process.children(recursive=True) if child.is_running())
                    peak = max(peak, rss)
                    if rss > args.max_rss_gib * 2**30:
                        reason = "memory_limit"
                    if time.time()-job["started_utc"] > args.timeout_minutes*60:
                        reason = "time_limit"
                    if reason:
                        for child in process.children(recursive=True):
                            child.terminate()
                        worker.terminate()
                        worker.wait(timeout=20)
                        break
                except psutil.NoSuchProcess:
                    pass
                time.sleep(3)
            job.update(state="complete" if worker.wait() == 0 else "failed", exit_code=worker.returncode,
                       stop_reason=reason, peak_rss_mib=round(peak/2**20, 1), finished_utc=time.time())
            log.flush()
            if job["state"] == "failed":
                record_worker_failure(ROOT, log_file, reason or f"exit_code_{worker.returncode}")
            write_json(state_file, state)
    state["state"] = "complete" if all(job["state"] == "complete" for job in state["jobs"]) else "finished_with_errors"
    write_json(state_file, state)
    print(json.dumps(state, ensure_ascii=False), flush=True)
    return 0 if state["state"] == "complete" else 1


if __name__ == "__main__":
    with queue_lock(ROOT):
        raise SystemExit(main())
