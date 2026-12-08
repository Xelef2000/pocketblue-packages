# Android ↔ pmOS transition procedure

This procedure was exercised on the 128 GB Surface Duo 2 on 2026-08-15.  The
bootloader is unlocked.  Do **not** flash Qualcomm firmware partitions or use
an unsigned Firehose programmer.  Every normal recovery step below retains
Fastboot access.

The stock OTA used here is `ota_c1-12-customer_2023.501.541` in `Recovery/`.
Its extracted images are in
`/home/felix/Documents/Projects/ubtouch/ota_c1-12-customer_2023.501.541/extracted_20251027_094522/`.
The WOA partition-layout basis is the [Surface Duo 2 uninstall guide](https://github.com/WOA-Project/SurfaceDuo-Guides/blob/main/Install/Uninstall-SurfaceDuo2.md).

## Preserve pmOS before restoring Android

Boot temporary TWRP (`fastboot boot surfaceduo2-twrp.img`), then make host-side
copies of `boot_a`, `pmOS-ESP`, and the mounted `pmOS-root`.  The verified
copies from this transition are under `artifacts/pre-android-restore/`:

- `boot_a-project-mu.img.gz` — Project Mu boot image;
- `pmOS-ESP.img.gz` — exact 2 GiB ESP image;
- `pmOS-root-files.tar.gz` — root filesystem archive.

`pmOS-ESP` and `pmOS-root` are partitions 8 and 9.  They occupy the Android
`userdata` region, so restoring Android necessarily removes them.

## Restore bootable Android on slot A

1. Boot TWRP temporarily and run `setenforce 0`.
2. Use the WOA-provided static ARM `parted` binary.  Confirm that only
   `pmOS-ESP` (8) and `pmOS-root` (9) follow `vm-data` (7); do not proceed if
   any Android-owned partition appears there.
3. On this 128 GB device, recreate Android userdata:

   ```sh
   /sbin/parted -s /dev/block/sda rm 9 rm 8 \
     mkpart userdata ext4 401MB 110GB
   mke2fs -t ext4 -F -L userdata /dev/block/sda8
   ```

   `parted` reports this as roughly `382MiB` through `105280MiB`; the alignment
   warning is expected for the vendor layout.
4. Reboot to Fastboot.  Restore the stock A boot chain from the matching OTA,
   then select A:

   ```sh
   fastboot flash boot_a boot.img
   fastboot flash vendor_boot_a vendor_boot.img
   fastboot flash dtbo_a dtbo.img
   fastboot flash vbmeta_a vbmeta.img
   fastboot flash vbmeta_system_a vbmeta_system.img
   fastboot set_active a
   fastboot reboot
   ```

   This overwrites Project Mu in `boot_a`, deliberately.  It was sufficient to
   boot Android setup on this device because stock `super` slot A was intact.
   The virtual-A/B B logical partitions were empty and should not be selected.

## Return to Project Mu and pmOS

1. Reboot to Fastboot and restore the saved Project Mu image to `boot_a`:

   ```sh
   gzip -dc artifacts/pre-android-restore/boot_a-project-mu.img.gz > /tmp/duo2-project-mu.img
   fastboot flash boot_a /tmp/duo2-project-mu.img
   fastboot set_active a
   fastboot boot surfaceduo2-twrp.img
   ```

2. In TWRP, recreate the two pmOS partitions with the exact saved sector
   boundaries.  Decimal MB endpoints are **not** sufficient: `parted` rounded
   them and produced an ESP 212 KiB smaller than the 2 GiB backup image.

   ```sh
   /sbin/parted -s /dev/block/sda rm 8 \
     mkpart pmOS-ESP fat32 97836s 622123s \
     set 8 esp on \
     mkpart pmOS-root ext4 622124s 26951674s
   mke2fs -t ext4 -F -L pmOS-root /dev/block/sda9
   ```

   Verify `sda8` is exactly 2,147,483,648 bytes before restoring its raw image.

3. Restore the ESP byte-for-byte and restore the root archive as root.  The
   archive may be pushed to TWRP `/tmp` first; that tmpfs has sufficient space.

   ```sh
   gzip -dc artifacts/pre-android-restore/pmOS-ESP.img.gz | \
     adb exec-in dd of=/dev/block/by-name/pmOS-ESP bs=4M
   adb push artifacts/pre-android-restore/pmOS-root-files.tar.gz /tmp/
   adb shell 'mkdir -p /mnt/pmos-root && mount -t ext4 /dev/block/by-name/pmOS-root /mnt/pmos-root && tar -C /mnt/pmos-root -xzf /tmp/pmOS-root-files.tar.gz && sync && umount /mnt/pmos-root'
   ```

4. `adb reboot`.  Project Mu should load the restored ESP and boot pmOS.  If it
   does not, Fastboot remains available; re-enter TWRP with a temporary boot
   and inspect or restore the ESP before changing any other partition.
