%global shell_evr 50.5-1.fc44
Name:           surface-duo2-shell
Version:        0.1
Release:        3%{?dist}
Summary:        Version-pinned GNOME Shell lifecycle fixes for Duo 2 testing
License:        GPL-2.0-or-later
URL:            https://github.com/Xelef2000/pocketblue-packages
# JS extracted from the matching Fedora Shell resource, not an upstream fork.
Source0:        original-keyboard.js
Source1:        original-unlockDialog.js
Source2:        90-surface-duo2-shell.conf
Source3:        README.md
Source4:        COPYING
Source5:        original-network.js
Patch0:         0001-keyboard-hotplug-lifecycle.patch
Patch1:         0003-unlock-dialog-late-callback-guard.patch
Patch2:         0004-network-connection-lifecycle.patch
Patch3:         0005-network-modem-initialization.patch
BuildArch:      noarch
BuildRequires:  patch nodejs systemd-rpm-macros
Requires:       gnome-shell = %{shell_evr}

%description
Reversible resource overlays for the exact Fedora GNOME Shell tested on Duo 2.
Fixes keyboard hotplug lifetime and late unlock-dialog callbacks. Does not
replace libshell, change authentication policy, or fix kernel input resume.
An incompatible Shell upgrade is deliberately blocked until this package is
rebased or removed. A fresh graphical session is required to load changes.

%prep
%setup -q -c -T
mkdir -p js/ui/status
cp %{SOURCE0} js/ui/keyboard.js
cp %{SOURCE1} js/ui/unlockDialog.js
cp %{SOURCE5} js/ui/status/network.js
echo 'ecb71712931a49be8916a2e8ca75cbeb5b57aa6adbe529da02fb07ed741f1210  js/ui/status/network.js' | sha256sum -c -
echo 'df94e8906c6976734dd1b25581694f93c40fe8e38e23eaf8e3ea5f49305f9686  js/ui/keyboard.js' | sha256sum -c -
echo '5a8be44d14f535ba6014c1f442dd6b98d2f4f4d7b3728a7cf14e9d56c1d9e2be  js/ui/unlockDialog.js' | sha256sum -c -
cp %{SOURCE3} %{SOURCE4} .
%patch -P 0 -p1
%patch -P 1 -p1
%patch -P 2 -p1
%patch -P 3 -p1

%build

%check
node --input-type=module --check < js/ui/keyboard.js
node --input-type=module --check < js/ui/unlockDialog.js
node --input-type=module --check < js/ui/status/network.js

%install
install -Dm644 js/ui/keyboard.js %{buildroot}%{_datadir}/surface-duo2/gnome-shell/keyboard.js
install -Dm644 js/ui/unlockDialog.js %{buildroot}%{_datadir}/surface-duo2/gnome-shell/unlockDialog.js
install -Dm644 js/ui/status/network.js %{buildroot}%{_datadir}/surface-duo2/gnome-shell/status/network.js
install -Dm644 %{SOURCE2} %{buildroot}%{_userunitdir}/org.gnome.Shell@.service.d/90-surface-duo2-shell.conf

%files
%license COPYING
%doc README.md
%{_datadir}/surface-duo2/gnome-shell/
%{_userunitdir}/org.gnome.Shell@.service.d/90-surface-duo2-shell.conf

%changelog
* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-3
- Guard cellular icon reads during base-class initialization

* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1-2
- Disconnect removed network menu connections and tolerate late callbacks

* Thu Oct 01 2026 Felix <felix@niederer.dev> - 0.1-1
- Package tested keyboard lifecycle and late unlock callback guards
