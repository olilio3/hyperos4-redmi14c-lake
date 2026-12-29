#!/usr/bin/env python3
"""Extract partitions from an official Xiaomi recovery ROM (payload.bin inside a zip).

Usage: python3 extract_payload.py ROM.zip FOLDER partition [partition...]
Every chunk and every finished image is checked against the SHA-256 stored in the ROM.
"""
import bz2, hashlib, lzma, os, struct, sys, zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed


def fetch(path, start, length):
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read(length)
    if len(data) != length:
        raise IOError("incomplete ROM file")
    return data


def fields(buf):
    """Minimal protobuf reader: yields (field, value) pairs."""
    i, n = 0, len(buf)

    def varint(i):
        v = s = 0
        while True:
            b = buf[i]; i += 1
            v |= (b & 127) << s
            if b < 128:
                return v, i
            s += 7

    while i < n:
        key, i = varint(i)
        wire = key & 7
        if wire == 0:
            v, i = varint(i)
        elif wire == 2:
            ln, i = varint(i)
            v = buf[i:i + ln]; i += ln
        elif wire == 1:
            v = buf[i:i + 8]; i += 8
        elif wire == 5:
            v = buf[i:i + 4]; i += 4
        else:
            raise ValueError("unknown payload")
        yield key >> 3, v


def read_manifest(rom):
    with zipfile.ZipFile(rom) as z:
        info = z.getinfo("payload.bin")
    if info.compress_type != zipfile.ZIP_STORED:
        raise ValueError("payload.bin is compressed")
    lh = fetch(rom, info.header_offset, 30)
    base = info.header_offset + 30 + sum(struct.unpack("<HH", lh[26:30]))
    magic, ver, msize, sig = struct.unpack(">4sQQI", fetch(rom, base, 24))
    if magic != b"CrAU" or ver != 2:
        raise ValueError("unsupported payload format")
    block, parts = 4096, {}
    for f, v in fields(fetch(rom, base + 24, msize)):
        if f == 3:
            block = v
        elif f == 13:
            p = {"ops": [], "size": 0, "hash": b""}
            for pf, pv in fields(v):
                if pf == 1:
                    p["name"] = pv.decode()
                elif pf == 7:
                    for k, x in fields(pv):
                        p["size" if k == 1 else "hash"] = x
                elif pf == 8:
                    op = {"type": 0, "off": 0, "len": 0, "dst": [], "sha": b""}
                    for k, x in fields(pv):
                        if k == 1: op["type"] = x
                        elif k == 2: op["off"] = x
                        elif k == 3: op["len"] = x
                        elif k == 8: op["sha"] = x
                        elif k == 6:
                            e = dict(fields(x))
                            op["dst"].append((e.get(1, 0), e.get(2, 0)))
                    p["ops"].append(op)
            parts[p["name"]] = p
    return base + 24 + msize + sig, block, parts


def extract(rom, data0, block, part, out):
    if os.path.exists(out + ".ok"):
        print(f"  {part['name']}: already extracted")
        return
    ops = sorted((o for o in part["ops"] if o["type"] not in (6, 7)), key=lambda o: o["off"])
    bad = {o["type"] for o in ops} - {0, 1, 8}
    if bad:
        raise ValueError(f"unsupported operations in {part['name']}: {bad}")
    groups = []  # join neighbouring chunks
    for o in ops:
        g = groups[-1] if groups else None
        if g and g[-1]["off"] + g[-1]["len"] == o["off"] and \
                o["off"] + o["len"] - g[0]["off"] <= 8 << 20:
            g.append(o)
        else:
            groups.append([o])
    total = sum(o["len"] for o in ops)
    fd = os.open(out, os.O_RDWR | os.O_CREAT | os.O_TRUNC, 0o600)
    os.ftruncate(fd, part["size"])

    def work(g):
        start = g[0]["off"]
        blob = fetch(rom, data0 + start, g[-1]["off"] + g[-1]["len"] - start)
        for o in g:
            raw = blob[o["off"] - start:o["off"] - start + o["len"]]
            if o["sha"] and hashlib.sha256(raw).digest() != o["sha"]:
                raise IOError("damaged chunk")
            d = raw if o["type"] == 0 else bz2.decompress(raw) if o["type"] == 1 else lzma.decompress(raw)
            p = 0
            for s, c in o["dst"]:
                chunk = d[p:p + c * block]
                os.pwrite(fd, chunk, s * block)
                p += c * block
        return len(blob)

    done = 0
    try:
        with ThreadPoolExecutor(4) as ex:
            for f in as_completed([ex.submit(work, g) for g in groups]):
                done += f.result()
                print(f"\r  {part['name']}: {done * 100 // max(total, 1)} % of {total >> 20} MB", end="", flush=True)
    finally:
        os.close(fd)
    print()
    h = hashlib.sha256()
    with open(out, "rb") as f:
        for c in iter(lambda: f.read(4 << 20), b""):
            h.update(c)
    if h.digest() != part["hash"]:
        raise IOError(f"{part['name']}: final hash does not match")
    open(out + ".ok", "w").close()


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    rom, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    data0, block, parts = read_manifest(rom)
    missing = [n for n in names if n not in parts]
    if missing:
        sys.exit(f"Not in this ROM: {missing}")
    os.makedirs(out, exist_ok=True)
    for n in names:
        extract(rom, data0, block, parts[n], os.path.join(out, n + ".img"))
        print(f"  {n}: {parts[n]['size']} bytes, SHA-256 OK")


if __name__ == "__main__":
    main()
