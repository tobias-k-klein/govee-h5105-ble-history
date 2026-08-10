# Govee H5105 BLE history

An 100% vibe coded, independent Python implementation of the local Bluetooth Low Energy history
protocol used by the Govee H5105 thermometer/hygrometer.

It downloads timestamped temperature and humidity readings directly from the
sensor. No Govee account, cloud API, Android app, or pairing is required.

## Status

Experimental. The protocol and decoder have been tested against two H5105
units. Please report firmware versions and packet captures from other units.

## Install

```bash
python -m pip install .
```

For development:

```bash
python -m pip install -e ".[test]"
pytest
```

## Usage

Scan for H5105 sensors:

```bash
govee-h5105 scan
```

Fetch the newest hour from a named sensor:

```bash
govee-h5105 fetch --name-suffix 2A09 --minutes 60
```

Fetch one day using a BLE address:

```bash
govee-h5105 fetch --address CE:39:33:30:2A:09 --minutes 1440 --format csv
```

BLE privacy addresses can change. Selecting by the four-character suffix in
the advertised name (`GVH5105_2A09`) is often more convenient.

## Library

```python
import asyncio
from govee_h5105 import discover, fetch_history

async def main():
    sensors = await discover()
    readings = await fetch_history(sensors[0], start_offset=60, end_offset=0)
    for reading in readings:
        print(reading.timestamp, reading.temperature_c, reading.humidity_rh)

asyncio.run(main())
```

See [PROTOCOL.md](PROTOCOL.md) for the wire format.

## Legal and safety

This project is an independent interoperability implementation. It is not
affiliated with or endorsed by Govee. It contains no vendor source code,
credentials, cryptographic keys, or cloud API material. History reads do not
erase records or change sensor settings.

## License

MIT
