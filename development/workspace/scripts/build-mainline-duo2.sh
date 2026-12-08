#!/usr/bin/env bash
# Reproducibly build the pinned upstream Linux Image and Surface Duo 2 DTB.
set -euo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
kernel_source=${KERNEL_SOURCE:-"$repo_root/linux-mainline-clean"}
kernel_output=${KERNEL_OUTPUT:-"$repo_root/out/linux-mainline-duo2"}
kernel_commit=2f1baf1fc8929e6c48370be543ad028ac7ad4131
kernel_cc=${KERNEL_CC:?Set KERNEL_CC to an unwrapped Clang binary.}
kernel_ld=${KERNEL_LD:?Set KERNEL_LD to an AArch64-capable lld binary.}
kernel_jobs=${KERNEL_JOBS:-$(nproc)}

test "$(git -C "$kernel_source" rev-parse HEAD)" = "$kernel_commit"

make -C "$kernel_source" O="$kernel_output" ARCH=arm64 \
  CC="$kernel_cc" LD="$kernel_ld" \
  AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip \
  defconfig

"$kernel_source/scripts/kconfig/merge_config.sh" -m -O "$kernel_output" \
  "$kernel_output/.config" "$repo_root/config/duo2-debug.config"
# This pinned tree can gain newly visible Kconfig symbols. Select their upstream
# defaults deterministically without opening an interactive config prompt.
make -C "$kernel_source" O="$kernel_output" ARCH=arm64 \
  CC="$kernel_cc" LD="$kernel_ld" \
  AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip \
  olddefconfig

make -C "$kernel_source" O="$kernel_output" ARCH=arm64 -j"$kernel_jobs" \
  CC="$kernel_cc" LD="$kernel_ld" \
  AR=llvm-ar NM=llvm-nm OBJCOPY=llvm-objcopy OBJDUMP=llvm-objdump STRIP=llvm-strip \
  Image qcom/sm8350-microsoft-surface-duo2.dtb

sha256sum \
  "$kernel_output/arch/arm64/boot/Image" \
  "$kernel_output/arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dtb"
