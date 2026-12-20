"""Read main story from the Word 97+ CLX piece table. No Word macros or external links executed."""

import olefile, struct, re, unicodedata
from pathlib import Path


def main_text(path):
    with olefile.OleFileIO(str(path)) as doc:
        d = doc.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", d, 10)[0]
        t = doc.openstream("1Table" if flags & 512 else "0Table").read()
    start, n = struct.unpack_from("<II", d, 0x1A2)
    clx = t[start : start + n]
    while clx[0] == 1:
        clx = clx[3 + struct.unpack_from("<H", clx, 1)[0] :]
    assert clx[0] == 2 and len(clx) == 5 + struct.unpack_from("<I", clx, 1)[0]
    size = struct.unpack_from("<I", d, 76)[0]
    p = clx[5:]
    k = (len(p) - 4) // 12
    cp = struct.unpack_from(f"<{k + 1}I", p)
    out = []
    for j in range(k):
        if cp[j] >= size:
            break
        fc = struct.unpack_from("<I", p, 4 * k + 6 + 8 * j)[0]
        chars = min(size, cp[j + 1]) - cp[j]
        pos = fc & 0x3FFFFFFF
        if fc & 0x40000000:
            out.append(d[pos // 2 : pos // 2 + chars].decode("cp1252"))
        else:
            out.append(d[pos : pos + 2 * chars].decode("utf-16le"))
    s = "".join(out)
    assert len(s.encode("utf-16le")) == 2 * size
    return s


def norm(s):
    return " ".join(unicodedata.normalize("NFC", s).replace("\xad", "").split())
