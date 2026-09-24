%global _default_patch_fuzz 2
Name:           iio-sensor-proxy-surface-duo2
Version:        3.9
Release:        1%{?dist}
Summary:        Surface Duo 2 sensor discovery and rotation testing
License:        GPL-3.0-or-later
URL:            https://gitlab.freedesktop.org/hadess/iio-sensor-proxy
ExclusiveArch:  aarch64
Source0:        %{url}/-/archive/%{version}/iio-sensor-proxy-%{version}.tar.gz
Provides:       iio-sensor-proxy = %{version}-%{release}
Conflicts:      iio-sensor-proxy
Patch0:         0001-broadcast-capabilities-and-retry-accel-open.patch
Patch1:         0002-reuse-discovered-ssc-sensors.patch
Patch2:         0003-rearm-claimed-sensors-on-sigusr1.patch

BuildRequires:  gcc meson systemd-rpm-macros libssc-devel >= 0.4.4-2
BuildRequires:  pkgconfig(udev) pkgconfig(systemd) pkgconfig(gio-2.0)
BuildRequires:  pkgconfig(gudev-1.0) pkgconfig(polkit-gobject-1)
Requires:       dbus
Requires:       libssc >= 0.4.4-2
%{?systemd_requires}

%description
IIO to D-Bus proxy with SSC capability broadcasts, accelerometer retries
and stream rearming after resume. A migration candidate built from recovered
patches, not a verified reproduction of the phone's installed r60 package.

%prep
%autosetup -n iio-sensor-proxy-%{version} -p1

%build
%meson -Dssc-support=enabled -Dgtk_doc=false -Dgtk-tests=false -Dtests=false \
    -Dsystemdsystemunitdir=%{_unitdir} -Dudevrulesdir=%{_udevrulesdir}
%meson_build

%install
%meson_install

%post
%systemd_post iio-sensor-proxy.service

%preun
%systemd_preun iio-sensor-proxy.service

%postun
%systemd_postun_with_restart iio-sensor-proxy.service

%files
%license COPYING
%doc README.md
%{_bindir}/monitor-sensor
%{_libexecdir}/iio-sensor-proxy
%{_unitdir}/iio-sensor-proxy.service
%{_udevrulesdir}/*-iio-sensor-proxy.rules
%{_datadir}/dbus-1/system.d/net.hadess.SensorProxy.conf
%{_datadir}/polkit-1/actions/net.hadess.SensorProxy.policy

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev>
- Port recovered SSC discovery and resume patches
