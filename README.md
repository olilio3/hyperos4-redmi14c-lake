# HyperOS 4 for the Redmi 14C 4G (`lake`)

**English** · [Español](README.es.md)

Unofficial port of **HyperOS 4 (Android 17)** to the Redmi 14C 4G, which Xiaomi left out of its global HyperOS 4 schedule.

It takes the system from the Redmi 15C 4G (`dew`, same Helio G81 family) and keeps the kernel and drivers of the 14C.

> [!IMPORTANT]
> **There is no ready-made ROM to download here.** This repository has scripts and instructions only. You download two official ROMs from Xiaomi's servers and your PC builds the image. No Xiaomi files are redistributed.

> [!WARNING]
> - **Installing it erases everything on the phone.**
> - It has been tested on **one phone**: Redmi 14C 4G, model **2409BRN2CY**, European version, 8 GB of RAM. Other `lake` phones, such as the POCO C75, are untested.
> - A mistake while flashing can leave a phone unusable, and this model has no known home rescue if its preloader is damaged. You do this at your own risk.
> - Not affiliated with or endorsed by Xiaomi.

## What works

| Feature | Status |
|---|---|
| Touch, screen rotation, animations | ✅ Works |
| Wi-Fi, Bluetooth, location | ✅ Works |
| SIM and mobile data (LTE) | ✅ Works |
| Speaker and microphone | ✅ Works |
| Fingerprint | ✅ Works |
| Camera | ✅ Works, with the 14C's own camera app |
| SELinux enforcing, encryption | ✅ Active |
| 60 / 90 Hz | ✅ Used. 120 Hz is listed, not tested |
| Phone calls | ❓ Not confirmed |
| NFC payments, Alipay/WeChat-style payments, FIDO | ❓ Not tested; some may not work |
| Automatic brightness | ❓ Not confirmed; it uses the 15C's curve |
| System updates (OTA) | ❌ Removed on purpose: they are for another phone |

**What was tested, exactly:** the port runs daily on that phone. That installation was built with the same changes plus the optional USB key and one extra setting that made no difference, and was updated over an earlier version. A clean install of the image these scripts produce by default has been verified on the PC, but not flashed yet.

**Known problem:** if you interrupt an app's opening animation and close it again, the launcher can stutter for a moment.

## What you need

- A **Redmi 14C 4G** that identifies itself as `lake`, with its bootloader **unlocked**.
- A PC with **Linux**, or **Windows 11 / Windows 10 (version 2004 or newer)**, with about **60 GB** free (on drive `C:` in Windows) and a good USB cable.
- I built and installed it on Arch-based Linux. **The Windows method uses the same tools, but nobody has tried it on a real Windows PC yet.** Other Linux distributions are untested too.
- Battery at **60 % or more**.
- A **full backup** of your photos, chats and files, stored **outside** the phone.
- Your Google and Xiaomi account passwords. The phone may ask for them after the wipe.

## Step by step

### 1. Install the tools on the PC

<details open>
<summary><b>Windows</b></summary>

The image is built inside **WSL2**, the Linux that comes with Windows. The phone is flashed with Google's normal Windows tools.

1. Open **PowerShell as administrator** and run this. Restart the PC if it asks:

   ```powershell
   wsl --install -d archlinux
   ```

   If it says it doesn't know that option or distribution, run `wsl --update` and try again.

