"""Dexner BotForge - delta updates (stiahne len zmenené bajty).

Bez novej závislosti. Starý a nový súbor sa rozdelia na bloky, ktorých hranice
určuje obsah (Gear hash). Nezmenený úsek tak má rovnaké hranice aj vtedy, keď
sa všetko za ním posunulo. Nezmenený blok sa v patchi uloží len ako "skopíruj
z starého súboru od offsetu X"; nové bajty idú cez zlib.

Formát patchu (little endian):
    magic       8s  b"BFDLT1\\0\\0"
    flags       B   0
    source_size Q
    target_size Q
    sha_source  32s
    sha_target  32s
    op_count    I
    operácie:   b"C" <offset Q, length I>          kópia zo starého súboru
                b"D" <payload_len I, raw_len I> + zlib dáta

Použitie z príkazového riadku (CI):
    python delta.py create stary.exe novy.exe patch.bfd
    python delta.py apply  stary.exe patch.bfd vysledok.exe
"""

import hashlib
import struct
import sys
import zlib
from pathlib import Path

from i18n import tr

MAGIC = b"BFDLT1\x00\x00"
HEADER = struct.Struct("<8sBQQ32s32sI")
COPY = struct.Struct("<QI")
DATA = struct.Struct("<II")

MIN_CHUNK = 4096
MAX_CHUNK = 65536
MASK = (1 << 13) - 1        # priemer ~12 KB (4 KB minimum + 8 KB)
MAX_U64 = (1 << 64) - 1


class DeltaError(Exception):
    """Patch sa nedá použiť (poškodený, iný zdrojový súbor, iný cieľ)."""


def _gear_table() -> tuple:
    """Deterministická tabuľka pre Gear hash (rovnaká v CI aj v appke)."""
    return tuple(
        int.from_bytes(hashlib.sha256(bytes([i])).digest()[:8], "big")
        for i in range(256)
    )


GEAR = _gear_table()


def _digest(block: bytes) -> bytes:
    return hashlib.blake2b(block, digest_size=16).digest()


def _sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def chunk_spans(data: bytes) -> list:
    """Rozdelí dáta na (offset, dĺžka) bloky podľa obsahu."""
    size = len(data)
    spans = []
    pos = 0
    mask = MASK
    gear = GEAR
    while pos < size:
        limit = pos + MAX_CHUNK
        if limit > size:
            limit = size
        end = pos + MIN_CHUNK
        if end >= limit:
            spans.append((pos, limit - pos))
            pos = limit
            continue
        state = 0
        while end < limit:
            state = ((state << 1) + gear[data[end]]) & MAX_U64
            end += 1
            if not (state & mask):
                break
        spans.append((pos, end - pos))
        pos = end
    return spans


def create_patch(source_path: str, target_path: str, patch_path: str) -> dict:
    """Vytvorí patch zo starého súboru na nový a vráti štatistiku."""
    source = Path(source_path).read_bytes()
    target = Path(target_path).read_bytes()

    index = {}
    for offset, length in chunk_spans(source):
        index.setdefault(_digest(source[offset:offset + length]), (offset, length))

    ops = []
    copied = 0
    inserted = 0
    for offset, length in chunk_spans(target):
        block = target[offset:offset + length]
        hit = index.get(_digest(block))
        if hit is not None and hit[1] == length and \
                source[hit[0]:hit[0] + length] == block:
            ops.append((b"C", hit[0], length))
            copied += length
        else:
            ops.append((b"D", zlib.compress(block, 6), length))
            inserted += length

    body = bytearray()
    for op in ops:
        if op[0] == b"C":
            body += b"C" + COPY.pack(op[1], op[2])
        else:
            body += b"D" + DATA.pack(len(op[1]), op[2]) + op[1]

    header = HEADER.pack(MAGIC, 0, len(source), len(target),
                         _sha256(source), _sha256(target), len(ops))
    Path(patch_path).write_bytes(header + bytes(body))

    patch_size = HEADER.size + len(body)
    return {
        "patch_size": patch_size,
        "source_size": len(source),
        "target_size": len(target),
        "copied": copied,
        "inserted": inserted,
        "ops": len(ops),
        "ratio": (patch_size / len(target)) if target else 0.0,
    }


def apply_patch(patch_path: str, source_path: str, target_path: str,
                progress=None) -> dict:
    """Použije patch na starý súbor a zapíše nový. Overí SHA256 oboch strán."""
    raw = Path(patch_path).read_bytes()
    if len(raw) < HEADER.size:
        raise DeltaError(tr("Patch je poškodený alebo neúplný."))

    magic, _flags, source_size, target_size, sha_source, sha_target, op_count = \
        HEADER.unpack_from(raw, 0)
    if magic != MAGIC:
        raise DeltaError(tr("Patch nemá správny formát."))

    source = Path(source_path).read_bytes()
    if len(source) != source_size or _sha256(source) != sha_source:
        raise DeltaError(tr("Zdrojový súbor nesedí s patchom."))

    out = bytearray()
    pos = HEADER.size
    written = 0
    for index in range(op_count):
        if pos >= len(raw):
            raise DeltaError(tr("Patch je poškodený alebo neúplný."))
        tag = raw[pos:pos + 1]
        pos += 1
        try:
            if tag == b"C":
                offset, length = COPY.unpack_from(raw, pos)
                pos += COPY.size
                if offset + length > len(source):
                    raise DeltaError(tr("Zdrojový súbor nesedí s patchom."))
                out += source[offset:offset + length]
                written += length
            elif tag == b"D":
                payload_len, raw_len = DATA.unpack_from(raw, pos)
                pos += DATA.size
                if pos + payload_len > len(raw):
                    raise DeltaError(tr("Patch je poškodený alebo neúplný."))
                block = zlib.decompress(raw[pos:pos + payload_len])
                pos += payload_len
                if len(block) != raw_len:
                    raise DeltaError(tr("Patch je poškodený alebo neúplný."))
                out += block
                written += raw_len
            else:
                raise DeltaError(tr("Patch nemá správny formát."))
        except (struct.error, zlib.error, IndexError, ValueError):
            raise DeltaError(tr("Patch je poškodený alebo neúplný."))

        if progress and op_count and (index % 64 == 0 or index == op_count - 1):
            progress(min(99, int((index + 1) * 100 / op_count)))

    if written != target_size:
        raise DeltaError(tr("Patch je poškodený alebo neúplný."))
    if _sha256(bytes(out)) != sha_target:
        raise DeltaError(tr("Patch neviedol na požadovaný súbor. Aktualizácia zrušená."))

    Path(target_path).write_bytes(bytes(out))
    return {
        "patch_size": len(raw),
        "source_size": len(source),
        "target_size": target_size,
        "ratio": (len(raw) / target_size) if target_size else 0.0,
    }


def _main(argv: list) -> int:
    """Malý CLI pre CI: create alebo apply."""
    if len(argv) != 5 or argv[1] not in ("create", "apply"):
        print("usage: python delta.py create OLD NEW PATCH")
        print("       python delta.py apply OLD PATCH NEW")
        return 2

    action, first, second, third = argv[1:]
    try:
        if action == "create":
            stats = create_patch(first, second, third)
        else:
            stats = apply_patch(second, first, third)
    except DeltaError as exc:
        print(f"FAILED: {exc}")
        return 1
    except OSError as exc:
        print(f"FAILED: {exc}")
        return 1

    print(f"patch   {stats['patch_size']} B")
    print(f"target  {stats['target_size']} B")
    print(f"ratio   {stats['ratio'] * 100:.1f} %")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv))
