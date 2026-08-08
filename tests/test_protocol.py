from datetime import datetime, timezone

import pytest

from govee_h5105.protocol import build_frame, build_range_payload, decode_history_packet


def pack_sample(temperature_c: float, humidity_rh: float) -> bytes:
    magnitude = round(abs(temperature_c) * 10) * 1000 + round(humidity_rh * 10)
    if temperature_c < 0:
        magnitude |= 0x800000
    return magnitude.to_bytes(3, "big")


def test_prepare_frame() -> None:
    assert build_frame(2).hex() == "3302000000000000000000000000000000000031"


def test_one_hour_range_frame() -> None:
    payload = build_range_payload(60, 0)
    assert build_frame(1, payload).hex() == "3301003c0000010000000000000000000000000f"


def test_invalid_range() -> None:
    with pytest.raises(ValueError):
        build_range_payload(10, 20)


def test_decode_six_samples() -> None:
    packet = b"\x00\x3c" + b"".join(
        pack_sample(24.3, humidity) for humidity in (54.2, 54.1, 54.0, 53.9, 53.8, 53.7)
    )
    readings = decode_history_packet(packet, reference_minute=1_000_000)
    assert len(readings) == 6
    assert readings[0].timestamp == datetime.fromtimestamp((1_000_000 - 60) * 60, tz=timezone.utc)
    assert readings[0].temperature_c == 24.3
    assert readings[0].humidity_rh == 54.2
    assert readings[-1].humidity_rh == 53.7


def test_decode_negative_and_missing_sample() -> None:
    packet = b"\x00\x06" + pack_sample(-5.2, 61.3) + b"\xff\xff\xff" * 5
    readings = decode_history_packet(packet, reference_minute=1_000_000)
    assert len(readings) == 1
    assert readings[0].temperature_c == -5.2
    assert readings[0].humidity_rh == 61.3
