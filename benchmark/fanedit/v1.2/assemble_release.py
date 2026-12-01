#!/usr/bin/env python3
"""Reconstruct and verify the exact frozen release archive."""
from pathlib import Path
import hashlib
import os
import zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED = ["f8a46a147216bd89e86cab5ccb685f0349a3519d","897a4ab6f43f8810c0daff33b180e85a28bdbe12","94a1fdb1669ceac16c737e9958885460d4be4f97","9ba66364efcd5af2ef23630d8113f625ecb3832f","d0a93721a9d5e6173d94ff5e1e9798c1c0c9a8b9","4539a1ba6d69858d78a60686f26256ca398346be","16041c98671175b4553d74a87af6e4161918f6b0","29138974c6f5a5fede393907ae5d8dfb8311a87e"]
ZIP_SHA256 = "bb597e5edb3805c53ee61604bc38eeba014796751964f642621e8429774d5de7"
NAME = "FanEdit_Benchmark84_v1.2.zip"
parts = []
for i, expected in enumerate(EXPECTED):
    part = ROOT / "parts" / f"part-{i:02d}.bin"
    raw = part.read_bytes()
    actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if actual != expected:
        raise SystemExit(f"Part {i}: SHA mismatch")
    parts.append(raw)
data = b"".join(parts)
if len(data) != 3436756 or hashlib.sha256(data).hexdigest() != ZIP_SHA256:
    raise SystemExit("Archive size or SHA256 mismatch")
out = ROOT / NAME
tmp = ROOT / (NAME + ".tmp")
tmp.write_bytes(data)
with zipfile.ZipFile(tmp) as z:
    bad = z.testzip()
    if bad:
        raise SystemExit(f"Corrupt ZIP entry: {bad}")
os.replace(tmp, out)
print(f"Verified {out.name}: {len(data)} bytes; SHA256 {ZIP_SHA256}")
