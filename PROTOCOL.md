# Govee H5105 BLE history protocol

This document describes an independently observed protocol for downloading
stored temperature and humidity measurements from a Govee H5105 over BLE.

All UUIDs are represented in standard lowercase form in code. Their ASCII-like
layout is intentional.

## GATT service

| Role | UUID |
|---|---|
| Service | `494e5445-4c4c-495f-524f-434b535f4857` |
| Command and status | `494e5445-4c4c-495f-524f-434b535f2012` |
| History data | `494e5445-4c4c-495f-524f-434b535f2013` |

Enable notifications on both characteristics ending in `2012` and `2013`.
Commands are written to `2012` with a GATT write-with-response operation.

## Command frame

Commands are exactly 20 bytes:

| Offset | Size | Meaning |
|---:|---:|---|
| 0 | 1 | Protocol type: `0x33` |
| 1 | 1 | Command |
| 2 | 17 | Payload followed by zero padding |
| 19 | 1 | XOR of bytes 0 through 18 |

### Prepare history transfer

Command `0x02` with an empty payload:

```text
33 02 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 31
```

A successful command acknowledgement observed on `2012` begins `33 02 00`.

### Request a time range

Command `0x01` has a five-byte payload:

| Payload offset | Size | Meaning |
|---:|---:|---|
| 0 | 2 | Start offset in minutes, unsigned big-endian |
| 2 | 2 | End offset in minutes, unsigned big-endian |
| 4 | 1 | `1` for the final range in a sequence, otherwise `0` |

Offsets are relative to the client's transfer reference time. Larger offsets
are older. To request the newest hour, use start `60`, end `0`, final `1`:

```text
33 01 00 3c 00 00 01 00 00 00 00 00 00 00 00 00 00 00 00 0f
```

The fields are 16-bit, limiting a single reference window to approximately
65,535 minutes (45.5 days).

## Status notifications

Asynchronous status frames on `2012` are 20 bytes beginning with `0xee`:

| Byte 1 | Meaning |
|---:|---|
| `0x01` | Requested range complete |
| `0x02` | Query in progress |

For completion packets, bytes 2–3 contain the reported packet count as an
unsigned big-endian integer.

Example reporting 11 packets:

```text
ee 01 00 0b 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 e4
```

## History data packet

Notifications on `2013` contain 20 bytes:

| Offset | Size | Meaning |
|---:|---:|---|
| 0 | 2 | Offset of the first sample, minutes, unsigned big-endian |
| 2 | 18 | Six packed temperature/humidity samples, three bytes each |

For sample index `i` from 0 through 5:

```text
timestamp = reference_minute - first_offset + i
```

An all-`ff` sample is missing and should be skipped.

### Temperature and humidity packing

Interpret each three-byte sample as an unsigned 24-bit big-endian integer:

```text
negative = value & 0x800000
magnitude = value & 0x7fffff
temperature_c = floor(magnitude / 1000) / 10
humidity_rh = (magnitude % 1000) / 10
```

Negate `temperature_c` when the sign bit is set. Temperature and humidity are
therefore represented at 0.1-degree and 0.1-percent resolution.

## Transfer sequence

1. Discover a connectable advertisement named `GVH5105_XXXX`.
2. Connect and discover GATT services.
3. Subscribe to `2012` and `2013` notifications.
4. Write the prepare frame (`0x33 0x02 ...`) to `2012`.
5. Wait for a successful `33 02 00` acknowledgement.
6. Write one or more range frames (`0x33 0x01 ...`) to `2012`.
7. Collect data packets from `2013`.
8. Treat `ee 01` on `2012` as completion of the current range.
9. Disconnect after the final range completes.

Use overlapping ranges when synchronizing incrementally, and deduplicate by
device identity plus timestamp.

## Confirmed test vector

A request for offsets 60 through 0 produced 11 data packets and 61 valid
one-minute samples. The decoded values agreed with the live advertisements.
Addresses and absolute timestamps are intentionally excluded from test data.
