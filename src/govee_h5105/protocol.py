from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol

from bleak import BleakClient, BleakScanner

SERVICE_UUID = "494e5445-4c4c-495f-524f-434b535f4857"
COMMAND_UUID = "494e5445-4c4c-495f-524f-434b535f2012"
DATA_UUID = "494e5445-4c4c-495f-524f-434b535f2013"


class BleDevice(Protocol):
    address: str
    name: str | None


@dataclass(frozen=True, slots=True)
class Reading:
    timestamp: datetime
    temperature_c: float
    humidity_rh: float


def build_frame(command: int, payload: bytes = b"") -> bytes:
    if not 0 <= command <= 0xFF:
        raise ValueError("command must fit in one byte")
    if len(payload) > 17:
        raise ValueError("payload must not exceed 17 bytes")
    packet = bytearray(20)
    packet[0] = 0x33
    packet[1] = command
    packet[2 : 2 + len(payload)] = payload
    checksum = 0
    for value in packet[:19]:
        checksum ^= value
    packet[19] = checksum
    return bytes(packet)


def build_range_payload(start_offset: int, end_offset: int, final: bool = True) -> bytes:
    if not 0 <= end_offset <= start_offset <= 0xFFFF:
        raise ValueError("offsets must satisfy 0 <= end <= start <= 65535")
    return (
        start_offset.to_bytes(2, "big")
        + end_offset.to_bytes(2, "big")
        + bytes([1 if final else 0])
    )


def decode_history_packet(packet: bytes, reference_minute: int) -> list[Reading]:
    if len(packet) != 20:
        raise ValueError("history packets must contain exactly 20 bytes")
    first_offset = int.from_bytes(packet[:2], "big")
    readings = []
    for index in range(6):
        sample = packet[2 + index * 3 : 5 + index * 3]
        if sample == b"\xff\xff\xff":
            continue
        packed = int.from_bytes(sample, "big")
        negative = bool(packed & 0x800000)
        magnitude = packed & 0x7FFFFF
        temperature = (magnitude // 1000) / 10
        if negative:
            temperature = -temperature
        humidity = (magnitude % 1000) / 10
        if not (-40 <= temperature <= 80 and 0 <= humidity <= 100):
            continue
        timestamp = datetime.fromtimestamp(
            (reference_minute - first_offset + index) * 60,
            tz=timezone.utc,
        )
        readings.append(Reading(timestamp, temperature, humidity))
    return readings


async def discover(timeout: float = 30) -> list[BleDevice]:
    devices = await BleakScanner.discover(timeout=timeout, scanning_mode="active")
    return [device for device in devices if device.name and device.name.startswith("GVH5105_")]


async def fetch_history(
    device: BleDevice | str,
    *,
    start_offset: int,
    end_offset: int = 0,
    timeout: float = 90,
) -> list[Reading]:
    payload = build_range_payload(start_offset, end_offset, final=True)
    data_packets: list[bytes] = []
    finished = asyncio.Event()
    reference_minute = int(time.time() // 60)

    def on_status(_characteristic, value: bytearray) -> None:
        packet = bytes(value)
        if len(packet) >= 2 and packet[0] == 0xEE and packet[1] == 0x01:
            finished.set()

    def on_data(_characteristic, value: bytearray) -> None:
        packet = bytes(value)
        if len(packet) == 20:
            data_packets.append(packet)

    async with BleakClient(device, timeout=30) as client:
        await client.start_notify(COMMAND_UUID, on_status)
        await client.start_notify(DATA_UUID, on_data)
        await client.write_gatt_char(COMMAND_UUID, build_frame(0x02), response=True)
        await asyncio.sleep(0.5)
        await client.write_gatt_char(COMMAND_UUID, build_frame(0x01, payload), response=True)
        await asyncio.wait_for(finished.wait(), timeout=timeout)
        await asyncio.sleep(0.25)

    readings = []
    for packet in data_packets:
        readings.extend(decode_history_packet(packet, reference_minute))
    unique = {reading.timestamp: reading for reading in readings}
    return [unique[timestamp] for timestamp in sorted(unique)]
