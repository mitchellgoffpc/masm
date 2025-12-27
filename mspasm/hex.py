def _checksum(record_bytes: list[int]) -> int:
    """
    Calculate the Intel HEX checksum for a single record.

    The checksum is the two's complement of the sum of all bytes in the record
    (excluding the leading colon and the checksum itself).
    """
    total = sum(record_bytes) & 0xFF
    return (-total) & 0xFF


def _word_bytes(words: list[int]) -> list[int]:
    """
    Expand a list of 16-bit words into little-endian byte values.
    """
    bytes_out: list[int] = []
    for word in words:
        bytes_out.extend([word & 0xFF, (word >> 8) & 0xFF])
    return bytes_out


def format_intel_hex(words: list[int], start_address: int = 0, bytes_per_record: int = 16) -> str:
    """
    Format assembled words into Intel HEX records.

    Records are emitted as data records of up to ``bytes_per_record`` bytes,
    starting at ``start_address``. Words are split little-endian to align with
    MSP430 expectations. An end-of-file record terminates the output.
    """
    if bytes_per_record <= 0:
        raise ValueError("bytes_per_record must be positive")

    data_bytes = _word_bytes(words)
    records: list[str] = []
    offset = 0

    while offset < len(data_bytes):
        chunk = data_bytes[offset : offset + bytes_per_record]
        addr = start_address + offset
        count = len(chunk)
        record = [count, (addr >> 8) & 0xFF, addr & 0xFF, 0x00, *chunk]
        checksum = _checksum(record)
        records.append(":" + "".join(f"{byte:02X}" for byte in [*record, checksum]))
        offset += count

    records.append(":00000001FF")  # End-of-file record
    return "\n".join(records)
