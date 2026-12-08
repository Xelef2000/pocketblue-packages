Name:           surface-duo2-input
Version:        0.1
Release:        7%{?dist}
Summary:        Gated touch and pen workers for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        surface-duo2-input
Source1:        iptsd-duo2@.service
Source2:        surface-duo2-input.target
Source3:        duo2-generic-worker.conf
Source4:        README.md
Source5:        surface-duo2-input-sleep
Source6:        duo2-suspend.conf
Source7:        surface-duo2-input-resume.service
Source8:        enable-experimental-resume
BuildArch:      noarch
BuildRequires:  systemd-rpm-macros
Requires:       python3 systemd
Requires:       iptsd-surface-duo2 >= 3.1.0-33

%description
Three explicitly enabled test workers with D6 device discovery and generic
worker exclusion. Does not provide desktop coordinate mapping, kernel drivers,
firmware. Includes separately gated experimental suspend/recovery hooks.

%package resume
Summary:        Opt in to the tested Duo 2 suspend input workaround
Requires:       %{name} = %{version}-%{release}

%description resume
Enables the separately gated suspend/rebind workaround in the Duo 2 test image.
Validated on the pb3 kernel; Rust recovery took about two seconds in a short
RTC trial. Counts time asleep toward the existing controller unbind interval.
Not a native kernel resume fix. Removing the opt-in marker disables future guarded sleeps;
finish any pending recovery before disabling it.

%prep
%setup -q -c -T
cp %{SOURCE4} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/surface-duo2-input
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/iptsd-duo2@.service
install -Dm644 %{SOURCE2} %{buildroot}%{_unitdir}/surface-duo2-input.target
install -Dm644 %{SOURCE3} %{buildroot}%{_unitdir}/iptsd@.service.d/duo2.conf
install -Dm755 %{SOURCE5} %{buildroot}%{_libexecdir}/surface-duo2-input-sleep
install -Dm644 %{SOURCE6} %{buildroot}%{_unitdir}/systemd-suspend.service.d/duo2-input.conf
install -Dm644 %{SOURCE7} %{buildroot}%{_unitdir}/surface-duo2-input-resume.service
install -Dm644 %{SOURCE8} %{buildroot}%{_sysconfdir}/surface-duo2/enable-experimental-resume

%files
%doc README.md
%{_libexecdir}/surface-duo2-input
%{_unitdir}/iptsd-duo2@.service
%{_unitdir}/surface-duo2-input.target
%{_unitdir}/iptsd@.service.d/duo2.conf
%{_libexecdir}/surface-duo2-input-sleep
%{_unitdir}/systemd-suspend.service.d/duo2-input.conf
%{_unitdir}/surface-duo2-input-resume.service

%files resume
%config(noreplace) %{_sysconfdir}/surface-duo2/enable-experimental-resume

%changelog
* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-7
- Batch and validate service-state queries during suspend and input recovery

* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-6
- Count suspended time toward the five-second D6 reset interval

* Wed Nov 11 2026 Felix <felix@niederer.dev> - 0.1-5
- Preserve Rust or original input service ownership across suspend recovery

* Thu Oct 01 2026 Felix <felix@niederer.dev> - 0.1-4
- Add explicit companion package to enable tested suspend recovery

* Wed Sep 30 2026 Felix <felix@niederer.dev> - 0.1-3
- Defer guarded input recovery until the suspend operation completes

* Sat Sep 26 2026 Felix <felix@niederer.dev> - 0.1-2
- Add separately gated suspend lifecycle for D6 and sensor proxy

* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-1
- Add gated D6 workers with dynamic hidraw discovery
