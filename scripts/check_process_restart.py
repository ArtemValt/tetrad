"""Exercise persistence across two real server processes on a temporary DB."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from uuid import uuid4
from contextlib import contextmanager
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner.db import migrate, seed


def read_json(url, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(url, data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=2) as response:
        return json.load(response)


@contextmanager
def server(database, port):
    environment = dict(os.environ, PLANNER_DATABASE=str(database))
    process = subprocess.Popen(
        [sys.executable, "-m", "planner", "run", "--port", str(port)],
        cwd=ROOT, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for attempt in range(50):
            if process.poll() is not None:
                raise RuntimeError("The verification server exited before startup")
            try:
                read_json(f"http://127.0.0.1:{port}/api/courses")
                break
            except URLError:
                time.sleep(0.1)
        else:
            raise RuntimeError("The verification server did not start")
        yield process.pid
    finally:
        process.terminate()
        process.wait(timeout=5)


def main():
    with tempfile.TemporaryDirectory() as directory:
        database = Path(directory) / "restart.sqlite3"
        migrate(database)
        seed(database)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        with server(database, port) as first_pid:
            before = read_json(base + "/api/tasks", {
                "request_id": str(uuid4()), "title": "Пережить перезапуск backend", "course_id": 1,
            })["task"]
        with server(database, port) as second_pid:
            after = read_json(base + f"/api/tasks/{before['id']}")["task"]
        assert before == after
        assert first_pid != second_pid
        print(json.dumps({
            "first_pid": first_pid, "second_pid": second_pid,
            "before": before, "after": after, "preserved": True,
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
