Name:           surface-duo2-input
Version:        0.1
Release:        1%{?dist}
Summary:        Gated touch and pen workers for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        surface-duo2-input
Source1:        iptsd-duo2@.service
Source2:        surface-duo2-input.target
Source3:        duo2-generic-worker.conf
Source4:        README.md
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros
Requires:       python3 systemd
Requires:       iptsd-surface-duo2 >= 3.1.0-33

%description
Three explicitly enabled test workers with D6 device discovery and generic
worker exclusion. Does not provide desktop coordinate mapping, kernel drivers,
firmware, or suspend/recovery hooks.

%prep
%setup -q -c -T
cp %{SOURCE4} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/surface-duo2-input
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/iptsd-duo2@.service
install -Dm644 %{SOURCE2} %{buildroot}%{_unitdir}/surface-duo2-input.target
install -Dm644 %{SOURCE3} %{buildroot}%{_unitdir}/iptsd@.service.d/duo2.conf

%files
%doc README.md
%{_libexecdir}/surface-duo2-input
%{_unitdir}/iptsd-duo2@.service
%{_unitdir}/surface-duo2-input.target
%{_unitdir}/iptsd@.service.d/duo2.conf

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-1
- Add gated D6 workers with dynamic hidraw discovery
