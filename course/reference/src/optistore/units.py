"""Turn byte counts into text that people can read."""

UNITS = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")


def human_size(size_bytes: int) -> str:
    """Return a size such as ``"1.5 MiB"``. One KiB is 1024 bytes."""
    if size_bytes < 0:
        raise ValueError(f"a size cannot be negative: {size_bytes}")

    size = float(size_bytes)
    unit_index = 0
    while round(size, 1) >= 1024 and unit_index < len(UNITS) - 1:
        size /= 1024
        unit_index += 1

    if unit_index == 0:
        return f"{size_bytes} B"
    return f"{size:.1f} {UNITS[unit_index]}"
