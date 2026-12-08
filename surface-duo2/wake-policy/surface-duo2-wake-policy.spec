Name:           surface-duo2-wake-policy
Version:        0.1
Release:        1%{?dist}
Summary:        Opt-in experimental ADSP suspend wake policy for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        surface-duo2-wake-policy
Source1:        90-surface-duo2-wake-policy.conf
Source2:        README.md
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros
Requires:       python3 systemd
Requires:       surface-duo2-input-resume >= 0.1-4

%description
Installing this optional package opts in to disabling only ADSP wake permission
during system suspend and restoring its exact previous value afterward.
ADSP firmware remains running. Requires Duo 2 downstream GLINK PM callbacks.
Does not fix intermittent input recovery or establish low sleep power usage.

%prep
%setup -q -c -T
cp %{SOURCE2} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/surface-duo2-wake-policy
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/systemd-suspend.service.d/90-surface-duo2-wake-policy.conf

%files
%doc README.md
%{_libexecdir}/surface-duo2-wake-policy
%{_unitdir}/systemd-suspend.service.d/90-surface-duo2-wake-policy.conf

%changelog
* Sat Oct 10 2026 Felix <felix@niederer.dev> - 0.1-1
- Add opt-in ADSP-only suspend wake policy
