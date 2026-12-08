Name:           surface-duo2-boot-success
Version:        0.1
Release:        5%{?dist}
Summary:        Guarded Qualcomm boot-slot success marker for Surface Duo 2
License:        MIT
URL:            https://github.com/Xelef2000/pocketblue-packages
Source0:        duo2-boot-success.py
Source1:        duo2-boot-success.service
Source2:        duo2-boot-success.timer
Source3:        README.md
Source4:        test_boot_success.py
BuildArch:      noarch
BuildRequires:  python3 systemd-rpm-macros util-linux
Requires:       python3 systemd util-linux

%description
Marks the verified slot-A Qualcomm GPT boot partition successful after the
system reaches graphical startup. The helper validates both GPT copies, the
active slot and UFS boot LUN, and other stock boot-control partitions. It is
specific to the tested Duo 2 slot-A installation. Timer activation is explicit.

%prep
%setup -q -c -T
cp %{SOURCE3} .

%build

%install
install -Dm755 %{SOURCE0} %{buildroot}%{_libexecdir}/duo2-boot-success
install -Dm644 %{SOURCE1} %{buildroot}%{_unitdir}/duo2-boot-success.service
install -Dm644 %{SOURCE2} %{buildroot}%{_unitdir}/duo2-boot-success.timer

%check
python3 %{SOURCE4}

%files
%doc README.md
%{_libexecdir}/duo2-boot-success
%{_unitdir}/duo2-boot-success.service
%{_unitdir}/duo2-boot-success.timer

%changelog
* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-5
- Hold an advisory disk lock across final GPT recheck, update and readback

* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-4
- Include and run the guarded GPT regression tests in source builds

* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-3
- Also verify both GPT headers and entry-array locations after the update

* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-2
- Validate complete GPT entry arrays and disk identity after the update

* Mon Nov 30 2026 Felix <felix@niederer.dev> - 0.1-1
- Add guarded slot A boot-success marker
