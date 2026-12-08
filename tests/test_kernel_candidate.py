import hashlib
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "surface-duo2/kernel"


class KernelCandidate(unittest.TestCase):
    def test_firewalld_inet_fib_is_built_and_checked(self):
        config = (KERNEL / 'fedora.config').read_text()
        spec = (KERNEL / 'kernel-surface-duo2.spec').read_text()
        self.assertIn('CONFIG_NFT_FIB_INET=m', config)
        self.assertIn('CONFIG_LOCALVERSION="-duo2-pb4"', config)
        self.assertIn('%global kver 7.2.0-rc7-duo2-pb4', spec)
        self.assertIn("grep -qx 'CONFIG_NFT_FIB_INET=m' .config", spec)
        self.assertIn('test -s net/netfilter/nft_fib_inet.ko', spec)

    def test_fedora_workstation_netbios_helper_is_built_and_checked(self):
        config = (KERNEL / 'fedora.config').read_text()
        spec = (KERNEL / 'kernel-surface-duo2.spec').read_text()
        self.assertIn('CONFIG_NF_CONNTRACK_NETBIOS_NS=m', config)
        self.assertIn("grep -qx 'CONFIG_NF_CONNTRACK_NETBIOS_NS=m' .config", spec)
        self.assertIn('test -s net/netfilter/nf_conntrack_netbios_ns.ko', spec)

    def test_local_inputs_match_manifest(self):
        for line in (KERNEL / "SHA512SUMS").read_text().splitlines():
            digest, name = line.split()
            if name.endswith(".tar.gz"):
                continue  # Source archive is checked by the SRPM helper.
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha512((KERNEL / name).read_bytes()).hexdigest(), digest)

    def test_recovered_config_is_unchanged(self):
        self.assertEqual((KERNEL / "kernel-r69.config").read_bytes(),
                         (ROOT / "surface-duo2/reference/kernel-r69.config").read_bytes())

    def test_baseline_and_probe_fix_are_applied(self):
        spec = (KERNEL / "kernel-surface-duo2.spec").read_text()
        self.assertIn("--fuzz=0 -p1 < %{SOURCE1}", spec)
        self.assertIn("--fuzz=0 -p1 < %{SOURCE8}", spec)
        patch = (KERNEL / '0028-spi-hid-defer-probe-irq.patch').read_text()
        self.assertIn('IRQF_NO_AUTOEN', patch)
        self.assertIn('+\tenable_irq(spi->irq);', patch)
        self.assertNotIn("%autopatch", spec)
        self.assertNotIn("%post", spec)
        self.assertNotIn("kernel-install add", spec)

    def test_candidate_not_old_binary_or_wifi_isolation(self):
        patch = (KERNEL / "candidate.patch").read_text()
        self.assertNotIn("GIT binary patch", patch)
        self.assertIn("+\t.pwrsts = PWRSTS_RET_ON,", patch)
        self.assertIn("topology_enabled", patch)
        self.assertIn("qcom_ipcc_mask_irq", patch)
        self.assertIn("qce_runtime_suspend", patch)
        self.assertIn('CONFIG_SECURITY_SELINUX=y', (KERNEL / "fedora.config").read_text())


if __name__ == "__main__":
    unittest.main()
