Name:             usb-network
Version:          2
Release:          2%{?dist}
Summary:          USB gadget network and serial service
License:          AGPL-3.0-or-later
URL:              https://github.com/pocketblue/packages
Source0:          usb-network-start
Source1:          usb-network-stop
Source2:          usb-network.service
Source3:          dnsmasq-usb-network.conf
Source4:          usb-network-select-udc
BuildArch:        noarch
Requires:         bash dnsmasq iproute
Requires(post):   systemd
Requires(postun): systemd
BuildRequires:    systemd-rpm-macros

%description
USB gadget service that configures USB networking and serial access

%install
install -Dm755 %{SOURCE0} -t %{buildroot}%{_bindir}
install -Dm755 %{SOURCE1} -t %{buildroot}%{_bindir}
install -Dm644 %{SOURCE2} -t %{buildroot}%{_unitdir}
install -Dm644 %{SOURCE3} -t %{buildroot}%{_sysconfdir}
install -Dm644 %{SOURCE4} %{buildroot}%{_libexecdir}/usb-network-select-udc

%post
%systemd_post usb-network.service

%preun
%systemd_preun usb-network.service

%postun
%systemd_postun_with_restart usb-network.service

%files
%{_bindir}/usb-network-start
%{_bindir}/usb-network-stop
%{_libexecdir}/usb-network-select-udc
%{_unitdir}/usb-network.service
%config(noreplace) %{_sysconfdir}/dnsmasq-usb-network.conf

%changelog
%autochangelog
