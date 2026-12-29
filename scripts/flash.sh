#!/bin/bash
# Install the port, or go back to the official system, on slot _a.
# Usage: bash scripts/flash.sh check                     only reads
#        bash scripts/flash.sh stock|port ERASE-MY-DATA  ERASES EVERYTHING on the phone
#        bash scripts/flash.sh update                    port already installed: writes only super, keeps the data
# DRY_RUN=1 prints the writing commands without running them.
# Never touches preloader, lk, tee, modem, seccfg, nvram, persist, misc or slot _b. Never relocks the bootloader.
cd "$(dirname "$0")/.." || exit 1
R=$PWD; W=${WORK:-$PWD/work}; FB=${FASTBOOT:-fastboot}; WIN=
# On Windows this runs inside WSL2 and uses the Windows fastboot, because WSL cannot see USB devices
if grep -qi microsoft "${PROC_VERSION:-/proc/version}"; then
  WIN=1; FB=${FASTBOOT:-/mnt/c/platform-tools/fastboot.exe}
  [ -f "$FB" ] || { echo "STOP: $FB not found. Unzip Google's platform-tools in C:\\platform-tools (see README)."; exit 1; }
fi
img() { if [ -n "$WIN" ]; then wslpath -w "$1"; else echo "$1"; fi; }
stop() { echo "STOP: $*. Nothing else will be run."; exit 1; }
var() { timeout 10 "$FB" getvar "$1" 2>&1 | sed -n "s/^$1: *//p" | tr -d '\r' | head -1; }
write() { echo "+ fastboot $*"; [ -n "$DRY_RUN" ] || "$FB" "$@" || stop "failed: fastboot $*. Leave the phone in fastboot and plugged in"; }

mode=$1
case $mode in
  check) ;;
  stock) D=$W/stock; S=$R/patches/SHA256SUMS.stock;;
  port|update) D=$W/out; S=$W/out/SHA256SUMS;;
  *) sed -n 2,5p "$0"; exit 2;;
esac
case $mode in stock|port) [ "$2" = ERASE-MY-DATA ] || stop "add ERASE-MY-DATA as the second argument";; esac
if [ $mode != check ]; then
  echo "Checking the images..."; (cd "$D" && sha256sum -c --quiet "$S") || stop "an image is missing or does not match"
  if [ -n "$WIN" ]; then
    echo "Checking that Windows reads the same images..."
    while read -r h n; do
      n=${n#\*}; [ $mode = update ] && [ $n != super.img ] && continue
      f=$(img "$D/$n") || stop "wslpath failed for $n"
      g=$(powershell.exe -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '${f//\'/\'\'}').Hash" </dev/null | tr -d '\r\n' | tr A-F a-f)
      [ "$g" = "$h" ] || stop "Windows does not read $n correctly"
    done < "$S"
  fi
fi
[ "$("$FB" devices | tr -d '\r' | grep -c .)" = 1 ] || stop "exactly one phone must be connected in fastboot"
p=$(var product); u=$(var unlocked); s=$(var current-slot); z=$(var partition-size:super); m=$(var snapshot-update-status); a=$(var anti)
echo "product=$p unlocked=$u slot=$s super=$z update=${m:-no data} anti=${a:-no data} voltage=$(var battery-voltage) battery_ok=$(var battery-soc-ok)"
[ "$p" = lake ] || stop "this is not a lake"
[ "$u" = yes ] || stop "the bootloader is not unlocked"
[ "${s#_}" = a ] || stop "the active slot is not a"
[[ $z =~ ^(0x)?[0-9a-fA-F]+$ ]] && [ $((16#${z#0x})) = 8589934592 ] || stop "unexpected super size"
[[ $a =~ ^[0-9]+$ ]] || stop "could not read the anti-rollback level"
[ "$a" -le 1 ] || stop "anti-rollback level $a is higher than the 1 these ROMs allow"
case $m in ""|none) ;; *) stop "a system update is half finished";; esac
[ $mode = check ] && { echo "All correct. Nothing was written."; exit 0; }
[ $mode = update ] && { write flash super "$(img "$D/super.img")"; write reboot; echo "Finished. Data kept."; exit 0; }

for x in vbmeta vbmeta_system vbmeta_vendor boot init_boot vendor_boot dtbo; do write flash ${x}_a "$(img "$D/$x.img")"; done
write flash super "$(img "$D/super.img")"
for x in metadata md_udc userdata; do write erase $x; done
write reboot
echo "Finished: $mode. The first boot can take up to 15 minutes."
