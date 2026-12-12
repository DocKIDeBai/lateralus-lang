"""CRC-16/MODBUS: a small, deterministic Python reference for a native port.
Only synthetic requests are generated; no serial device or network is used.
"""

FRAMES = 25_000


def update_crc(state: int, byte: int) -> int:
    """Consume one byte, using the reflected polynomial 0xA001."""
    state ^= byte
    for _ in range(8):
        if state & 1:
            state = (state >> 1) ^ 0xA001
        else:
            state >>= 1
    return state


def request_crc(address: int, start: int, count: int) -> int:
    """Checksum a six-byte function-03 request with valid field values."""
    state = 0xFFFF
    payload = (address, 3, start >> 8, start & 255, count >> 8, count & 255)
    for byte in payload:
        state = update_crc(state, byte)
    return state


def batch_checksum(frames: int) -> int:
    """Sum checksums of varying requests so every computed result is used."""
    total = 0
    for i in range(frames):
        address = i % 247 + 1
        start = i * 31 % 60_000
        count = i % 125 + 1
        total += request_crc(address, start, count)
    return total


def main() -> None:
    state = 0xFFFF
    for byte in b"123456789":
        state = update_crc(state, byte)
    print(state)
    print(update_crc(update_crc(0xFFFF, 2), 7))
    print(request_crc(1, 0, 10))
    print(batch_checksum(FRAMES))


if __name__ == "__main__":
    main()
