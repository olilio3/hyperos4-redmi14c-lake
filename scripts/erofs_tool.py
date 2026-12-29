#!/usr/bin/env python3
"""Repack EROFS images without root, keeping mode, owner, dates and attributes (SELinux, capabilities).

  erofs_tool.py rebuild ORIGINAL.img EXTRACTED_FOLDER OUTPUT.img [CHANGES.json]
  erofs_tool.py compare A.img FOLDER_A B.img FOLDER_B
CHANGES.json: {"replace": {"/path": "local file"},
               "add": {"/path": {"src": "local file", "like": "/existing path", "selinux": "optional"}},   no src = folder
               "remove": ["/path"]}
"""
import hashlib, json, mmap, os, re, stat, struct, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

PRE = {1: b"user.", 2: b"system.posix_acl_access", 3: b"system.posix_acl_default", 4: b"trusted.", 6: b"security."}


NOW = int(time.time())


class Erofs:
    def __init__(self, path):
        self.m = mmap.mmap(os.open(path, os.O_RDONLY), 0, prot=mmap.PROT_READ)
        s = self.m[1024:1024 + 128]
        assert struct.unpack_from("<I", s)[0] == 0xE0F5E1E2, "not EROFS"
        self.bs = 1 << s[12]
        self.root = struct.unpack_from("<H", s, 14)[0]
        self.epoch = struct.unpack_from("<Q", s, 24)[0]
        self.meta, self.xblk = struct.unpack_from("<II", s, 40)
        self.uuid = s[48:64]

    def _entry(self, o):
        nl, idx, vs = struct.unpack_from("<BBH", self.m, o)
        assert not idx & 0x80, "long xattr prefix not supported"
        name = PRE[idx] + self.m[o + 4:o + 4 + nl]
        return (name, self.m[o + 4 + nl:o + 4 + nl + vs]), o + (4 + nl + vs + 3 & ~3)

    def inode(self, nid):
        m, o = self.m, self.meta * self.bs + nid * 32
        fmt, xc, mode = struct.unpack_from("<HHH", m, o)
        if fmt & 1:
            size, = struct.unpack_from("<Q", m, o + 8)
            u, _, uid, gid = struct.unpack_from("<IIII", m, o + 16)
            mtime, = struct.unpack_from("<Q", m, o + 32)
            h = 64
        else:
            size, _, u, _ = struct.unpack_from("<IIII", m, o + 8)
            uid, gid = struct.unpack_from("<HH", m, o + 24)
            mtime, h = self.epoch, 32
        x, xsz = {}, 12 + (xc - 1) * 4 if xc else 0
        if xc:
            b = o + h
            n = m[b + 4]
            for i in range(n):
                sid, = struct.unpack_from("<I", m, b + 12 + 4 * i)
                (k, v), _ = self._entry(self.xblk * self.bs + sid * 4)
                x[k] = v
            p = b + 12 + 4 * n
            while p + 4 <= b + xsz:
                if m[p:p + 4] == b"\0\0\0\0":
                    p += 4
                    continue
                (k, v), p = self._entry(p)
                x[k] = v
        return dict(mode=mode, uid=uid, gid=gid, size=size, mtime=mtime, x=x, layout=fmt >> 1 & 7, u=u, data=o + h + xsz)

    def read_flat(self, i):
        n, bs = i["size"], self.bs
        if i["layout"] == 0:
            return self.m[i["u"] * bs:i["u"] * bs + n]
        assert i["layout"] == 2, "compressed folder or link not supported"
        full = n // bs * bs
        return self.m[i["u"] * bs:i["u"] * bs + full] + self.m[i["data"]:i["data"] + n - full]

    def walk(self):
        out, todo = {}, [("", self.root)]
        while todo:
            path, nid = todo.pop()
            i = self.inode(nid)
            i["nid"] = nid
            out[path or "/"] = i
            if stat.S_ISLNK(i["mode"]):
                i["link"] = self.read_flat(i)
            elif stat.S_ISDIR(i["mode"]):
                d = self.read_flat(i)
                for b in range(0, len(d), self.bs):
                    blk = d[b:b + self.bs]
                    cnt = struct.unpack_from("<H", blk, 8)[0] // 12
                    ents = [struct.unpack_from("<QH", blk, 12 * k) for k in range(cnt)]
                    for k, (cn, off) in enumerate(ents):
                        end = ents[k + 1][1] if k + 1 < cnt else len(blk)
                        name = blk[off:end].split(b"\0")[0].decode()
                        if name not in (".", ".."):
                            todo.append((path + "/" + name, cn))
        return out


def pax(k, v):
    n = len(k) + len(v) + 3
    t = n + len(str(n))
    t = n + len(str(t))
    return str(t).encode() + b" " + k + b"=" + v + b"\n"


def header(name, size, typ, i, link=b""):
    h = bytearray(512)

    def put(o, b):
        h[o:o + len(b)] = b
    put(0, name[:100])
    put(100, b"%07o\0" % (i["mode"] & 0o7777)); put(108, b"%07o\0" % i["uid"]); put(116, b"%07o\0" % i["gid"])
    put(124, b"%011o\0" % size if size < 8 << 30 else b"\x80" + size.to_bytes(11, "big"))
    put(136, b"%011o\0" % i["mtime"]); put(148, b" " * 8); put(156, typ); put(157, link[:100]); put(257, b"ustar\00000")
    put(148, b"%06o\0 " % sum(h))
    return bytes(h)


