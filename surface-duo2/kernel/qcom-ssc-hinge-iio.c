// SPDX-License-Identifier: GPL-2.0-only
/*
 * Transitional IIO bridge for Qualcomm SSC hinge-angle clients.
 *
 * The SSC transport currently lives in userspace (libssc).  This module
 * publishes the resulting angle through the standard IIO angular-position
 * ABI until a kernel SSC transport exists.  Only root may inject samples.
 */

#include <linux/iio/events.h>
#include <linux/iio/iio.h>
#include <linux/iio/sysfs.h>
#include <linux/module.h>
#include <linux/mutex.h>

#define SSC_HINGE_MIN_MDEG 0
#define SSC_HINGE_MAX_MDEG 360000

struct ssc_hinge_state {
	struct mutex lock;
	int angle_mdeg;
	bool valid;
};

static struct iio_dev *ssc_hinge_iio_dev;

static int ssc_hinge_read_raw(struct iio_dev *indio_dev,
			      const struct iio_chan_spec *chan,
			      int *val, int *val2, long mask)
{
	struct ssc_hinge_state *state = iio_priv(indio_dev);

	switch (mask) {
	case IIO_CHAN_INFO_RAW: {
		guard(mutex)(&state->lock);
		if (!state->valid)
			return -ENODATA;
		*val = state->angle_mdeg;
		return IIO_VAL_INT;
	}
	case IIO_CHAN_INFO_SCALE:
		/* One millidegree in radians: pi / 180000. */
		*val = 0;
		*val2 = 17453;
		return IIO_VAL_INT_PLUS_NANO;
	default:
		return -EINVAL;
	}
}

static ssize_t inject_angle_mdeg_store(struct device *dev,
				       struct device_attribute *attr,
				       const char *buf, size_t len)
{
	struct iio_dev *indio_dev = dev_to_iio_dev(dev);
	struct ssc_hinge_state *state = iio_priv(indio_dev);
	bool changed;
	int angle;
	int ret;

	ret = kstrtoint(buf, 10, &angle);
	if (ret)
		return ret;
	if (angle < SSC_HINGE_MIN_MDEG || angle > SSC_HINGE_MAX_MDEG)
		return -ERANGE;

	mutex_lock(&state->lock);
	changed = !state->valid || state->angle_mdeg != angle;
	state->angle_mdeg = angle;
	state->valid = true;
	mutex_unlock(&state->lock);

	if (changed)
		iio_push_event(indio_dev,
			       IIO_UNMOD_EVENT_CODE(IIO_ANGL, 0,
						    IIO_EV_TYPE_CHANGE,
						    IIO_EV_DIR_NONE),
			       iio_get_time_ns(indio_dev));

	return len;
}

static IIO_DEVICE_ATTR_WO(inject_angle_mdeg, 0);

static struct attribute *ssc_hinge_attributes[] = {
	&iio_dev_attr_inject_angle_mdeg.dev_attr.attr,
	NULL,
};

static const struct attribute_group ssc_hinge_attribute_group = {
	.attrs = ssc_hinge_attributes,
};

static const struct iio_event_spec ssc_hinge_events[] = {
	{
		.type = IIO_EV_TYPE_CHANGE,
		.dir = IIO_EV_DIR_NONE,
	},
};

static const struct iio_chan_spec ssc_hinge_channels[] = {
	{
		.type = IIO_ANGL,
		.info_mask_separate = BIT(IIO_CHAN_INFO_RAW),
		.info_mask_shared_by_type = BIT(IIO_CHAN_INFO_SCALE),
		.event_spec = ssc_hinge_events,
		.num_event_specs = ARRAY_SIZE(ssc_hinge_events),
		.scan_index = -1,
	},
};

static const struct iio_info ssc_hinge_info = {
	.read_raw = ssc_hinge_read_raw,
	.attrs = &ssc_hinge_attribute_group,
};

static int __init ssc_hinge_init(void)
{
	struct ssc_hinge_state *state;
	struct iio_dev *indio_dev;
	int ret;

	indio_dev = iio_device_alloc(NULL, sizeof(*state));
	if (!indio_dev)
		return -ENOMEM;

	state = iio_priv(indio_dev);
	mutex_init(&state->lock);

	indio_dev->name = "qcom-ssc-hinge";
	indio_dev->info = &ssc_hinge_info;
	indio_dev->modes = INDIO_DIRECT_MODE;
	indio_dev->channels = ssc_hinge_channels;
	indio_dev->num_channels = ARRAY_SIZE(ssc_hinge_channels);

	ret = iio_device_register(indio_dev);
	if (ret) {
		iio_device_free(indio_dev);
		return ret;
	}

	ssc_hinge_iio_dev = indio_dev;
	return 0;
}

static void __exit ssc_hinge_exit(void)
{
	iio_device_unregister(ssc_hinge_iio_dev);
	iio_device_free(ssc_hinge_iio_dev);
}

module_init(ssc_hinge_init);
module_exit(ssc_hinge_exit);

MODULE_AUTHOR("Surface Duo 2 postmarketOS porting project");
MODULE_DESCRIPTION("Qualcomm SSC userspace-to-IIO hinge angle bridge");
MODULE_LICENSE("GPL");
