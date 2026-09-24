/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Feed Qualcomm SSC hinge events into the transitional IIO bridge. */

#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <glib-unix.h>
#include <glib.h>
#include <libssc.h>
#include <math.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

struct app_state {
	GMainLoop *loop;
	SSCSensorHinge *sensor;
	SSCSensorPosture *posture_sensor;
	int inject_fd;
	int posture;
	int firmware_posture;
};

static const char *firmware_posture_name(int posture)
{
	switch (posture) {
	case -1: return "unknown";
	case 0: return "closed";
	case 1: return "peek-right";
	case 2: return "peek-left";
	case 3: return "read";
	case 4: return "compose";
	case 5: return "open-dpm";
	case 6: return "open-dlm";
	case 7: return "brochure-right";
	case 8: return "tent-right";
	case 9: return "flip-portrait-right";
	case 10: return "flip-landscape-right";
	case 11: return "flip-portrait-left";
	case 12: return "flip-landscape-left";
	case 13: return "brochure-left";
	case 14: return "tent-left";
	case 15: return "ramp-right";
	case 16: return "ramp-left";
	case 99: return "undetermined";
	default: return NULL;
	}
}

static void firmware_posture_measurement(SSCSensorPosture *sensor, gint posture,
					 gpointer user_data)
{
	struct app_state *state = user_data;
	g_autoptr(GError) error = NULL;
	const char *name = firmware_posture_name(posture);
	char contents[64];

	(void)sensor;

	if (!name) {
		g_warning("Unknown firmware posture %d", posture);
		return;
	}
	if (posture == state->firmware_posture)
		return;

	state->firmware_posture = posture;
	g_snprintf(contents, sizeof(contents), "%s\n", name);
	if (!g_file_set_contents("/run/ssc-hinge-iio/firmware-posture",
				 contents, -1, &error))
		g_warning("Unable to publish firmware posture: %s", error->message);
	else
		g_message("firmware posture %s (%d)", name, posture);
}

enum hinge_posture {
	POSTURE_UNKNOWN,
	POSTURE_CLOSED,
	POSTURE_PEEK,
	POSTURE_BOOK,
	POSTURE_FLAT,
	POSTURE_CONVEX,
	POSTURE_FOLDED_BACK,
};

static const char *posture_name(enum hinge_posture posture)
{
	static const char *const names[] = {
		[POSTURE_UNKNOWN] = "unknown",
		[POSTURE_CLOSED] = "closed",
		[POSTURE_PEEK] = "peek",
		[POSTURE_BOOK] = "book",
		[POSTURE_FLAT] = "flat",
		[POSTURE_CONVEX] = "convex",
		[POSTURE_FOLDED_BACK] = "folded-back",
	};

	return names[posture];
}

static enum hinge_posture classify_posture(int angle, enum hinge_posture old)
{
	/* Stock ranges overlap; retaining the old state inside the overlap gives
	 * the intended hysteresis without adding arbitrary thresholds. */
	switch (old) {
	case POSTURE_CLOSED:
		if (angle <= 3000)
			return old;
		break;
	case POSTURE_PEEK:
		if (angle <= 1000)
			return POSTURE_CLOSED;
		if (angle < 35000)
			return old;
		break;
	case POSTURE_BOOK:
		if (angle < 30000)
			return POSTURE_PEEK;
		if (angle <= 145000)
			return old;
		break;
	case POSTURE_FLAT:
		if (angle < 135000)
			return POSTURE_BOOK;
		if (angle <= 225000)
			return old;
		break;
	case POSTURE_CONVEX:
		if (angle < 215000)
			return POSTURE_FLAT;
		if (angle < 339000)
			return old;
		break;
	case POSTURE_FOLDED_BACK:
		if (angle >= 320000)
			return old;
		break;
	default:
		break;
	}

	if (angle <= 1000)
		return POSTURE_CLOSED;
	if (angle < 30000)
		return POSTURE_PEEK;
	if (angle < 135000)
		return POSTURE_BOOK;
	if (angle <= 225000)
		return POSTURE_FLAT;
	if (angle < 320000)
		return POSTURE_CONVEX;
	return POSTURE_FOLDED_BACK;
}

static void update_posture(struct app_state *state, int angle_mdeg)
{
	enum hinge_posture posture;
	g_autoptr(GError) error = NULL;
	char contents[32];

	posture = classify_posture(angle_mdeg, state->posture);
	if ((int)posture == state->posture)
		return;

	state->posture = posture;
	g_snprintf(contents, sizeof(contents), "%s\n", posture_name(posture));
	if (!g_file_set_contents("/run/ssc-hinge-iio/posture", contents, -1,
				 &error))
		g_warning("Unable to publish posture: %s", error->message);
	else
		g_message("posture %s at %.3f degrees", posture_name(posture),
			  angle_mdeg / 1000.0);
}

