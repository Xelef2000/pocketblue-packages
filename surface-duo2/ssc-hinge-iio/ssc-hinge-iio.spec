Name:           ssc-hinge-iio
Version:        0.1
Release:        1%{?dist}
Summary:        Qualcomm SSC hinge angle to IIO bridge
License:        GPL-3.0-or-later
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        ssc-hinge-iio.c
Source1:        ssc-hinge-iio.service
ExclusiveArch:  aarch64
BuildRequires:  gcc pkgconfig(glib-2.0) pkgconfig(gio-2.0)
BuildRequires:  libssc-devel >= 0.4.4-2
BuildRequires:  systemd-rpm-macros
Requires:       libssc >= 0.4.4-2
%{?systemd_requires}

%description
Feeds SSC hinge and posture events into the transitional qcom-ssc-hinge IIO
driver. Requires the patched libssc, kernel bridge and device SLPI integration.
This is the recovered r3 source, not a verified reproduction of installed r4.

%prep
%setup -q -c -T
cp %{SOURCE0} .

%build
%set_build_flags
%{__cc} $CFLAGS $(pkg-config --cflags glib-2.0 gio-2.0 libssc) \
    -o ssc-hinge-iio ssc-hinge-iio.c \
    $LDFLAGS $(pkg-config --libs glib-2.0 gio-2.0 libssc) -lm

%install
install -Dm755 ssc-hinge-iio %{buildroot}%{_bindir}/ssc-hinge-iio
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/ssc-hinge-iio.service

%post
%systemd_post ssc-hinge-iio.service

%preun
%systemd_preun ssc-hinge-iio.service

%postun
%systemd_postun_with_restart ssc-hinge-iio.service

%files
%{_bindir}/ssc-hinge-iio
%{_unitdir}/ssc-hinge-iio.service

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.1-1
- Port the locally recoverable hinge and posture bridge
