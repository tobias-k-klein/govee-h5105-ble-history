from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys

from .protocol import discover, fetch_history


async def scan_command(args) -> int:
    sensors = await discover(args.timeout)
    for sensor in sensors:
        print(f"{sensor.address}\t{sensor.name}")
    return 0 if sensors else 1


async def fetch_command(args) -> int:
    target = args.address
    if not target:
        sensors = await discover(args.scan_timeout)
        suffix = args.name_suffix.upper()
        target = next(
            (sensor for sensor in sensors if sensor.name and sensor.name.upper().endswith(suffix)),
            None,
        )
        if target is None:
            print(f"No GVH5105 advertisement ending in {suffix!r} was found", file=sys.stderr)
            return 1
    readings = await fetch_history(
        target,
        start_offset=args.minutes,
        end_offset=0,
        timeout=args.timeout,
    )
    rows = [
        {
            "timestamp": reading.timestamp.isoformat(),
            "temperature_c": reading.temperature_c,
            "humidity_rh": reading.humidity_rh,
        }
        for reading in readings
    ]
    if args.format == "json":
        print(json.dumps(rows, indent=2))
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=["timestamp", "temperature_c", "humidity_rh"])
        writer.writeheader()
        writer.writerows(rows)
    return 0


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Read Govee H5105 history over local BLE")
    commands = result.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan", help="discover nearby H5105 sensors")
    scan.add_argument("--timeout", type=float, default=30)
    scan.set_defaults(handler=scan_command)
    fetch = commands.add_parser("fetch", help="download stored readings")
    target = fetch.add_mutually_exclusive_group(required=True)
    target.add_argument("--address", help="BLE address")
    target.add_argument("--name-suffix", help="four-character advertised-name suffix")
    fetch.add_argument("--minutes", type=int, default=60)
    fetch.add_argument("--format", choices=("json", "csv"), default="json")
    fetch.add_argument("--scan-timeout", type=float, default=60)
    fetch.add_argument("--timeout", type=float, default=90)
    fetch.set_defaults(handler=fetch_command)
    return result


def main() -> None:
    args = parser().parse_args()
    if getattr(args, "minutes", 1) < 1 or getattr(args, "minutes", 1) > 65535:
        raise SystemExit("--minutes must be between 1 and 65535")
    raise SystemExit(asyncio.run(args.handler(args)))
