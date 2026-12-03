"""Make an ``.ico`` from a picture (``pyi-doctor icon``, window: icon button).

- ``.ico``: used as it is when it is a valid icon file.
- With Pillow installed: any picture Pillow reads (PNG, JPG, BMP, WebP, ...)
  is padded to a square and saved with the sizes 16-256.
- Without Pillow: a square PNG up to 256x256 is wrapped into an ``.ico`` as
  is (PNG-compressed icons are read by Windows Vista and later). Other files
  need Pillow (``pip install Pillow``).
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Optional, Tuple

from .errors import PyiDoctorError

SIZES = [16, 24, 32, 48, 64, 128, 256]
PNG_SIG = b"\x89PNG\r\n\x1a\n"


class NeedsPillow(PyiDoctorError):
    """The picture can only be converted with Pillow installed."""


def png_size(data: bytes) -> Optional[Tuple[int, int]]:
    if data[:8] != PNG_SIG or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def png_to_ico_bytes(data: bytes) -> bytes:
    size = png_size(data)
    if size is None:
        raise PyiDoctorError("not a PNG file")
    w, h = size
    if w != h or w > 256:
        raise NeedsPillow(f"the PNG is {w}x{h}; without Pillow only square PNG files up to 256x256 can be used")
    b = 0 if w == 256 else w
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", b, b, 0, 0, 1, 32, len(data), 6 + 16)
    return header + entry + data


def _pillow():
    try:
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError:
        return None
    return Image


def to_ico(src, dst=None) -> Path:
    """Write ``dst`` (default: ``src`` with ``.ico``) from picture ``src``; returns the .ico path."""
    from .preflight import ico_sizes

    src = Path(src)
    if not src.is_file():
        raise PyiDoctorError(f"{src} not found")
    if src.suffix.lower() == ".ico" and dst is None:
        if not ico_sizes(src):
            raise PyiDoctorError(f"{src.name} is not a valid .ico file")
        return src
    out = Path(dst) if dst is not None else src.with_suffix(".ico")
    if out.resolve() == src.resolve():
        raise PyiDoctorError("source and target are the same file")
    Image = _pillow()
    if Image is not None:
        try:
            img = Image.open(src).convert("RGBA")
        except Exception as exc:  # noqa: BLE001 - Pillow raises various errors
            raise PyiDoctorError(f"cannot read {src.name}: {exc}") from exc
        side = max(img.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(img, ((side - img.size[0]) // 2, (side - img.size[1]) // 2))
        if side < 256:
            square = square.resize((256, 256), Image.LANCZOS)
        square.save(out, format="ICO", sizes=[(s, s) for s in SIZES])
        return out
    data = src.read_bytes()
    if png_size(data) is None:
        raise NeedsPillow(f"{src.name}: converting this picture needs Pillow (pip install Pillow)")
    out.write_bytes(png_to_ico_bytes(data))
    return out
