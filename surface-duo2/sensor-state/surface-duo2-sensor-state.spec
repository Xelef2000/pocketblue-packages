Name:           surface-duo2-sensor-state
Version:        0.1
Release:        1%{?dist}
Summary:        Writable sensor registry preparation for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        surface-duo2-sensor-state
Source1:        surface-duo2-sensor-state.service
Source2:        registry-state.conf
Source3:        README.md
Source4:        test_sensor_state.py
BuildArch:      noarch
BuildRequires:  python3 systemd-rpm-macros
Requires:       python3 systemd

%description
Copies a separately provisioned firmware sensor seed into persistent writable
state once. Existing calibration data is never automatically replaced. The
service is dependency-activated, not enabled at installation. A daemon bind-mount
drop-in is provided as documentation only, pending device validation.

%prep
%setup -q -c -T
cp %{SOURCE0} %{SOURCE2} %{SOURCE3} %{SOURCE4} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/surface-duo2-sensor-state
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/surface-duo2-sensor-state.service

%check
python3 test_sensor_state.py

%files
%doc README.md registry-state.conf
%{_libexecdir}/surface-duo2-sensor-state
%{_unitdir}/surface-duo2-sensor-state.service

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-1
- Prepare persistent sensor registry without changing immutable firmware
