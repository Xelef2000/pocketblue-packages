# Preserve the accepted Alpine patch stack, whose context needs patch fuzz.
%global _default_patch_fuzz 2
Name:           iptsd-surface-duo2
Version:        3.1.0
Release:        33%{?dist}
Summary:        Surface Duo 2 touch and pen processing daemon
License:        GPL-2.0-or-later AND BSD-3-Clause
URL:            https://github.com/linux-surface/iptsd
Source0:        https://github.com/linux-surface/iptsd/archive/refs/tags/v%{version}.tar.gz#/iptsd-%{version}.tar.gz
Source1:        https://github.com/CLIUtils/CLI11/archive/refs/tags/v2.6.1.tar.gz#/CLI11-2.6.1.tar.gz
Source2:        d6-writing-filter.hpp
Source3:        d6-pen-owner.hpp
Source4:        d6-secondary-tilt.hpp
Source5:        d6-button-filter.hpp
Source6:        d6-edge-filter.hpp
Source7:        d6-mpp2-boundary.hpp
Source8:        d6-corner-filter.hpp
Source9:        surface-duo2.conf
Source10:       SHA512SUMS
Patch0:         0001-ipts-accept-surface-duo-2-d6-dft-reports.patch
Patch1:         0002-dft-map-surface-duo-2-dual-panel-coordinates.patch
Patch2:         0003-d6-run-one-heatmap-pipeline-per-panel.patch
Patch3:         0004-d6-swap-touch-coordinates.patch
Patch4:         0007-detector-use-boundary-centroids.patch
Patch5:         0008-d6-calibrate-boundary-centroid-coordinates.patch
Patch6:         0009-d6-split-pen-worker.patch
Patch7:         0010-d6-cross-worker-palm-rejection.patch
Patch8:         0011-d6-advertise-combined-pen-width.patch
Patch9:         0012-d6-calibrate-pen-coordinate-curves.patch
Patch10:         0013-d6-confirm-side-button-press.patch
Patch11:         0014-d6-reject-off-frequency-side-button.patch
Patch12:         0015-d6-use-horizontal-cell-centres.patch
Patch13:         0016-d6-stabilize-horizontal-boundaries.patch
Patch14:         0017-d6-reference-horizontal-signal-peak.patch
Patch15:         0018-d6-use-mpp2-boundary-position.patch
Patch16:         0019-d6-reference-vertical-signal-peak.patch
Patch17:         0020-d6-use-mpp2-vertical-boundary.patch
Patch18:         0021-d6-filter-corner-coordinates.patch
Patch19:         0022-d6-clear-stale-tilt.patch
Patch20:         0023-d6-secondary-tilt-fallback.patch
Patch21:         0024-d6-reduce-right-edge-extrapolation.patch
Patch22:         0025-d6-reduce-bottom-edge-extrapolation.patch
Patch23:         0026-d6-isolate-panel-pen-streams.patch
Patch24:         0027-d6-smooth-contact-coordinates.patch
ExclusiveArch:  aarch64
BuildRequires:  gcc-c++ meson ninja-build cmake
BuildRequires:  eigen3-devel fmt-devel spdlog-devel inih-devel guidelines-support-library-devel
BuildRequires:  pkgconfig(systemd) pkgconfig(udev)
BuildRequires:  systemd-rpm-macros
Requires:       systemd systemd-udev
Provides:       iptsd = %{version}-%{release}
Provides:       bundled(CLI11) = 2.6.1
Conflicts:      iptsd

%description
The accepted pmOS Duo 2 iptsd 3.1.0-r33 patch set, repackaged for Fedora.
Includes separate panel streams, palm rejection and pen filtering.
Device service orchestration and compositor mapping belong to the separate
device integration package. This RPM alone is not a complete input setup.

%prep
(cd %{_sourcedir} && sha512sum -c %{SOURCE10})
%autosetup -p1 -n iptsd-%{version}
tar -xf %{SOURCE1} -C subprojects
install -m644 %{SOURCE2} src/core/generic/d6-writing-filter.hpp
install -m644 %{SOURCE3} src/core/generic/d6-pen-owner.hpp
install -m644 %{SOURCE4} src/core/generic/d6-secondary-tilt.hpp
install -m644 %{SOURCE5} src/apps/daemon/d6-button-filter.hpp
install -m644 %{SOURCE6} src/core/generic/d6-edge-filter.hpp
install -m644 %{SOURCE7} src/core/generic/d6-mpp2-boundary.hpp
install -m644 %{SOURCE8} src/core/generic/d6-corner-filter.hpp

%build
%meson --wrap-mode=nodownload -Ddebug_tools=calibrate,dump -Dservice_manager=systemd
%meson_build

%install
%meson_install
install -Dm644 %{SOURCE9} %{buildroot}%{_datadir}/iptsd/surface-duo2.conf

%check
%meson_test

%files
%license LICENSE
%license subprojects/CLI11-2.6.1/LICENSE
%{_bindir}/iptsd*
%{_datadir}/iptsd
%{_unitdir}/iptsd@.service
%{_udevrulesdir}/50-iptsd.rules
%config(noreplace) %{_sysconfdir}/iptsd.conf
%dir %{_sysconfdir}/iptsd.d

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 3.1.0-33
- Port the accepted Duo 2 r33 input patch set
