Name:           surface-duo2-bluetooth-address
Version:        0.1
Release:        2%{?dist}
Summary:        Experimental factory Bluetooth address provisioning for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        provision-address.py
Source1:        duo2-bt-address-run
Source2:        duo2-bt-address.service
Source3:        92-duo2-bt-address.rules
Source4:        README.md
Source5:        test_provision.py
BuildArch:      noarch
BuildRequires:  python3 systemd-rpm-macros
Requires:       python3 systemd util-linux

%description
Gated experimental runtime provisioning of a missing public address from the
local Duo 2 factory persist partition. This package includes no device address
or firmware, does not enable the opt-in marker, and requires hardware testing.

%prep
%setup -q -c -T
cp %{SOURCE4} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/duo2-bt-address
install -Dm755 %{SOURCE1} %{buildroot}%{_libexecdir}/duo2-bt-address-run
install -Dm644 %{SOURCE2} %{buildroot}%{_unitdir}/duo2-bt-address.service
install -Dm644 %{SOURCE3} %{buildroot}%{_udevrulesdir}/92-duo2-bt-address.rules

%check
python3 %{SOURCE5}

%files
%doc README.md
%{_libexecdir}/duo2-bt-address
%{_libexecdir}/duo2-bt-address-run
%{_unitdir}/duo2-bt-address.service
%{_udevrulesdir}/92-duo2-bt-address.rules

%changelog
* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-2
- Include and run the management protocol regression tests in source builds

* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-1
- Add gated Bluetooth factory address candidate
