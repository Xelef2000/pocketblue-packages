Name:           surface-duo2-phosh
Version:        0.1
Release:        1%{?dist}
Summary:        Experimental Phosh desktop preparation for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        phoc.ini
Source1:        99-surface-duo2-phosh-touch.rules.example
Source2:        README.md
Source3:        surface-duo2-phosh-check
BuildArch:      noarch
Requires:       phosh >= 0.57.0
Requires:       phoc >= 0.57.0
Requires:       phosh-mobile-settings stevia
Requires:       python3 systemd-udev glib2

%description
Candidate Phoc dual-output configuration and read-only input readiness checker.
Uses Fedora's Phosh Wayland session alongside the existing GDM/GNOME desktop.
Touch mapping is a documentation example only, pending a separate trial.
No service changes, input activation, firmware or boot deployment are included.

%prep
%setup -q -c -T
cp %{SOURCE2} .

%build

%install
install -Dm644 %{SOURCE0} %{buildroot}%{_sysconfdir}/phosh/phoc.ini
install -Dm644 %{SOURCE1} %{buildroot}%{_datadir}/surface-duo2/phosh/99-surface-duo2-phosh-touch.rules.example
install -Dm755 %{SOURCE3} %{buildroot}%{_bindir}/surface-duo2-phosh-check

%files
%doc README.md
%config(noreplace) %{_sysconfdir}/phosh/phoc.ini
%{_datadir}/surface-duo2/phosh/
%{_bindir}/surface-duo2-phosh-check

%changelog
* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-1
- Prepare an optional Phosh session without activating input or services
