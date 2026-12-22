import pytest

from optistore.units import human_size


@pytest.mark.parametrize(
    ("size_bytes", "expected"),
    [
        (0, "0 B"),
        (1023, "1023 B"),
        (1024, "1.0 KiB"),
        (1536, "1.5 KiB"),
        (5 * 1024**2, "5.0 MiB"),
        (3 * 1024**4, "3.0 TiB"),
        (1024**2 - 1, "1.0 MiB"),
        (5000 * 1024**5, "5000.0 PiB"),
    ],
)
def test_human_size(size_bytes, expected):
    assert human_size(size_bytes) == expected


def test_human_size_refuses_negative_sizes():
    with pytest.raises(ValueError):
        human_size(-1)
