Name:           surface-duo2-sensors
Version:        0.1
Release:        2%{?dist}
Summary:        Gated Surface Duo 2 sensor service integration
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        surface-duo2-slpi.service
Source1:        surface-duo2-remoteproc-state
Source2:        surface-duo2-identify
Source3:        iio-sensor-proxy.conf
Source4:        ssc-hinge-iio.conf
Source5:        99-surface-duo2-sensors.rules
Source6:        README.md
Source7:        surface-duo2-sensors.cil
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros
%selinux_requires_min
Requires:       python3 systemd-udev
Requires:       hexagonrpcd-surface-duo2 >= 0.4.0-1
Requires:       iio-sensor-proxy-surface-duo2 >= 3.9-1
Requires:       libssc >= 0.4.4-2
Requires:       ssc-hinge-iio >= 0.1-1
Requires:       surface-duo2-sensor-state >= 0.1-1

%description
Experimental service ordering, registry storage and device-scoped sensor rules
for the Pocketblue Duo 2 port. Sensor services refuse activation unless an
administrator creates the explicit testing marker described in the README.
No firmware, kernel or suspend integration is provided by this package.

%prep
%setup -q -c -T
cp %{SOURCE6} .

%build

%install
install -Dm644 %{SOURCE0} %{buildroot}%{_unitdir}/surface-duo2-slpi.service
install -Dm755 %{SOURCE1} %{buildroot}%{_libexecdir}/surface-duo2-remoteproc-state
install -Dm755 %{SOURCE2} %{buildroot}%{_libexecdir}/surface-duo2-identify
install -Dm644 %{SOURCE3} %{buildroot}%{_unitdir}/iio-sensor-proxy.service.d/duo2.conf
install -Dm644 %{SOURCE4} %{buildroot}%{_unitdir}/ssc-hinge-iio.service.d/duo2.conf
install -Dm644 %{SOURCE5} %{buildroot}%{_udevrulesdir}/99-surface-duo2-sensors.rules
install -Dm644 %{SOURCE7} %{buildroot}%{_datadir}/selinux/packages/surface-duo2-sensors.cil

%post
%selinux_modules_install %{_datadir}/selinux/packages/surface-duo2-sensors.cil

%postun
%selinux_modules_uninstall surface-duo2-sensors

%files
%doc README.md
%{_unitdir}/surface-duo2-slpi.service
%{_unitdir}/iio-sensor-proxy.service.d/duo2.conf
%{_unitdir}/ssc-hinge-iio.service.d/duo2.conf
%{_libexecdir}/surface-duo2-remoteproc-state
%{_libexecdir}/surface-duo2-identify
%{_udevrulesdir}/99-surface-duo2-sensors.rules
%{_datadir}/selinux/packages/surface-duo2-sensors.cil

%changelog
* Fri Sep 25 2026 Felix <felix@niederer.dev> - 0.1-2
- Allow confined sensor proxy access to its QRTR sockets

* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-1
- Add gated sensor lifecycle with persistent registry and device-scoped rules