def rebuild(img, tree, out, changes):
    e = Erofs(img)
    files = e.walk()
    src = {p: tree + p for p, i in files.items() if stat.S_ISREG(i["mode"])}
    for p in changes.get("remove", []):
        assert p in files, "does not exist: " + p
        for q in [q for q in files if q == p or q.startswith(p + "/")]:
            files.pop(q); src.pop(q, None)
    for p, f in changes.get("replace", {}).items():
        assert p in src, "does not exist: " + p
        src[p] = f
        # New date on the file and its folder: Android caches each app and only refreshes it when the date changes
        for q in (p, os.path.dirname(p)):
            files[q] = {**files[q], "mtime": NOW}
    for p, a in sorted(changes.get("add", {}).items()):
        assert p not in files, "already exists: " + p
        assert os.path.dirname(p) in files, "missing parent folder of " + p
        files[p] = dict(files[a["like"]])
        files[p]["nid"] = ("new", p)
        if "selinux" in a:
            files[p]["x"] = {**files[p]["x"], b"security.selinux": a["selinux"].encode()}
        if "src" in a:
            assert stat.S_ISREG(files[p]["mode"]); src[p] = a["src"]
        else:
            assert stat.S_ISDIR(files[p]["mode"])
    u = e.uuid.hex()
    u = "-".join((u[:8], u[8:12], u[12:16], u[16:20], u[20:]))
    if os.path.exists(out):
        os.unlink(out)
    # Whatever the original leaves uncompressed stays that way (0 = do not compress)
    esc = lambda q: re.sub(r"([][.^$*+?(){}|\\\\])", r"\\\1", q)
    plain = [p for p, i in files.items() if stat.S_ISREG(i["mode"]) and i["layout"] in (0, 2) and os.path.getsize(src[p]) > 4096]
    with open(out + ".hints", "w") as f:
        f.writelines(f"0 ^/?{esc(p.lstrip('/')).replace(' ', '.')}$\n" for p in plain)
    r = subprocess.Popen(["mkfs.erofs", "--quiet", "--tar=f", "-zlz4hc,level=9", "-C4096", "--compress-hints=" + out + ".hints", "-T", str(e.epoch), "--mkfs-time",
                          "-U", u, "--workers=6", out, "/dev/stdin"], stdin=subprocess.PIPE)
    w, seen = r.stdin, {}
    for p in sorted(files):
        i = files[p]
        name = (("." + p) if p != "/" else "./").encode()
        typ, link, size = b"0", b"", 0
        if stat.S_ISDIR(i["mode"]):
            typ = b"5"; name = name.rstrip(b"/") + b"/"
        elif stat.S_ISLNK(i["mode"]):
            typ, link = b"2", i["link"]
        elif stat.S_ISREG(i["mode"]):
            if i["nid"] in seen and src[p] == tree + p:
                typ, link = b"1", ("." + seen[i["nid"]]).encode()
            else:
                seen.setdefault(i["nid"], p); size = os.path.getsize(src[p])
        else:
            raise ValueError("unsupported type: " + p)
        rec = pax(b"path", name) + (pax(b"linkpath", link) if link else b"")
        if typ != b"1":
            rec += b"".join(pax(b"SCHILY.xattr." + k, v) for k, v in sorted(i["x"].items()))
        w.write(header(b"pax", len(rec), b"x", i) + rec + b"\0" * (-len(rec) % 512) + header(name, size, typ, i, link))
        if size:
            with open(src[p], "rb") as f:
                while c := f.read(4 << 20):
                    w.write(c)
            w.write(b"\0" * (-size % 512))
    w.write(b"\0" * 1024); w.close()
    if r.wait():
        sys.exit("mkfs.erofs failed")
    print(f"{out}: {os.path.getsize(out)} bytes")


def digest(f):
    with open(f, "rb") as h:
        return hashlib.file_digest(h, "sha256").digest()


def compare(a, ta, b, tb):
    A, B = Erofs(a).walk(), Erofs(b).walk()
    diff = [("only in A", p) for p in A.keys() - B.keys()] + [("only in B", p) for p in B.keys() - A.keys()]
    regs = []
    for p in A.keys() & B.keys():
        for k in ("mode", "uid", "gid", "mtime", "x", "link"):
            if A[p].get(k) != B[p].get(k):
                diff.append((k, p, A[p].get(k), B[p].get(k)))
        if stat.S_ISREG(A[p]["mode"]):
            regs.append(p)
    with ThreadPoolExecutor(6) as ex:
        diff += [("content", p) for p, same in zip(regs, ex.map(lambda p: digest(ta + p) == digest(tb + p), regs)) if not same]
    print(f"{len(A)} and {len(B)} entries, {len(regs)} files compared, {len(diff)} differences")
    for d in sorted(diff, key=str)[:60]:
        print("  ", *d)


if __name__ == "__main__":
    c, *a = sys.argv[1:]
    if c == "rebuild":
        rebuild(a[0], a[1].rstrip("/"), a[2], json.load(open(a[3])) if len(a) > 3 else {})
    elif c == "compare":
        compare(a[0], a[1].rstrip("/"), a[2], a[3].rstrip("/"))
    else:
        sys.exit(__doc__)
