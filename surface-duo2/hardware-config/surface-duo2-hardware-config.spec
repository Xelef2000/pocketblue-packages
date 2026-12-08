Name:           surface-duo2-hardware-config
Version:        0.1
Release:        59%{?dist}
Summary:        Surface Duo 2 audio and pen hardware descriptions
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        SurfaceDuo2.conf
Source1:        HiFi.conf
Source2:        surface-duo2.tablet
Source3:        91-surface-duo2-speaker-format.conf
Source4:        91-surface-duo2-backlight.rules
Source5:        71-surface-duo2-haptics.rules
BuildArch:      noarch
Requires:       alsa-ucm libwacom-data

%description
Audio UCM and combined pen digitizer descriptions recovered from the accepted
Surface Duo 2 device package 0.1-r55. Speaker gain limits are preserved.
A speaker-only WirePlumber rule selects the validated 16-bit playback format.
Requires the Duo 2 kernel and input pipeline; this is not a complete device
support metapackage. No firmware or proprietary userspace libraries are included.

%prep
%setup -q -c -T

%build

%install
install -Dm644 %{SOURCE5} %{buildroot}%{_udevrulesdir}/71-surface-duo2-haptics.rules
install -Dm644 %{SOURCE4} %{buildroot}%{_udevrulesdir}/91-surface-duo2-backlight.rules
install -Dm644 %{SOURCE0} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/SurfaceDuo2.conf
install -Dm644 %{SOURCE1} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/HiFi.conf
install -Dm644 %{SOURCE2} %{buildroot}%{_datadir}/libwacom/surface-duo2.tablet
install -Dm644 %{SOURCE3} %{buildroot}%{_datadir}/wireplumber/wireplumber.conf.d/91-surface-duo2-speaker-format.conf
mkdir -p %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250
ln -s ../../Microsoft/SurfaceDuo2/SurfaceDuo2.conf \
    %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf

%check
cmp %{SOURCE5} %{buildroot}%{_udevrulesdir}/71-surface-duo2-haptics.rules
cmp %{SOURCE4} %{buildroot}%{_udevrulesdir}/91-surface-duo2-backlight.rules
cmp %{SOURCE0} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/SurfaceDuo2.conf
cmp %{SOURCE1} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/HiFi.conf
cmp %{SOURCE2} %{buildroot}%{_datadir}/libwacom/surface-duo2.tablet
cmp %{SOURCE3} %{buildroot}%{_datadir}/wireplumber/wireplumber.conf.d/91-surface-duo2-speaker-format.conf
test "$(readlink %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf)" = ../../Microsoft/SurfaceDuo2/SurfaceDuo2.conf
test -f %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf

%files
%{_udevrulesdir}/71-surface-duo2-haptics.rules
%{_udevrulesdir}/91-surface-duo2-backlight.rules
%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/
%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf
%{_datadir}/libwacom/surface-duo2.tablet
%{_datadir}/wireplumber/wireplumber.conf.d/91-surface-duo2-speaker-format.conf

%changelog
* Tue Dec 01 2026 Felix <felix@niederer.dev> - 0.1-59
- Identify Qualcomm haptics for feedbackd and active-seat access

* Fri Nov 13 2026 Felix <felix@niederer.dev> - 0.1-58
- Restore both panel flicker-free brightness floor tags for patched Mutter

* Wed Nov 11 2026 Felix <felix@niederer.dev> - 0.1-57
- Mark the pen digitizer as system-integrated for built-in monitor association

* Sun Oct 18 2026 Felix <felix@niederer.dev> - 0.1-56
- Select validated 16-bit playback for the internal speakers

* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-55
- Preserve accepted r55 audio and pen descriptions for the Fedora migration
