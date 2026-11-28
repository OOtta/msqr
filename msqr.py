#!/usr/bin/env python3
"""
msqr - MyMultiSport offline visit-code (QR) utility.

Reconstructs the plaintext that the MyMultiSport app (Bsi.App.Mobile,
VisitCodeGenerator.GenerateQrCode) encodes into the virtual-card QR, from a
previously captured valid code, and re-stamps it for a chosen time.

Payload format (all '.'-separated, trailing ':'):
    {windId:2}{cardServiceId}.{dotNetSeconds}.{guid48}.{countryDigits}.{flag}.{b64digits}:
where
    windId          2-digit country "wind" id
    cardServiceId   integer, card/service id
    dotNetSeconds   floor(UtcNow.Ticks / 1e7)  (whole seconds since 0001-01-01 UTC)
    guid48          installation GUID: 16 bytes of Guid.ToByteArray(), each as 3 decimal digits
    countryDigits   country code chars, each as 3 decimal digits
    flag            1 if server time was used, else 0
    b64digits       base64(D), each char as 3 decimal digits
    D = installGuid(16B) XOR (int64 dotNetTicks little-endian, repeated twice)
"""
import argparse, base64, struct, sys, time
from datetime import datetime, timezone

TICKS_PER_SECOND = 10_000_000
# seconds between 0001-01-01 and 1970-01-01
DOTNET_EPOCH_OFFSET = 62_135_596_800


def _digits_to_bytes(s):
    if len(s) % 3 != 0:
        raise ValueError("digit group length must be a multiple of 3")
    return bytes(int(s[i:i+3]) for i in range(0, len(s), 3))


def _bytes_to_digits(b):
    return "".join(f"{x:03d}" for x in b)


def _str_to_digits(s):
    return "".join(f"{ord(c):03d}" for c in s)


def _digits_to_str(s):
    return "".join(chr(int(s[i:i+3])) for i in range(0, len(s), 3))


def calc_secret(guid16, dotnet_ticks):
    """D = guid XOR (8-byte LE ticks, applied to both halves)."""
    nb = struct.pack("<q", dotnet_ticks)
    out = bytearray(guid16)
    for i in range(2):
        for j in range(8):
            out[8*i+j] ^= nb[j]
    return bytes(out)


def parse(code):
    code = code.strip()
    if code.endswith(":"):
        code = code[:-1]
    t = code.split(".")
    if len(t) != 6:
        raise ValueError(f"expected 6 '.'-separated fields, got {len(t)}")
    head, seconds, guid48, country_digits, flag, b64digits = t
    wind_id = head[:2]
    card_service_id = head[2:]
    guid16 = _digits_to_bytes(guid48)
    country = _digits_to_str(country_digits)
    d = base64.b64decode(_digits_to_str(b64digits))
    return {
        "wind_id": wind_id,
        "card_service_id": card_service_id,
        "dotnet_seconds": int(seconds),
        "guid16": guid16,
        "country": country,
        "flag": int(flag),
        "D": d,
    }


def build(fields, dotnet_seconds, flag):
    n = dotnet_seconds * TICKS_PER_SECOND          # ticks, truncated to the second
    d = calc_secret(fields["guid16"], n)
    b64 = base64.b64encode(d).decode("ascii")
    return (
        f'{fields["wind_id"]}{fields["card_service_id"]}.'
        f'{dotnet_seconds}.'
        f'{_bytes_to_digits(fields["guid16"])}.'
        f'{_str_to_digits(fields["country"])}.'
        f'{flag}.'
        f'{_str_to_digits(b64)}:'
    )


def now_dotnet_seconds(at=None):
    if at is not None:
        dt = datetime.fromisoformat(at)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        unix = dt.timestamp()
    else:
        unix = time.time()
    return int(unix) + DOTNET_EPOCH_OFFSET


def dotnet_seconds_to_iso(s):
    return datetime.fromtimestamp(s - DOTNET_EPOCH_OFFSET, tz=timezone.utc).isoformat()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Re-stamp a MyMultiSport offline QR code for the current time.")
    ap.add_argument("code", nargs="?", help="previously valid QR text (or read from stdin)")
    ap.add_argument("--at", help="ISO time to stamp instead of now, e.g. 2026-11-28T10:30:00+01:00 (assumed UTC if no offset)")
    ap.add_argument("--flag", type=int, choices=(0, 1), help="override time-source flag (default: keep input's)")
    ap.add_argument("--inspect", action="store_true", help="just decode and print the fields of the input code")
    a = ap.parse_args(argv)

    code = a.code if a.code is not None else sys.stdin.read()
    if not code or not code.strip():
        ap.error("no input code given")
    f = parse(code)

    if a.inspect:
        print(f"wind_id        : {f['wind_id']}")
        print(f"card_service_id: {f['card_service_id']}")
        print(f"country        : {f['country']}")
        print(f"flag           : {f['flag']}")
        print(f"install_guid   : {f['guid16'].hex()}")
        print(f"dotnet_seconds : {f['dotnet_seconds']}  ({dotnet_seconds_to_iso(f['dotnet_seconds'])})")
        # sanity: recompute D from guid+time and compare
        recomputed = calc_secret(f["guid16"], f["dotnet_seconds"] * TICKS_PER_SECOND)
        print(f"D matches guid XOR time: {recomputed == f['D']}")
        return 0

    secs = now_dotnet_seconds(a.at)
    flag = a.flag if a.flag is not None else f["flag"]
    print(build(f, secs, flag))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
