#!/usr/bin/env python3
"""Create the patched files and change lists from the ROMs YOU downloaded.

Usage: python3 make_patches.py WORK_FOLDER [ADB_PUBLIC_KEY]
Every edit must match exactly once: with a different ROM version this stops instead of guessing.
"""
import json, os, re, sys

work = os.path.abspath(sys.argv[1])
key = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
here = os.path.dirname(os.path.abspath(__file__))
out = work + "/patched"
os.makedirs(out, exist_ok=True)


def edit(src, name, changes, append=""):
    with open(f"{work}/fs/{src}", encoding="utf-8", newline="") as f:
        text = f.read()
    for old, new in changes:
        if text.count(old) != 1:
            sys.exit(f"STOP: {src}: expected exactly one {old!r}, found {text.count(old)}")
        text = text.replace(old, new)
    with open(f"{out}/{name}", "w", encoding="utf-8", newline="") as f:
        f.write(text + append)
    return f"{out}/{name}"


def save(name, data):
    with open(f"{out}/{name}.json", "w") as f:
        json.dump(data, f, indent=1)


# vendor (14C): Android 17 has no VINTF matrix 6, the lowest one is 7
save("vendor", {"replace": {"/etc/vintf/manifest.xml": edit("lake/vendor/etc/vintf/manifest.xml", "vendor_manifest.xml", [
    ('type="device" target-level="6"', 'type="device" target-level="7"'),
    ('    <kernel target-level="6"/>\n', "")])}})

# mi_ext (15C): device name
save("mi_ext", {"replace": {"/etc/build.prop": edit("dew/mi_ext/etc/build.prop", "mi_ext_build.prop", [
    ("ro.product.mod_device=dew_eea_global", "ro.product.mod_device=lake_eea_global")])}})

# product (15C): performance class, HALs of the 14C, and the 14C's own display/camera files
props = [("ro.config.low_ram.threshold_gb=99\n", ""), ("ro.config.low_ram.version=2\n", "")]
props += [(f"persist.sys.computility.{k}=1\n", f"persist.sys.computility.{k}=5\n") for k in ("cpulevel", "gpulevel")]
props += [(f"persist.sys.computilityV2.{k}=1\n", f"persist.sys.computilityV2.{k}=3\n") for k in ("cpulevel", "gpulevel", "devicelevel")]
with open(here + "/../patches/lake_hidl_hals.xml") as f:
    hals = f.read()
new_keys = """    <!-- New HyperOS 4 keys, same values as the Redmi 15C -->
{}    <bool name="gallery_use_mace">true</bool>
    <integer name="gallery_screenshots_version">1</integer>
    <bool name="support_limit_QRCode_brightness">false</bool>
    <bool name="support_night_wakeup_mode">false</bool>
    <bool name="support_night_wakeup_mode_setting">false</bool>
    <bool name="support_override_drag_policy">false</bool>
    <bool name="override_brightness_policy_enable">true</bool>
</features>"""
feat, like = "/etc/device_features", "/etc/device_features/dew.xml"
product = {
    "replace": {
        "/etc/vintf/compatibility_matrix.xml": edit("dew/product/etc/vintf/compatibility_matrix.xml", "product_matrix.xml",
                                                    [("</compatibility-matrix>", hals + "</compatibility-matrix>")]),
        "/etc/build.prop": edit("dew/product/etc/build.prop", "product_build.prop", props,
                                "persist.sys.usb.config=adb\n" if key else ""),
        **{p: f"{work}/fs/lake/product{p}" for p in (
            "/overlay/DevicesAndroidOverlay.apk", "/overlay/DevicesOverlay.apk", "/overlay/SettingsRroDeviceTypeOverlay.apk",
            "/etc/displayconfig/display_id_4627039422300187648.xml",
            "/etc/displayconfig/multi_factor_thermal_brightness_control.xml",
            "/priv-app/MiuiCamera/MiuiCamera.apk")},
    },
    "add": {
        feat + "/lake.xml": {"like": like, "src": edit(
            "lake/product/etc/device_features/lake.xml", "features.xml", [("</features>", new_keys.format(""))])},
        feat + "/c3n90hz": {"like": feat},
        feat + "/c3n90hz/lake.xml": {"like": like, "src": edit(
            "lake/product/etc/device_features/c3n90hz/lake.xml", "features_c3n90hz.xml",
            [("</features>", new_keys.format('    <bool name="support_manual_dimming">true</bool>\n'))])},
    },
    # The 15C updater could offer an OTA with another phone's bootloader. The camera's oat belongs to the replaced APK.
    "remove": ["/app/Updater", "/priv-app/MiuiCamera/oat"],
}
if key:
    with open(key) as f:
        if not re.match(r"[A-Za-z0-9+/=]{300,}(\s|$)", f.read()):
            sys.exit("STOP: that is not an ADB public key (use ~/.android/adbkey.pub, never adbkey)")
    product["add"]["/etc/security/adb_keys"] = {"src": key, "like": like, "selinux": "u:object_r:adb_keys_file:s0"}
save("product", product)
print("Patches ready in", out)
