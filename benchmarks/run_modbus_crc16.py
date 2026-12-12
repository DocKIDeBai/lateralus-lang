"""Check equal output, then time full Python/native processes in alternating order."""

import json
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    cc = shutil.which("cc")
    if cc is None:
        raise SystemExit("A C99 compiler is required")
    with tempfile.TemporaryDirectory(prefix="ltl-modbus-") as directory:
        c_file = Path(directory) / "port.c"
        binary = Path(directory) / "port"
        subprocess.run([
            sys.executable, "-m", "lateralus_lang", "c", "examples/modbus_crc16.ltl",
            "-o", str(c_file),
        ], cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
        flags = ["-O2", "-std=c99"]
        subprocess.run([cc, *flags, str(c_file), "-lm", "-o", str(binary)],
                       check=True, capture_output=True, text=True, timeout=60)
        commands = {
            "python": [sys.executable, "examples/modbus_crc16.py"],
            "native": [str(binary)],
        }
        expected = subprocess.check_output(commands["python"], cwd=ROOT, timeout=30)
        if subprocess.check_output(commands["native"], cwd=ROOT, timeout=30) != expected:
            raise SystemExit("Output mismatch: refusing to time different computations")
        samples = {"python": [], "native": []}
        for run in range(7):
            order = ("python", "native") if run % 2 == 0 else ("native", "python")
            for name in order:
                started = time.perf_counter()
                output = subprocess.check_output(commands[name], cwd=ROOT, timeout=30)
                elapsed = time.perf_counter() - started
                if output != expected:
                    raise SystemExit("Output changed during timing")
                samples[name].append(elapsed)
        medians = {name: statistics.median(values) for name, values in samples.items()}
        report = {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "compiler": subprocess.check_output([cc, "--version"], text=True).splitlines()[0],
            "flags": flags,
            "frames_per_process": 25000,
            "measurement": "full process wall time; compilation excluded; 1 warm-up, 7 samples",
            "stdout": expected.decode(),
            "samples_seconds": samples,
            "median_seconds": medians,
            "median_speedup": medians["python"] / medians["native"],
        }
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
