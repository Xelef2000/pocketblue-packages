Name:           surface-duo2-plasma-mobile
Version:        0.1
Release:        1%{?dist}
Summary:        Surface Duo 2 Plasma Mobile trial defaults
License:        MIT
ExclusiveArch:  aarch64
Source0:        kcminputrc
# The legacy Duo proxy provides the generic name but omits this ISA capability.
# Tie the bridge to that exact installed implementation; do not replace it.
Requires:       iio-sensor-proxy-surface-duo2 = 3.9-1%{?dist}
Provides:       iio-sensor-proxy%{?_isa} = 3.9-1%{?dist}
Requires:       plasma-mobile >= 6.8.2
Requires:       plasma-settings maliit-keyboard
Requires:       surface-duo2-rust-input >= 0.1.0-3

%description
KWin-only input defaults for the Surface Duo 2 two-panel trial. Also supplies
the missing ISA dependency capability for the exact legacy Duo sensor proxy.
Does not enable a desktop, change global udev mapping, or restart services.

%prep
%build
%install
install -Dm644 %{SOURCE0} %{buildroot}%{_sysconfdir}/xdg/kcminputrc

%files
%config(noreplace) %{_sysconfdir}/xdg/kcminputrc