2. Download [Google's platform-tools for Windows](https://developer.android.com/tools/releases/platform-tools) and unzip the file directly in `C:\`. This file must exist: `C:\platform-tools\fastboot.exe`.

3. Open **Arch Linux** from the Start menu. In that window, run:

   ```bash
   pacman -Syu --needed erofs-utils android-tools python git
   ```

   ```bash
   cd ~
   ```

**From here on, run every command in the Arch Linux window**, except those starting with `adb`. Run those in PowerShell, after entering the tools folder:

```powershell
cd C:\platform-tools; Set-Alias adb .\adb.exe
```

Keep the project inside Arch Linux, not in `C:\Users`: Windows folders don't keep Linux permissions.
</details>

<details>
<summary><b>Linux</b></summary>

On Arch, CachyOS, Manjaro or similar:

```bash
sudo pacman -S --needed android-tools erofs-utils python git
```

On other distributions you need `adb`, `fastboot`, `lpmake`, `lpunpack`, `simg2img`, `mkfs.erofs` / `fsck.erofs` (I used erofs-utils 1.9.4) and Python 3.11 or newer.
</details>

### 2. Check your phone

In **Settings → About phone**, check the model. Then enable USB debugging: tap the OS version 7 times, and go to **Settings → Additional settings → Developer options → USB debugging**. Connect the phone and accept the message on its screen.

```bash
adb shell getprop ro.product.device
```

It must answer `lake`. If it says anything else, stop here.

### 3. Unlock the bootloader

If it is already unlocked, go to step 4.

Unlocking is done through Xiaomi's official process: request permission in the **Xiaomi Community** app and then use Xiaomi's **Mi Unlock** tool. Xiaomi sets the requirements and the waiting time. **Unlocking also erases the phone.**

> [!CAUTION]
> Never lock the bootloader again while the port is installed. The phone may stop booting.

### 4. Download this project and the two ROMs

```bash
git clone https://github.com/olilio3/hyperos4-redmi14c-lake.git
```

```bash
cd hyperos4-redmi14c-lake && mkdir -p roms
```

Redmi 15C, HyperOS 4 (5.5 GB):

```bash
curl -fL -C - --output-dir roms -O https://cdnorg.d.miui.com/OS4.0.3.0.XBNEUXM/dew_eea_global-ota_full-OS4.0.3.0.XBNEUXM-user-17.0-421e79828d.zip
```

Redmi 14C, HyperOS 3 (6.9 GB). It is also your way back:

```bash
curl -fL -C - --output-dir roms -O https://cdnorg.d.miui.com/OS3.0.305.0.WGTEUXM/lake_eea_global_images_OS3.0.305.0.WGTEUXM_20261125.0000.00_16.0_eea_1972e7bc14.tgz
```

Don't rename or unpack them. If a download is cut off, run the same command again and it continues. Use exactly these versions: with any other, the build stops.

> [!CAUTION]
> Never run the `flash_all` scripts that come inside Xiaomi's ROMs. They also write the bootloader, and `flash_all_lock` locks it again. **Never flash the 15C's ROM on a 14C.**

### 5. Build the image

This step doesn't touch the phone.

```bash
bash scripts/build.sh
```

It checks the downloads, builds the image, unpacks the result and confirms that only the intended files changed. It must end with `Everything matches` and `Done`.

<details>
<summary>Optional: USB access from the first boot</summary>

If you want to read the logs when something fails, build it with your PC's public key:

```bash
bash scripts/build.sh --adb-key ~/.android/adbkey.pub
```

On Windows, the key is at `/mnt/c/Users/YOUR_USER/.android/adbkey.pub`.

That image gives your PC USB debugging access without asking. **Don't share it.**
</details>

### 6. Put the phone in fastboot mode

Turn it off. Hold **volume down + power** until you see FASTBOOT, and connect it to the PC. Then:

```bash
bash scripts/flash.sh check
```

It only reads. It must say `All correct`. If it says `STOP`, don't force it: the message gives the reason.

> **If `fastboot` can't see the phone**, try another cable or port.
> - **Windows:** open **Device Manager** with the phone in fastboot. If it shows up with a warning sign, install the [Google USB driver](https://developer.android.com/studio/run/win-usb): right-click the phone → **Update driver** → **Browse my computer** and choose the driver folder.
> - **Linux:** some distributions also need the Android udev rules.

### 7. Install

> [!CAUTION]
> **This erases everything on the phone.** Check your backup first. Don't unplug the cable until it finishes.

```bash
bash scripts/flash.sh port ERASE-MY-DATA
```

It takes about 5 minutes on Linux. On Windows it can take longer, because it first checks that Windows reads every image correctly. The phone then restarts by itself, and **the first boot can take up to 15 minutes**. It is normal for it to look stuck on the logo.

### 8. After the first boot

Set up the phone and check calls, camera, fingerprint and sound before restoring your things.

**If you see no animations**, the phone may be classified as low-end. Turn on USB debugging and also **USB debugging (Security settings)**, then run:

```bash
adb shell settings put system deviceLevelList v:1,c:3,g:3
```

```bash
adb reboot
```

## Go back to the official system

This installs the official HyperOS 3 and **erases everything**. With the phone in fastboot mode:

```bash
bash scripts/flash.sh stock ERASE-MY-DATA
```

I tested this before installing the port. Keep the `work` folder: you need it to go back.

## If something goes wrong

| What happens | What to do |
|---|---|
| The build stops at the download check | Delete that file and download it again |
| `STOP: … anti-rollback level` | Your phone has newer firmware than these ROMs allow. Don't continue |
| `STOP: the active slot is not a` | Don't change the slot by hand. The other one can hold old firmware |
| `STOP: Windows does not read …` | Nothing was written. Run `wsl --shutdown` in PowerShell, open Arch Linux again and retry |
| `pacman` complains about keys in WSL | Run `pacman-key --init`, then `pacman-key --populate`, and try again |
| A write fails halfway | Leave the phone in fastboot and plugged in, change cable or port, and run the same command again |
| More than 15 minutes on the logo | Hold **volume down + power** to return to fastboot, then go back to the official system |

If you open an [issue](../../issues), say your exact model, the step and the full message. **Never upload copies of `nvram`, `nvdata` or `persist`, or screenshots showing your IMEI.**

## Root (optional)

The port works without root. If you want it, the official [KernelSU guide](https://kernelsu.org/guide/installation.html) explains how to patch `init_boot`:

- The file to patch is `work/out/init_boot.img`.
- The kernel version (KMI) is `android15-6.6`.
- Write it only to `init_boot_a`. To remove root, flash the original file back.

Banking and payment apps may stop working.

## How it works

| Comes from | Partitions |
|---|---|
| Redmi 15C, HyperOS 4 (`OS4.0.3.0.XBNEUXM`) | `system`, `system_ext`, `product`, `mi_ext` |
| Redmi 14C, HyperOS 3 (`OS3.0.305.0.WGTEUXM`) | `boot`, `init_boot`, `vendor_boot`, `dtbo`, `vendor`, `vendor_dlkm`, `odm_dlkm`, `system_dlkm` |

`system` and `system_ext` are left untouched. The changes are few:

- **`vendor`**: the VINTF level goes from 6 to 7, because Android 17 no longer includes level 6.
- **`product`**: declares the 14C's own hardware services; uses its display settings, device overlays and camera app; raises the performance class so animations are shown; removes the updater.
- **`mi_ext`**: device name.

Everything is in [`scripts/make_patches.py`](scripts/make_patches.py). `flash.sh` never writes the preloader, `lk`, modem, `nvram`, `persist` or slot B.

## Credits and license

- Research that helped: [rianprei/poco-c75-lake-kernel](https://github.com/rianprei/poco-c75-lake-kernel), [Faaaliskas/android_device_xiaomi_lake-pond](https://github.com/Faaaliskas/android_device_xiaomi_lake-pond) and [TeamWin/android_device_xiaomi_lake](https://github.com/TeamWin/android_device_xiaomi_lake).
- Built with the help of AI (Claude) and tested on a real phone.
- The scripts are under the [Apache 2.0 license](LICENSE). HyperOS and its files belong to Xiaomi and are not included.
