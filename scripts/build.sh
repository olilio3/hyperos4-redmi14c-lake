#!/bin/bash
# Build the port on the PC. It never touches the phone.
# Usage: bash scripts/build.sh [--adb-key ~/.android/adbkey.pub]
#   --adb-key  trust THIS PC over USB from the first boot (useful for logs). Never share an image built this way.
# Needs both ROMs in roms/ and about 60 GB free. WORK=/other/folder changes where the files go.
set -euo pipefail
cd "$(dirname "$0")/.."
W=${WORK:-$PWD/work}; KEY=
DEW=roms/dew_eea_global-ota_full-OS4.0.3.0.XBNEUXM-user-17.0-421e79828d.zip
LAKE=roms/lake_eea_global_images_OS3.0.305.0.WGTEUXM_20261125.0000.00_16.0_eea_1972e7bc14.tgz
stop() { echo "STOP: $*"; exit 1; }
case ${1:-} in "") ;; --adb-key) KEY=${2:-}; [ -f "$KEY" ] || stop "ADB public key not found: $KEY";; *) sed -n 2,5p "$0"; exit 2;; esac
for t in python3 mkfs.erofs fsck.erofs lpmake lpunpack simg2img tar md5sum; do command -v $t >/dev/null || stop "$t is not installed"; done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || stop "Python 3.11 or newer is needed"
[ -f "$DEW" ] && [ -f "$LAKE" ] || stop "put both official ROMs in roms/ without renaming them (see README)"
case $W in /mnt/[a-z]/*) grep -qi microsoft /proc/version && stop "on Windows, keep the project inside WSL (for example in ~), not in $W";; esac
mkdir -p "$W"/{img/dew,img/lake,fs/dew,fs/lake,stock,out}

echo "1/6 Checking the downloads"
md5sum -c - <<< "421e79828d1d9ef8feea3e7b5ae9e81c  $DEW" || stop "damaged download"
md5sum -c - <<< "1972e7bc145a3bc0b42dfc68814a61d9  $LAKE" || stop "damaged download"

echo "2/6 Extracting the official images"
python3 -I scripts/extract_payload.py "$DEW" "$W/img/dew" system system_ext product mi_ext
if [ ! -f "$W/stock/.ok" ]; then
  L=(); for p in vbmeta vbmeta_system vbmeta_vendor boot init_boot vendor_boot dtbo super; do L+=("*/images/$p.img"); done
  tar -xzf "$LAKE" -C "$W/stock" --strip-components=2 --wildcards "${L[@]}"
  (cd "$W/stock" && sha256sum -c --quiet "$OLDPWD/patches/SHA256SUMS.stock") || stop "the stock images do not match"
  touch "$W/stock/.ok"
fi
if [ ! -f "$W/img/lake/.ok" ]; then
  simg2img "$W/stock/super.img" "$W/img/lake/super.raw"
  for p in vendor vendor_dlkm odm_dlkm system_dlkm product; do
    lpunpack -p ${p}_a "$W/img/lake/super.raw" "$W/img/lake" >/dev/null; mv "$W/img/lake/${p}_a.img" "$W/img/lake/$p.img"
  done
  rm "$W/img/lake/super.raw"; touch "$W/img/lake/.ok"
fi

echo "3/6 Unpacking"
for p in dew/product dew/mi_ext lake/vendor lake/product; do
  [ -f "$W/fs/$p.ok" ] && continue
  rm -rf "${W:?}/fs/$p"; fsck.erofs --extract="$W/fs/$p" --no-preserve "$W/img/$p.img" >/dev/null 2>&1 || stop "could not unpack $p"
  touch "$W/fs/$p.ok"
done

echo "4/6 Applying the changes"
python3 -I scripts/make_patches.py "$W" ${KEY:+"$KEY"}
for p in dew/product dew/mi_ext lake/vendor; do n=${p#*/}
  python3 -I scripts/erofs_tool.py rebuild "$W/img/$p.img" "$W/fs/$p" "$W/out/$n.img" "$W/patched/$n.json"
done

echo "5/6 Creating super.img"
A=()
for p in lake/odm_dlkm out/product dew/system lake/system_dlkm dew/system_ext out/vendor lake/vendor_dlkm out/mi_ext; do
  n=${p#*/}; case $p in out/*) f=$W/$p.img;; *) f=$W/img/$p.img;; esac
  s=$(stat -c %s "$f"); [ $((s % 4096)) = 0 ] || stop "$f is not aligned"
  A+=(--partition ${n}_a:readonly:$s:main_a --image ${n}_a="$f" --partition ${n}_b:readonly:0:main_b)
done
rm -f "$W/out/super.img" "$W/out/SHA256SUMS"
lpmake --metadata-size 65536 --metadata-slots 3 --super-name super --device super:8589934592 --virtual-ab \
  --group main_a:8579448832 --group main_b:8579448832 "${A[@]}" --sparse --output "$W/out/super.img" 2>&1 | grep -v '^Invalid sparse' || true
[ -s "$W/out/super.img" ] || stop "lpmake failed"
for p in boot init_boot vendor_boot dtbo vbmeta_system vbmeta_vendor; do cp -f "$W/stock/$p.img" "$W/out/"; done
# Official vbmeta with "verification disabled" set, the same thing fastboot --disable-verity --disable-verification does
python3 -I - "$W/stock/vbmeta.img" "$W/out/vbmeta.img" <<'P'
import sys
b = bytearray(open(sys.argv[1], "rb").read())
if b[:4] != b"AVB0" or b[120:124] != bytes(4):
    sys.exit("STOP: unexpected vbmeta")
b[123] = 3
open(sys.argv[2], "wb").write(b)
P

echo "6/6 Checking the result"
python3 scripts/verify.py "$W"
rm -f "$W"/out/{product,mi_ext,vendor}.img "$W"/out/*.hints
(cd "$W/out" && sha256sum boot.img dtbo.img init_boot.img super.img vbmeta.img vbmeta_system.img vbmeta_vendor.img vendor_boot.img > SHA256SUMS)
echo "Done. The phone has not been touched. Next: bash scripts/flash.sh check"
