# CRC-16/MODBUS: Python to native Lateralus

This original, small Python program and its Lateralus port calculate checksums
for synthetic function-03 requests. They do not connect to a serial device or
send network traffic. This is an algorithm and compiler example, not a Modbus
driver or a full protocol validator.

The checksum uses an initial value of `0xFFFF`, the reflected polynomial
`0xA001`, and no final XOR. On the RTU wire the low checksum byte comes first.
The official [Modbus serial-line guide, Appendix B](https://www.modbus.org/docs/Modbus_over_serial_line_V1.pdf)
describes the algorithm and the `02 07` example (`0x1241`, wire bytes `41 12`).

## Run from the repository root

```sh
python examples/modbus_crc16.py
python -m lateralus_lang c examples/modbus_crc16.ltl -o /tmp/modbus_crc16.c
cc -O2 -std=c99 /tmp/modbus_crc16.c -lm -o /tmp/modbus_crc16
/tmp/modbus_crc16
```

Both programs print exactly:

```text
19255
4673
52677
820747174
```

The first three lines are the checksums of ASCII `123456789`, bytes `02 07`,
and request `01 03 00 00 00 0A`. The fourth sums the checksums of 25,000
varying six-byte requests. Every result contributes to the total. The total
fits comfortably in signed 64-bit arithmetic.

`request_crc` expects valid integer fields (address 1-247, start 0-65535,
count 1-125, with the last requested register still in range). It deliberately
does not validate protocol fields. The fixed workload stays within those
bounds. A real RTU implementation must also handle framing, lengths, device
exceptions, timing, and transport errors.

## Validate

```sh
python tests/test_modbus_crc16_port.py -v
```

No third-party test package is required. There are three test methods:

- Five pinned vectors, including an empty payload and a complete frame with
  its low-byte-first CRC appended (residue zero).
- Four boundary/example requests checked with an independent MSB-first
  `0x8005` oracle that reflects input and output.
- A real Lateralus-to-C99 build, execution of the native binary, byte-for-byte
  comparison with Python, and a second calculation of the full batch total
  using the independent oracle.

The native test checks the generated C with `-Werror=return-type` and skips
when a C compiler is absent. With Python 3.12.16 and GCC 14.2.0, all 2,065
tests passed, including the native test. To run the suite with pytest
installed, run `PYTHONPATH="$PWD" python -m pytest tests -q` from the repository root.

The port annotates bitwise intermediates as `int` before constructing the
payload array. On source revision `ac306684c57c5d7fbd06183fcc73c171c25479d8`,
the C emitter otherwise infers boxed values for those expressions. No compiler
or runtime code is modified.

## Reproduce the measurement

```sh
python benchmarks/run_modbus_crc16.py
```

The runner checks equal output before timing and after every run. It records
one warm-up and seven samples per program, alternating which program runs
first. It measures full process wall time, including process startup, excluding
compilation. Both programs execute the same 25,000-request workload with the
same polynomial and bit-at-a-time algorithm; neither uses a lookup table or
external CRC library.

Recorded here: Python 3.12.16, Debian GCC 14.2.0, `-O2 -std=c99`.
Median Python process time: 0.095675 s. Median native process time:
0.002292 s. Ratio: 41.75x on this machine and workload. This is a local
measurement, not a general language performance claim or a hardware/serial
throughput measurement. Raw samples are in
`benchmarks/results/modbus_crc16_results.json`.

## Contribution status

The Python reference, Lateralus port, correctness tests, documentation, and
benchmark runner are included together in this branch. Source is proposed
under the repository's MIT license. Upstream acceptance, bounty eligibility,
and payment remain unconfirmed.
