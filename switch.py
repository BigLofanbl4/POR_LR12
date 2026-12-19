import json
import subprocess
import sys
import time
from http.client import HTTPException
from urllib.request import urlopen

URL = "http://127.0.0.1:8080/"
BLUE, GREEN = "blue v1", "green v2"


class DrillFailure(RuntimeError):
    pass


def get():
    try:
        with urlopen(URL, timeout=1) as r:
            if r.status == 200:
                return r.read().decode().strip()
    except (OSError, HTTPException, ValueError) as error:
        print("HTTP error:", error)
    return "ERROR"


def switch(color):
    target = GREEN if color == "green" else BLUE
    patch = {"spec": {"selector": {"color": color}}}
    cmd = ["kubectl", "patch", "service", "web",
           "--type=merge", "-p", json.dumps(patch)]
    before = get()
    print("Before:", before, "->", color, flush=True)
    if color == "green" and before != BLUE:
        raise RuntimeError("Expected Blue before switch")
    checks = errors = streak = 0
    start = time.monotonic()
    process = subprocess.Popen(cmd)
    try:
        while time.monotonic() - start < 30:
            value = get()
            elapsed = time.monotonic() - start
            checks += 1
            errors += value not in (BLUE, GREEN)
            print(f"{elapsed:.3f}s GET / -> {value}")
            if process.poll() not in (None, 0):
                raise RuntimeError("kubectl patch failed")
            if value == target:
                if not streak:
                    first = elapsed
                streak += 1
            else:
                streak = 0
            if streak >= 10 and process.returncode == 0:
                print(f"time_ms={first*1000:.0f} checks={checks} errors={errors}")
                if errors:
                    raise RuntimeError("HTTP failures during switch")
                return
            time.sleep(0.1)
        raise RuntimeError("Switch timed out")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def smoke(drill=False):
    for _ in range(5):
        value = get()
        print("GET / ->", value)
        if value != GREEN:
            raise RuntimeError("Green smoke failed")
        time.sleep(0.1)
    if drill:
        raise DrillFailure("Simulated smoke failure")
    print("Smoke test passed")


def main(mode):
    if mode == "ready":
        for _ in range(30):
            if get() == BLUE:
                print("GET / ->", BLUE)
                return
            time.sleep(1)
        raise RuntimeError("Blue unavailable")
    if mode == "blue":
        return switch("blue")
    try:
        if mode == "green":
            return switch("green")
        smoke(mode == "drill")
    except RuntimeError as error:
        print(error, "-> Automatic rollback")
        switch("blue")
        print("Rollback verified:", BLUE)
        if not isinstance(error, DrillFailure):
            raise


if __name__ == "__main__":
    main(sys.argv[1])
