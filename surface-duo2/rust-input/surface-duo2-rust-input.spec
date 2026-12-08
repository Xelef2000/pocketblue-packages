# Private local cross-build. Rust sources and locked vendor dependencies are in Source0.
%global debug_package %{nil}
%global __strip /bin/true
Name:           surface-duo2-rust-input
Version:        0.1.0
Release:        5%{?dist}
Summary:        Opt-in Rust touch and pen services for Surface Duo 2
License:        LicenseRef-Private
Source0:        %{name}-%{version}.tar.gz
ExclusiveArch:  aarch64
BuildRequires:  cargo rust
Requires:       systemd coreutils grep util-linux
Requires:       mutter >= 50.5-1%{?dist}.duo2.1
Requires:       surface-duo2-input >= 0.1-5
Requires:       surface-duo2-hardware-config >= 0.1-57

%description
Local candidate packaging of the tested Rust touch and pen services. Calibration
and detector/tracker profiles must be provisioned separately. Installation does
not enable services or replace the active pipeline. Patched Mutter is required
before activation; see the README for current deployment prerequisites.

%prep
%setup -q

%build
# Fedora injects GCC -specs flags; the self-contained musl linker is rust-lld.
unset RUSTFLAGS CARGO_ENCODED_RUSTFLAGS
export CARGO_TARGET_DIR="$PWD/target"
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER=rust-lld
cargo build --frozen --release --target aarch64-unknown-linux-musl --manifest-path tools/duo2-pen-core/Cargo.toml --bin pen-daemon
cargo build --frozen --release --target aarch64-unknown-linux-musl --manifest-path tools/duo2-touch-core/Cargo.toml --bin touch-trial

%install
install -Dm755 target/aarch64-unknown-linux-musl/release/pen-daemon %{buildroot}%{_libexecdir}/duo2-rust-input/pen-daemon
install -Dm755 target/aarch64-unknown-linux-musl/release/touch-trial %{buildroot}%{_libexecdir}/duo2-rust-input/touch-daemon
for launcher in run-pen run-touch rollback; do
    install -Dm755 deploy/$launcher %{buildroot}%{_libexecdir}/duo2-rust-input/$launcher
done
for unit in deploy/*.service deploy/*.target; do
    install -Dm644 "$unit" %{buildroot}/usr/lib/systemd/system/"$(basename "$unit")"
done
for instance in user gdm; do
    install -Dm644 mutter-vendor.conf %{buildroot}/usr/lib/systemd/user/org.gnome.Shell@$instance.service.d/99-duo2-packaged-mutter.conf
done
install -Dm644 runtime.conf %{buildroot}%{_sysconfdir}/surface-duo2/rust-input.conf

%check
readelf -h %{buildroot}%{_libexecdir}/duo2-rust-input/pen-daemon | grep -q 'Machine:.*AArch64'
readelf -h %{buildroot}%{_libexecdir}/duo2-rust-input/touch-daemon | grep -q 'Machine:.*AArch64'
for launcher in run-pen run-touch rollback; do sh -n deploy/$launcher; done

%files
%doc README.md source-manifest.json
%config(noreplace) %{_sysconfdir}/surface-duo2/rust-input.conf
%{_libexecdir}/duo2-rust-input/
/usr/lib/systemd/system/duo2-rust-*.service
/usr/lib/systemd/system/duo2-rust-input.target
/usr/lib/systemd/user/org.gnome.Shell@user.service.d/99-duo2-packaged-mutter.conf
/usr/lib/systemd/user/org.gnome.Shell@gdm.service.d/99-duo2-packaged-mutter.conf

%changelog
* Mon Nov 23 2026 Felix <felix@niederer.dev> - 0.1.0-5
- Release affected touch slots and reset one receiver on a cross-panel snapshot

* Fri Nov 13 2026 Felix <felix@niederer.dev> - 0.1.0-4
- Allow newer Mutter fixes while retaining the proximity guard minimum

* Thu Nov 12 2026 Felix <felix@niederer.dev> - 0.1.0-3
- Pause touch and retry transient pen service health-check timeouts

* Wed Nov 11 2026 Felix <felix@niederer.dev> - 0.1.0-2
- Require the packaged Mutter proximity-out guard before deployment

* Wed Nov 11 2026 Felix <felix@niederer.dev> - 0.1.0-1
- Package offline Rust source build and opt-in combined service group