static int open_iio_bridge(void)
{
	glob_t paths = { 0 };
	char path[512];
	char name[64];
	int fd = -1;
	FILE *stream;
	size_t i;

	if (glob("/sys/bus/iio/devices/iio:device*/name", 0, NULL, &paths))
		return -1;

	for (i = 0; i < paths.gl_pathc; i++) {
		stream = fopen(paths.gl_pathv[i], "re");
		if (!stream)
			continue;
		if (!fgets(name, sizeof(name), stream)) {
			fclose(stream);
			continue;
		}
		fclose(stream);
		name[strcspn(name, "\n")] = '\0';
		if (strcmp(name, "qcom-ssc-hinge"))
			continue;

		g_strlcpy(path, paths.gl_pathv[i], sizeof(path));
		path[strlen(path) - strlen("name")] = '\0';
		g_strlcat(path, "inject_angle_mdeg", sizeof(path));
		fd = open(path, O_WRONLY | O_CLOEXEC);
		if (fd >= 0)
			break;
	}

	globfree(&paths);
	return fd;
}

static void hinge_measurement(SSCSensorHinge *sensor, gfloat angle,
			      gint accuracy, gpointer user_data)
{
	struct app_state *state = user_data;
	char value[32];
	int angle_mdeg;
	int len;

	(void)sensor;

	angle_mdeg = lroundf(angle * 1000.0f);
	if (angle_mdeg < 0 || angle_mdeg > 360000) {
		g_warning("Ignoring out-of-range hinge angle %.3f", angle);
		return;
	}

	len = snprintf(value, sizeof(value), "%d\n", angle_mdeg);
	if (lseek(state->inject_fd, 0, SEEK_SET) < 0 ||
	    write(state->inject_fd, value, len) != len) {
		g_critical("Unable to publish hinge angle: %s", strerror(errno));
		g_main_loop_quit(state->loop);
		return;
	}

	g_debug("hinge %.3f degrees, accuracy %d", angle, accuracy);
	update_posture(state, angle_mdeg);
}

static gboolean quit_signal(gpointer user_data)
{
	struct app_state *state = user_data;

	g_main_loop_quit(state->loop);
	return G_SOURCE_REMOVE;
}

int main(void)
{
	struct app_state state = {
		.posture = POSTURE_UNKNOWN,
		.firmware_posture = INT_MIN,
	};
	g_autoptr(GError) error = NULL;
	int ret = 1;

	state.inject_fd = open_iio_bridge();
	if (state.inject_fd < 0) {
		g_printerr("qcom-ssc-hinge IIO bridge is unavailable\n");
		return 1;
	}

	state.loop = g_main_loop_new(NULL, FALSE);
	state.sensor = ssc_sensor_hinge_new_sync(NULL, &error);
	if (!state.sensor) {
		g_printerr("Unable to initialize hinge sensor: %s\n",
			   error ? error->message : "unknown error");
		goto out;
	}

	g_signal_connect(state.sensor, "measurement",
			 G_CALLBACK(hinge_measurement), &state);
	if (!ssc_sensor_hinge_open_sync(state.sensor, NULL, &error)) {
		g_printerr("Unable to open hinge sensor: %s\n",
			   error ? error->message : "unknown error");
		goto out;
	}

	state.posture_sensor = ssc_sensor_posture_new_sync(NULL, &error);
	if (!state.posture_sensor) {
		g_printerr("Unable to initialize firmware posture sensor: %s\n",
			   error ? error->message : "unknown error");
		goto out;
	}
	g_signal_connect(state.posture_sensor, "measurement",
			 G_CALLBACK(firmware_posture_measurement), &state);
	if (!ssc_sensor_posture_open_sync(state.posture_sensor, NULL, &error)) {
		g_printerr("Unable to open firmware posture sensor: %s\n",
			   error ? error->message : "unknown error");
		goto out;
	}

	g_unix_signal_add(SIGTERM, quit_signal, &state);
	g_unix_signal_add(SIGINT, quit_signal, &state);
	g_main_loop_run(state.loop);

	g_clear_error(&error);
	if (state.posture_sensor &&
	    !ssc_sensor_posture_close_sync(state.posture_sensor, NULL, &error))
		g_warning("Unable to close firmware posture sensor: %s",
			  error ? error->message : "unknown error");
	g_clear_error(&error);
	if (!ssc_sensor_hinge_close_sync(state.sensor, NULL, &error))
		g_warning("Unable to close hinge sensor: %s",
			  error ? error->message : "unknown error");
	ret = 0;

out:
	g_clear_object(&state.posture_sensor);
	g_clear_object(&state.sensor);
	g_clear_pointer(&state.loop, g_main_loop_unref);
	close(state.inject_fd);
	return ret;
}
