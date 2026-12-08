%global commit 2f1baf1fc8929e6c48370be543ad028ac7ad4131
%global kver 7.2.0-rc7-duo2-pb4
%global debug_package %{nil}

Name:           kernel-surface-duo2
Version:        7.2~rc7
Release:        4%{?dist}
Summary:        Reconstructed Surface Duo 2 kernel test candidate
License:        GPL-2.0-only
URL:            https://github.com/Xelef2000/pocketblue-packages
ExclusiveArch:  aarch64
Source0:        https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/snapshot/linux-%{commit}.tar.gz
Source1:        candidate.patch
Source2:        kernel-r69.config
Source3:        fedora.config
Source4:        qcom-ssc-hinge-iio.c
Source5:        hinge.Makefile
Source6:        SHA512SUMS
Source7:        README.md
Source8:        0028-spi-hid-defer-probe-irq.patch
BuildRequires:  gcc make binutils bison flex bc perl-interpreter patch coreutils
BuildRequires:  openssl-devel elfutils-libelf-devel python3 kmod tar xz
Requires:       kmod
# Do not advertise the generic kernel provider until boot integration exists.

%description
Explicitly reconstructed candidate, not a reproduction of the pmOS r69 binary.
Includes a matching DTB and hinge bridge module. Installs versioned payloads
only: no initramfs generation, bootloader modification or automatic deployment.
Project Mu boot integration must be validated separately before phone use.

%prep
(cd %{_sourcedir} && sha512sum -c %{SOURCE6})
%setup -q -n linux-%{commit}
patch --batch --forward --fuzz=0 -p1 < %{SOURCE1}
patch --batch --forward --fuzz=0 -p1 < %{SOURCE8}
mkdir -p hinge
cp %{SOURCE4} hinge/qcom-ssc-hinge-iio.c
cp %{SOURCE5} hinge/Makefile
cp %{SOURCE7} POCKETBLUE-README.md
scripts/kconfig/merge_config.sh -m %{SOURCE2} %{SOURCE3}
make ARCH=arm64 olddefconfig

%build
unset CFLAGS CXXFLAGS CPPFLAGS LDFLAGS
make ARCH=arm64 KBUILD_BUILD_USER=pocketblue KBUILD_BUILD_HOST=builder \
  %{?_smp_mflags} Image modules qcom/sm8350-microsoft-surface-duo2.dtb
make ARCH=arm64 M="$PWD/hinge" %{?_smp_mflags} modules

%check
test "$(make -s ARCH=arm64 kernelrelease)" = "%{kver}"
grep -qx 'CONFIG_SECURITY_SELINUX=y' .config
grep -qx 'CONFIG_DRM_PANEL_MICROSOFT_ELGIN=y' .config
grep -qx 'CONFIG_SPI_HID=y' .config
grep -qx 'CONFIG_OVERLAY_FS=y' .config
grep -qx 'CONFIG_NFT_FIB_INET=m' .config
test -s net/netfilter/nft_fib_inet.ko
grep -qx 'CONFIG_NF_CONNTRACK_NETBIOS_NS=m' .config
test -s net/netfilter/nf_conntrack_netbios_ns.ko
test -s arch/arm64/boot/Image
test -s arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dtb
test -s hinge/qcom-ssc-hinge-iio.ko

%install
make ARCH=arm64 modules_install INSTALL_MOD_PATH=%{buildroot}/usr INSTALL_MOD_STRIP=1 DEPMOD=true
make ARCH=arm64 M="$PWD/hinge" modules_install INSTALL_MOD_PATH=%{buildroot}/usr INSTALL_MOD_STRIP=1 DEPMOD=true
# Remove only build-tree symlinks inside this package's freshly created root.
rm -f %{buildroot}/usr/lib/modules/%{kver}/build %{buildroot}/usr/lib/modules/%{kver}/source
install -m644 arch/arm64/boot/Image %{buildroot}/usr/lib/modules/%{kver}/vmlinuz
install -m644 .config %{buildroot}/usr/lib/modules/%{kver}/config
install -m644 System.map %{buildroot}/usr/lib/modules/%{kver}/System.map
install -m644 arch/arm64/boot/dts/qcom/sm8350-microsoft-surface-duo2.dtb %{buildroot}/usr/lib/modules/%{kver}/devicetree
ln -s devicetree %{buildroot}/usr/lib/modules/%{kver}/dtb
depmod -b %{buildroot}/usr %{kver}

%files
%license COPYING
%doc POCKETBLUE-README.md
/usr/lib/modules/%{kver}/

%changelog
* Mon Sep 28 2026 Felix <felix@niederer.dev> - 7.2~rc7-4
- Defer SPI-HID probe IRQ handling until reset release for boot testing
* Wed Sep 23 2026 Felix <felix@niederer.dev> - 7.2~rc7-3
- Enable the NetBIOS helper required by the FedoraWorkstation firewall zone
* Wed Sep 23 2026 Felix <felix@niederer.dev> - 7.2~rc7-2
- Enable inet FIB expressions required by firewalld
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 7.2~rc7-1
- Reconstruct an explicitly versioned Fedora test candidate
