# Mobile Wi-Fi switch feedback

On December 8, plasma-settings PID 1866 repeatedly issued alternating
NetworkManager wireless-enabled:on/off requests while the Wi-Fi page was open.
The supplicant could not bring the interface up because RF-kill kept changing.
Closing that settings process and enabling Wi-Fi through NetworkManager restored
association and Wi-Fi SSH. No firmware/PCIe recovery or reboot was needed.

The KDE Plasma/6.8 source at commit
29728f0083e2e29af83ead93b5f185d37ef35c77 has the Wi-Fi switch writing to the
backend from onCheckedChanged, including backend-driven changes. The candidate
patch uses onToggled so only user interaction sends a radio command. The
existing rebinding after a user toggle is preserved.

Source: https://invent.kde.org/plasma/plasma-nm/-/blob/Plasma/6.8/kcms/kcm_wifi_mobile/ui/main.qml

The KCM embeds QML as Qt resources; a loose QML file does not replace it.
This patch is prepared, not built or deployed. Rebuild plasma-nm's
kcm_mobile_wifi plugin against the installed Fedora/KF6 version and validate
opening the page, external radio changes and intentional user toggles before
claiming permanent resolution.

After repeated logind suspend tests, the old Wi-Fi identity also stopped
receiving DHCP offers. Packet capture saw DHCP REQUEST/DISCOVER with no offers;
a temporary original IPv4 address could ping the router. Changing the existing
connection's `802-11-wireless.cloned-mac-address` from its unset default to
`stable` restored DHCP (new lease 192.168.1.71), router pings and Wi-Fi SSH.
This is a per-connection persistent workaround, not proof of a DHCP-server bug.
The temporary DHCP client-ID experiment was reverted; IPv4 remains automatic.
