"""Independent CRC oracle and actual C99 compilation of the Lateralus port."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("modbus_crc16_reference", ROOT / "examples/modbus_crc16.py")
REFERENCE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REFERENCE)


def normal_polynomial_crc(data: bytes) -> int:
    """MSB-first 0x8005 oracle, with reflected input/output, unlike the port."""
    state = 0xFFFF
    for byte in data:
        reflected = int(f"{byte:08b}"[::-1], 2)
        state ^= reflected << 8
        for _ in range(8):
            state = ((state << 1) ^ (0x8005 if state & 0x8000 else 0)) & 0xFFFF
    return int(f"{state:016b}"[::-1], 2)


class TestModbusCRC16Port(unittest.TestCase):
    def test_pinned_vectors(self):
        vectors = [
            (b"", 0xFFFF),
            (b"123456789", 0x4B37),
            (bytes.fromhex("02 07"), 0x1241),
            (bytes.fromhex("01 03 00 00 00 0A"), 0xCDC5),
            (bytes.fromhex("01 03 00 00 00 0A C5 CD"), 0),
        ]
        for data, expected in vectors:
            with self.subTest(data=data.hex()):
                state = 0xFFFF
                for byte in data:
                    state = REFERENCE.update_crc(state, byte)
                self.assertEqual(state, expected)
                self.assertEqual(normal_polynomial_crc(data), expected)

    def test_requests_against_independent_oracle(self):
        for address, start, count in [
            (1, 0, 1), (247, 0xFFFF, 1), (247, 0, 125), (17, 0x0123, 99),
        ]:
            with self.subTest(address=address, start=start, count=count):
                payload = bytes((address, 3, start >> 8, start & 255, count >> 8, count & 255))
                self.assertEqual(REFERENCE.request_crc(address, start, count),
                                 normal_polynomial_crc(payload))

    def test_native_c_output_matches_python_and_independent_oracle(self):
        cc = shutil.which(os.environ.get("CC", "cc"))
        if cc is None:
            self.skipTest("A C99 compiler is required to verify the native port")
        with tempfile.TemporaryDirectory(prefix="ltl-modbus-test-") as directory:
            c_file = Path(directory) / "modbus_crc16.c"
            binary = Path(directory) / "modbus_crc16"
            subprocess.run([
                sys.executable, "-m", "lateralus_lang", "c", "examples/modbus_crc16.ltl",
                "-o", str(c_file),
            ], cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
            subprocess.run([cc, "-O2", "-std=c99", "-Werror=return-type", str(c_file),
                            "-lm", "-o", str(binary)],
                           cwd=ROOT, check=True, capture_output=True, text=True, timeout=60)
            native = subprocess.check_output([str(binary)], cwd=ROOT, text=True, timeout=30)
        python = subprocess.check_output([sys.executable, "examples/modbus_crc16.py"],
                                         cwd=ROOT, text=True, timeout=30)
        independent_total = 0
        for i in range(REFERENCE.FRAMES):
            address, start, count = i % 247 + 1, i * 31 % 60_000, i % 125 + 1
            payload = bytes((address, 3, start >> 8, start & 255, count >> 8, count & 255))
            independent_total += normal_polynomial_crc(payload)
        self.assertEqual(native, python)
        self.assertEqual(native, f"19255\n4673\n52677\n{independent_total}\n")


if __name__ == "__main__":
    unittest.main()
