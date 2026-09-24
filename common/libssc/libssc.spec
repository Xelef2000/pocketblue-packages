Name:           libssc
Version:        0.4.4
Release:        2%{?dist}
Summary:        Library to expose Qualcomm Sensor Core sensors

License:        GPL-3.0-or-later
URL:            https://codeberg.org/DylanVanAssche/libssc
Source0:        %{url}/archive/v%{version}.tar.gz#/libssc-%{version}.tar.gz
Patch0:         0001-sensor-gerror-and-autoptr.patch
Patch1:         0002-add-hinge-angle-sensor.patch
Patch2:         0003-discover-all-suids-for-diagnostics.patch
Patch3:         0004-add-posture-sensor.patch
Patch4:         0005-configurable-light-data-type.patch

BuildRequires:  gcc
BuildRequires:  meson
BuildRequires:  python3-devel
BuildRequires:  python3-gobject python3-protobuf
BuildRequires:  protobuf-compiler protobuf-c-compiler kernel-headers
BuildRequires:  systemd
BuildRequires:  pkgconfig(libprotobuf-c)
BuildRequires:  pkgconfig(glib-2.0) pkgconfig(gio-2.0)
BuildRequires:  pkgconfig(gudev-1.0)
BuildRequires:  pkgconfig(qmi-glib)
BuildRequires:  pkgconfig(qrtr)
BuildRequires:  pkgconfig(udev)

%description
libssc is a library to expose the sensors managed by the Qualcomm Sensor
Core found in many Qualcomm System-on-Chips (SoCs) from 2018 and onwards.

%package devel
Summary:	Development headers for libssc
Requires:	%{name}%{?_isa} = %{?epoch:%{epoch}:}%{version}-%{release}

%description devel
%{summary}.

%package -n python3-ssc
Summary:    Python bindings for libssc
Requires:   %{name}%{?_isa} = %{?epoch:%{epoch}:}%{version}-%{release}
Requires:   python3-gobject python3-protobuf

%description -n python3-ssc
%{summary}.

%prep
%autosetup -p1 -n %{name}

%build
%meson
%meson_build

%install
%meson_install

%files
%license LICENSE
%{_bindir}/ssccli
%{_libdir}/%{name}.so.2

%files devel
%{_includedir}/%{name}
%{_libdir}/%{name}.so
%{_libdir}/pkgconfig/%{name}.pc

%files -n python3-ssc
%{python3_sitelib}/ssc_server/
%dir %{_libexecdir}/installed-tests
%dir %{_libexecdir}/installed-tests/%{name}
%{_libexecdir}/installed-tests/%{name}/ssc-server

%changelog
* Tue Sep 22 2026 Felix <felix@niederer.dev> - 0.4.4-2
- Add recovered Duo 2 hinge, posture, error and light endpoint patches
