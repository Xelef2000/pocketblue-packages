Name:           surface-duo2-pen-settings
Version:        0.1
Release:        1%{?dist}
Summary:        Plasma Mobile pen-charging quick setting for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        metadata.json
Source1:        main.qml
Source2:        surface-duo2-pen-charger
Source3:        90-surface-duo2-pen-charger.sudoers
Source4:        README.md
BuildArch:      noarch
Requires:       plasma-mobile >= 6.8.2
Requires:       sudo

%description
Adds a Plasma Mobile quick-settings card that reads the Surface Duo 2
regulator-output pen charger and switches it on or off. State changes go
through the narrow surface-duo2-pen-charger helper and a sudoers rule limited
to that exact command for members of the wheel group.

%prep
%setup -q -c -T
cp %{SOURCE4} .

%build

%install
install -Dm644 %{SOURCE0} \
    %{buildroot}%{_datadir}/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/metadata.json
install -Dm644 %{SOURCE1} \
    %{buildroot}%{_datadir}/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/contents/ui/main.qml
install -Dm755 %{SOURCE2} %{buildroot}%{_bindir}/surface-duo2-pen-charger
install -Dm440 %{SOURCE3} %{buildroot}%{_sysconfdir}/sudoers.d/90-surface-duo2-pen-charger

%check
test -s %{buildroot}%{_datadir}/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/metadata.json
test -s %{buildroot}%{_datadir}/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/contents/ui/main.qml
grep -q '^%wheel ALL=(root) NOPASSWD: /usr/bin/surface-duo2-pen-charger$' \
    %{buildroot}%{_sysconfdir}/sudoers.d/90-surface-duo2-pen-charger

%files
%doc README.md
%{_datadir}/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging/
%{_bindir}/surface-duo2-pen-charger
%config(noreplace) %{_sysconfdir}/sudoers.d/90-surface-duo2-pen-charger

%changelog
* Fri Dec 04 2026 Felix <felix@niederer.dev> - 0.1-1
- Add a Plasma Mobile quick setting for the Surface Duo 2 pen charger
