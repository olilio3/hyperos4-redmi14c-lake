#!/usr/bin/env python3
"""Unpack the finished super.img and check that ONLY the intended files changed. Usage: python3 verify.py WORK_FOLDER"""
import json, os, shutil, stat, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from erofs_tool import Erofs, digest

w = os.path.abspath(sys.argv[1])
t = w + "/check"
shutil.rmtree(t, ignore_errors=True)
os.makedirs(t)
bad = 0


def result(name, errors):
    global bad
    bad += bool(errors)
    print(f"  {name}: {'OK' if not errors else 'FAILED'}", *errors[:20], sep="\n    " if errors else "")


subprocess.run(["simg2img", w + "/out/super.img", t + "/super.raw"], check=True)
subprocess.run(["lpunpack", t + "/super.raw", t], check=True, stdout=subprocess.DEVNULL)
os.unlink(t + "/super.raw")
for p, src in {"system": "dew", "system_ext": "dew", "vendor_dlkm": "lake", "odm_dlkm": "lake", "system_dlkm": "lake"}.items():
    result(p + " (untouched)", [] if digest(f"{t}/{p}_a.img") == digest(f"{w}/img/{src}/{p}.img") else ["differs from the official image"])

for p, src in {"product": "dew", "mi_ext": "dew", "vendor": "lake"}.items():
    ch = json.load(open(f"{w}/patched/{p}.json"))
    tree = f"{t}/{p}"
    subprocess.run(["fsck.erofs", "--extract=" + tree, "--no-preserve", f"{t}/{p}_a.img"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    A, B = Erofs(f"{w}/img/{src}/{p}.img").walk(), Erofs(f"{t}/{p}_a.img").walk()
    rep, add, rem = ch.get("replace", {}), ch.get("add", {}), ch.get("remove", [])
    gone = {q for q in A if any(q == r or q.startswith(r + "/") for r in rem)}
    dated = set(rep) | {os.path.dirname(q) for q in rep}
    err = [f"unexpected or missing: {q}" for q in (A.keys() - gone | add.keys()) ^ B.keys()]
    for q in B.keys() & (A.keys() | add.keys()):
        ref = A[add[q]["like"]] if q in add else A[q]
        x = dict(ref["x"])
        if "selinux" in add.get(q, {}):
            x[b"security.selinux"] = add[q]["selinux"].encode()
        for k in ("mode", "uid", "gid", "link"):
            if ref.get(k) != B[q].get(k):
                err.append(f"{k}: {q}")
        if x != B[q]["x"]:
            err.append(f"attributes: {q}")
        if q not in add and q not in dated and A[q]["mtime"] != B[q]["mtime"]:
            err.append(f"date: {q}")
        if stat.S_ISREG(B[q]["mode"]):
            want = rep.get(q) or add.get(q, {}).get("src") or f"{w}/fs/{src}/{p}{q}"
            if digest(want) != digest(tree + q):
                err.append(f"content: {q}")
    result(f"{p} ({len(rep)} replaced, {len(add)} added, {len(gone)} removed)", err)
if bad:
    sys.exit("VERIFICATION FAILED: do not flash this image")
shutil.rmtree(t)
print("Everything matches")
