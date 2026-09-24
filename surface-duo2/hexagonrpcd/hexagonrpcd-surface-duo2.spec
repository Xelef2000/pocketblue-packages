Name:           hexagonrpcd-surface-duo2
Version:        0.4.0
Release:        1%{?dist}
Summary:        Surface Duo 2 FastRPC and sensor registry testing
License:        GPL-3.0-or-later
URL:            https://github.com/linux-msm/hexagonrpc
ExclusiveArch:  aarch64
Source0:        https://github.com/linux-msm/hexagonrpc/archive/refs/tags/v%{version}.tar.gz#/hexagonrpc-%{version}.tar.gz
Provides:       hexagonrpc = %{version}-%{release}
Conflicts:      hexagonrpc
Provides:       hexagonrpcd = %{version}-%{release}
Conflicts:      hexagonrpcd
Source1:        10-fastrpc.rules
Source2:        fastrpc.sysusers
Patch0:         0000-upstream-v0.4.0-to-pr21.patch
Patch1:         0001-fix-sns_reg_version-path.patch
Patch2:         0002-add-sns-registry-interface.patch
Patch3:         0003-add-sensor-registry-write.patch
Patch4:         0004-retry-final-directory-read-only.patch
Patch5:         0005-complete-registry-and-prearm.patch

BuildRequires:  gcc meson kernel-headers systemd-rpm-macros
%{?sysusers_requires_compat}
%{?systemd_requires}

%description
FastRPC daemon with the upstream PR #21 changes and the Surface Duo 2
sensor registry patches from pmaports. Built from an upstream release. Hardware validation on Fedora is pending.

%package -n hexagonrpc-devel-surface-duo2
Summary:        Development files for the testing FastRPC library
Requires:       %{name}%{?_isa} = %{version}-%{release}
Provides:       hexagonrpc-devel = %{version}-%{release}
Conflicts:      hexagonrpc-devel

%description -n hexagonrpc-devel-surface-duo2
Headers and library linker symlink for the testing FastRPC library.

%prep
%autosetup -n hexagonrpc-%{version} -p1

%build
%meson
%meson_build

%check
%meson_test

%install
%meson_install
mkdir -p %{buildroot}%{_includedir}
cp -a include/libhexagonrpc %{buildroot}%{_includedir}/
if [ "%{_libdir}/systemd/system" != "%{_unitdir}" ]; then
    mkdir -p %{buildroot}%{_unitdir}
    mv %{buildroot}%{_libdir}/systemd/system/*.service %{buildroot}%{_unitdir}/
    rmdir %{buildroot}%{_libdir}/systemd/system %{buildroot}%{_libdir}/systemd
fi
install -Dm644 %{SOURCE1} %{buildroot}%{_udevrulesdir}/10-fastrpc.rules
install -Dm644 %{SOURCE2} %{buildroot}%{_sysusersdir}/fastrpc.conf

%pre
%sysusers_create_compat %{SOURCE2}

%post
%systemd_post hexagonrpcd-adsp-rootpd.service hexagonrpcd-adsp-sensorspd.service hexagonrpcd-sdsp.service

%preun
%systemd_preun hexagonrpcd-adsp-rootpd.service hexagonrpcd-adsp-sensorspd.service hexagonrpcd-sdsp.service

%postun
%systemd_postun_with_restart hexagonrpcd-adsp-rootpd.service hexagonrpcd-adsp-sensorspd.service hexagonrpcd-sdsp.service

%files
%license COPYING
%doc README.md
%{_bindir}/hexagonrpcd
%{_libexecdir}/hexagonrpc/
%{_libdir}/libhexagonrpc.so.*
%{_unitdir}/hexagonrpcd-*.service
%{_udevrulesdir}/10-fastrpc.rules
%{_sysusersdir}/fastrpc.conf
%{_mandir}/man1/hexagonrpcd.1*

%files -n hexagonrpc-devel-surface-duo2
%{_includedir}/libhexagonrpc/
%{_libdir}/libhexagonrpc.so

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev>
- Import the enabled Surface Duo 2 testing recipe as upstream sources plus patches
