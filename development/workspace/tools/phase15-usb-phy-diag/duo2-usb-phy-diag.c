// SPDX-License-Identifier: GPL-2.0
/* Temporary read-only Surface Duo 2 USB HS PHY register snapshot helper. */
#include <linux/io.h>
#include <linux/module.h>

#define DUO2_HSPHY_BASE 0x088e3000
#define DUO2_HSPHY_SIZE 0x114
#define USB2_PHY_UTMI_CTRL0 0x3c
#define USB2_PHY_HS_PHY_CTRL2 0x64
#define USB2_PHY_CFG0 0x94

#define OPMODE_NONDRIVING BIT(3)
#define USB2_SUSPEND_N_SEL BIT(3)
#define UTMI_PHY_DATAPATH_CTRL_OVERRIDE_EN BIT(0)

static bool repair;
module_param(repair, bool, 0400);
MODULE_PARM_DESC(repair, "Release the three stuck UTMI override bits");

static void duo2_hsphy_clear_bits(void __iomem *base, u32 offset, u32 mask)
{
	u32 value = readl(base + offset);

	writel(value & ~mask, base + offset);
	readl(base + offset);
}

static int __init duo2_usb_phy_diag_init(void)
{
	void __iomem *base;
	u32 offset;

	base = ioremap(DUO2_HSPHY_BASE, DUO2_HSPHY_SIZE);
	if (!base)
		return -ENOMEM;

	if (repair) {
		duo2_hsphy_clear_bits(base, USB2_PHY_UTMI_CTRL0,
					 OPMODE_NONDRIVING);
		duo2_hsphy_clear_bits(base, USB2_PHY_HS_PHY_CTRL2,
					 USB2_SUSPEND_N_SEL);
		duo2_hsphy_clear_bits(base, USB2_PHY_CFG0,
					 UTMI_PHY_DATAPATH_CTRL_OVERRIDE_EN);
		pr_info("duo2-hsphy: released stuck UTMI override bits\n");
	}

	pr_info("duo2-hsphy: snapshot begin\n");
	for (offset = 0; offset < DUO2_HSPHY_SIZE; offset += sizeof(u32))
		pr_info("duo2-hsphy: %03x=%08x\n", offset,
			readl(base + offset));
	pr_info("duo2-hsphy: snapshot end\n");

	iounmap(base);
	return 0;
}

static void __exit duo2_usb_phy_diag_exit(void)
{
}

module_init(duo2_usb_phy_diag_init);
module_exit(duo2_usb_phy_diag_exit);

MODULE_DESCRIPTION("Temporary Surface Duo 2 USB HS PHY register diagnostics");
MODULE_LICENSE("GPL");
