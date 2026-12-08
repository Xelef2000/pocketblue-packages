Name:           surface-duo2-lid
Version:        0.1
Release:        2%{?dist}
Summary:        Surface Duo 2 Hall lid switch
License:        GPL-3.0-or-later
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        duo2-lid.c
Source1:        hall-event.h
Source2:        test-hall-event.c
Source3:        duo2-lid.service
Source4:        70-duo2-lid.rules
Source5:        60-duo2-lid.conf
Source6:        README.md
Source7:        60-duo2-modem-resume.conf
ExclusiveArch:  aarch64
BuildRequires:  gcc pkgconfig(glib-2.0) pkgconfig(gio-2.0) pkgconfig(libssc)
BuildRequires:  systemd-rpm-macros
Requires:       libssc >= 0.4.4-2
Requires:       surface-duo2-sensors
Requires:       surface-duo2-input-resume >= 0.1-7
Requires:       ModemManager >= 1.24.2-3%{?dist}.duo2.2

%description
Publishes the validated closed-end Hall signal as a Linux lid switch. Requires
an already provisioned, running SLPI and the kernel GLINK wake path. Includes
lid policy for both internal displays. Does not enable or start services on
installation; device deployment must explicitly enable the service.

%prep
%setup -q -c -T
cp %{SOURCE0} %{SOURCE1} %{SOURCE2} %{SOURCE6} .

%build
%set_build_flags
%{__cc} $CFLAGS -Wall -Wextra -Werror duo2-lid.c -o duo2-lid \
    $LDFLAGS $(pkg-config --cflags --libs libssc gio-2.0 glib-2.0)
%{__cc} $CFLAGS -Wall -Wextra -Werror test-hall-event.c -o test-hall-event $LDFLAGS

%check
./test-hall-event

%install
install -Dm755 duo2-lid %{buildroot}%{_libexecdir}/duo2-lid
install -Dm644 %{SOURCE3} %{buildroot}%{_unitdir}/duo2-lid.service
install -Dm644 %{SOURCE4} %{buildroot}%{_udevrulesdir}/70-duo2-lid.rules
install -Dm644 %{SOURCE5} %{buildroot}%{_prefix}/lib/systemd/logind.conf.d/60-duo2-lid.conf

install -Dm644 %{SOURCE7} %{buildroot}%{_unitdir}/ModemManager.service.d/60-duo2-modem-resume.conf

%files
%doc README.md
%{_unitdir}/ModemManager.service.d/60-duo2-modem-resume.conf
%{_libexecdir}/duo2-lid
%{_unitdir}/duo2-lid.service
%{_udevrulesdir}/70-duo2-lid.rules
%{_prefix}/lib/systemd/logind.conf.d/60-duo2-lid.conf

%changelog
* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-2
- Preserve the modem connection over suspend using the validated quick-resume mode
- Require the batched input recovery helper

* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-1
- Publish validated closed-end Hall events as SW_LID
