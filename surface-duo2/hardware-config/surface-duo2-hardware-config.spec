Name:           surface-duo2-hardware-config
Version:        0.1
Release:        55%{?dist}
Summary:        Surface Duo 2 audio and pen hardware descriptions
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        SurfaceDuo2.conf
Source1:        HiFi.conf
Source2:        surface-duo2.tablet
BuildArch:      noarch
Requires:       alsa-ucm libwacom-data

%description
Audio UCM and combined pen digitizer descriptions recovered from the accepted
Surface Duo 2 device package 0.1-r55. Speaker gain limits are preserved.
Requires the Duo 2 kernel and input pipeline; this is not a complete device
support metapackage. No firmware or proprietary userspace libraries are included.

%prep
%setup -q -c -T

%build

%install
install -Dm644 %{SOURCE0} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/SurfaceDuo2.conf
install -Dm644 %{SOURCE1} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/HiFi.conf
install -Dm644 %{SOURCE2} %{buildroot}%{_datadir}/libwacom/surface-duo2.tablet
mkdir -p %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250
ln -s ../../Microsoft/SurfaceDuo2/SurfaceDuo2.conf \
    %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf

%check
cmp %{SOURCE0} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/SurfaceDuo2.conf
cmp %{SOURCE1} %{buildroot}%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/HiFi.conf
cmp %{SOURCE2} %{buildroot}%{_datadir}/libwacom/surface-duo2.tablet
test "$(readlink %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf)" = ../../Microsoft/SurfaceDuo2/SurfaceDuo2.conf
test -f %{buildroot}%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf

%files
%{_datadir}/alsa/ucm2/Microsoft/SurfaceDuo2/
%{_datadir}/alsa/ucm2/conf.d/sm8250/MicrosoftCorporation-SurfaceDuo2-1968.conf
%{_datadir}/libwacom/surface-duo2.tablet

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-55
- Preserve accepted r55 audio and pen descriptions for the Fedora migration
