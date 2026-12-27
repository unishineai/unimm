"""Compare startup and uncompressed footprints in a single isolated Windows profile."""
import argparse
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import statistics
import subprocess as sp
import tempfile
import time

from smoke import isolated


def stopwatch(exe, args, options):
    start = time.perf_counter()
    out = sp.run([exe, *args], stdin=sp.DEVNULL, capture_output=True, check=True,
                 timeout=60, **options)
    elapsed = time.perf_counter() - start
    if not out.stdout:
        raise RuntimeError("No response")
    return round(elapsed * 1000, 2)


def first_page(exe, space, options):
    # Measure from process creation through a complete HTTP GET, without a browser.
    log = space.parent / "listen.txt"
    with log.open("wb") as stream:
        start = time.perf_counter()
        proc = sp.Popen([exe, "board", space, "--no-browser"], stdin=sp.DEVNULL,
                        stdout=stream, stderr=sp.STDOUT, **options)
        try:
            while True:
                if proc.poll() is not None or time.perf_counter() - start > 40:
                    raise RuntimeError("Board startup failed")
                port = re.search(rb"http://127\.0\.0\.1:(\d+)/", log.read_bytes())
                if port:
                    break
                time.sleep(0.004)
            conn = HTTPConnection("127.0.0.1", int(port[1]), timeout=15)
            try:
                conn.request("GET", "/")
                response = conn.getresponse()
                page = response.read()
                elapsed = time.perf_counter() - start
                if response.status != 200 or b"Inklint" not in page:
                    raise RuntimeError("Board returned invalid data")
                return round(elapsed * 1000, 2)
            finally:
                conn.close()
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)


def compare(builds, runs):
    results = {}
    for name, exe in builds:
        paths = [f for f in exe.parent.rglob("*") if f.is_file()]
        results[name] = dict(files=len(paths), bytes=sum(f.stat().st_size for f in paths),
                             exe_bytes=exe.stat().st_size,
                             exe_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                             help_ms=[], doctor_ms=[], first_page_ms=[])
    with tempfile.TemporaryDirectory(prefix="UniMM 计时 ") as folder:
        root = Path(folder)
        opts = isolated(root)
        space = root / "虚构 样例"
        sp.run([builds[0][1], "demo", space], check=True, capture_output=True,
               timeout=60, **opts)
        # One warm-up per candidate. Alternate ordering to reduce cache bias.
        for iteration in range(runs + 1):
            for name, exe in builds[::1 if iteration % 2 else -1]:
                help_time = stopwatch(exe, ["--help"], opts)
                doctor = stopwatch(exe, ["doctor", space], opts)
                page = first_page(exe, space, opts)
                if iteration:
                    results[name]["help_ms"].append(help_time)
                    results[name]["doctor_ms"].append(doctor)
                    results[name]["first_page_ms"].append(page)
    for row in results.values():
        row["median_ms"] = {key: round(statistics.median(value), 2)
                            for key, value in row.items() if key.endswith("_ms")}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pyinstaller", required=True, type=Path)
    parser.add_argument("--nuitka", required=True, type=Path)
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.runs < 1 or args.output.exists():
        parser.error("Specify a positive run count and a new file")
    choices = [(tool, getattr(args, tool).resolve(strict=True)) for tool in ("pyinstaller", "nuitka")]
    data = compare(choices, args.runs)
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for tool, row in data.items():
        print(tool, row["bytes"], row["exe_bytes"], row["median_ms"])
