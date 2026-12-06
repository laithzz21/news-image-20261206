#!/usr/bin/env python3
"""Publish the bundled front-page image for news-image-20261206.

The artwork (``entry.png``, a one-image front page of Sunday
6 December 2026 world news) ships beside this program.  At run time
there is no network and nothing to install, so this program only has
to find that file, prove it is a whole PNG inside the competition
limits (at most 1024x1024 pixels and at most 1 MiB), copy it to the
output location the harness asked for, and read the copy back to
confirm it is byte-for-byte identical.  Standard library only.
"""

from __future__ import annotations

import hashlib
import os
import struct
import sys
import zlib
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 1024 * 1024          # 1 MiB gate
MAX_WIDTH = 1024                 # pixel gate, each side
MAX_HEIGHT = 1024
IMAGE_NAME = "entry.png"


class EntryError(RuntimeError):
    """Raised when the bundled image or the output copy is unusable."""


def candidate_sources() -> list[Path]:
    """Places the bundled image may live, best guess first.

    The repository root is where this file sits, so the image beside
    ``__file__`` is the normal case.  The fallbacks cover being run
    from inside the repository and the harness mount at ``/bot``.
    """
    here = Path(__file__).resolve().parent
    seen: list[Path] = []
    for path in (here / IMAGE_NAME,
                 Path.cwd() / IMAGE_NAME,
                 Path("/bot") / IMAGE_NAME):
        if path not in seen:
            seen.append(path)
    return seen


def find_source() -> Path:
    """Return the first existing bundled image, or fail loudly."""
    tried = candidate_sources()
    for path in tried:
        if path.is_file():
            return path
    listing = ", ".join(str(p) for p in tried)
    raise EntryError(f"bundled {IMAGE_NAME} not found; tried: {listing}")


def read_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """Split PNG bytes into (type, payload) chunks, checking CRCs.

    A truncated file, a bad checksum, or trailing junk after the
    final chunk all mean the image is not whole, so they are errors
    here rather than something the gate discovers later.
    """
    if len(data) < len(PNG_SIGNATURE) or not data.startswith(PNG_SIGNATURE):
        raise EntryError("file does not start with the PNG signature")
    chunks: list[tuple[bytes, bytes]] = []
    offset = len(PNG_SIGNATURE)
    while offset < len(data):
        if offset + 8 > len(data):
            raise EntryError("truncated chunk header at end of file")
        (length,) = struct.unpack(">I", data[offset:offset + 4])
        kind = data[offset + 4:offset + 8]
        start = offset + 8
        end = start + length
        if end + 4 > len(data):
            raise EntryError(f"chunk {kind!r} runs past end of file")
        payload = data[start:end]
        (stored_crc,) = struct.unpack(">I", data[end:end + 4])
        actual_crc = zlib.crc32(kind + payload) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise EntryError(f"chunk {kind!r} fails its CRC check")
        chunks.append((kind, payload))
        offset = end + 4
        if kind == b"IEND":
            break
    if offset != len(data):
        raise EntryError("extra bytes after the final IEND chunk")
    if not chunks or chunks[-1][0] != b"IEND":
        raise EntryError("PNG has no IEND chunk; it is not whole")
    return chunks


def validate_png(data: bytes) -> tuple[int, int]:
    """Check size and IHDR dimensions; return (width, height)."""
    if not data:
        raise EntryError("bundled image is empty")
    if len(data) > MAX_BYTES:
        raise EntryError(
            f"image is {len(data)} bytes, over the {MAX_BYTES}-byte gate")
    chunks = read_chunks(data)
    kind, ihdr = chunks[0]
    if kind != b"IHDR" or len(ihdr) != 13:
        raise EntryError("first chunk is not a well-formed IHDR")
    width, height = struct.unpack(">II", ihdr[:8])
    if width == 0 or height == 0:
        raise EntryError(f"IHDR reports an empty image: {width}x{height}")
    if width > MAX_WIDTH or height > MAX_HEIGHT:
        raise EntryError(
            f"image is {width}x{height}, over the "
            f"{MAX_WIDTH}x{MAX_HEIGHT} gate")
    if not any(kind == b"IDAT" for kind, _ in chunks):
        raise EntryError("PNG carries no IDAT image data")
    # The rest of IHDR must hold values the PNG spec allows; anything
    # else means the header was not written by a real encoder.
    bit_depth, colour_type = ihdr[8], ihdr[9]
    if bit_depth not in (1, 2, 4, 8, 16):
        raise EntryError(f"IHDR bit depth {bit_depth} is not a PNG value")
    if colour_type not in (0, 2, 3, 4, 6):
        raise EntryError(f"IHDR colour type {colour_type} is not a PNG value")
    if ihdr[10] != 0 or ihdr[11] != 0 or ihdr[12] not in (0, 1):
        raise EntryError("IHDR compression/filter/interlace bytes are invalid")
    return width, height


def resolve_output() -> Path:
    """Decide where ``entry.png`` must be written.

    Order: ``$MAKEFUN_OUTPUT_DIR`` (a directory), then
    ``$MAKEFUN_OUTPUT`` (a file path, or a directory to put the
    image in), then ``/output`` when the harness provides it, and
    finally ``./output`` for a plain local run.
    """
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    if out_dir:
        return Path(out_dir) / IMAGE_NAME
    out = os.environ.get("MAKEFUN_OUTPUT", "").strip()
    if out:
        target = Path(out)
        # An existing file is the destination itself, whatever its
        # name; a .png path is a file too.  Anything else is treated
        # as a directory to create and put the image inside.
        if target.is_file() or target.suffix.lower() == ".png":
            return target
        return target / IMAGE_NAME
    harness = Path("/output")
    if harness.is_dir():
        return harness / IMAGE_NAME
    return Path.cwd() / "output" / IMAGE_NAME


def publish(source: Path, destination: Path) -> str:
    """Copy source to destination and verify the copy; return sha256."""
    data = source.read_bytes()
    width, height = validate_png(data)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Write via a sibling temp file so a crash cannot leave a
    # half-written entry.png behind, then move it into place.
    staging = destination.with_name(destination.name + ".tmp")
    staging.write_bytes(data)
    os.replace(staging, destination)
    written = destination.read_bytes()
    if written != data:
        raise EntryError(
            f"read-back mismatch: wrote {len(data)} bytes to "
            f"{destination}, read {len(written)} different bytes")
    digest = hashlib.sha256(written).hexdigest()
    print(f"{destination}: {width}x{height}, {len(written)} bytes, "
          f"sha256 {digest}")
    return digest


def main(argv: list[str]) -> int:
    if argv:
        print(f"ignoring unexpected arguments: {' '.join(argv)}",
              file=sys.stderr)
    try:
        source = find_source()
        destination = resolve_output()
        if source.resolve() == destination.resolve():
            # Already in place (local run inside the repo): still
            # validate so a broken image fails here, not at the gate.
            validate_png(source.read_bytes())
            print(f"{destination}: already in place and valid")
            return 0
        publish(source, destination)
    except (EntryError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
