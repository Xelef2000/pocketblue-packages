/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Event-driven lid switch using the existing libssc/GLib sensor transport. */
#include <glib-unix.h>
#include <linux/uinput.h>
#include <fcntl.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include "libssc-sensor.h"
#include "hall-event.h"

static GMainLoop *loop;
static SSCSensor *sensor;
static GObject *client;
static int output = -1, last = -1, result;
static gboolean emit;
static guint startup_timeout;
static gboolean stop(gpointer unused) {
    (void)unused; g_main_loop_quit(loop); return G_SOURCE_REMOVE;
}
static void fail(const char *reason) {
    g_printerr("lid error: %s\n", reason); result = 1; stop(NULL);
}
static gboolean startup_expired(gpointer unused) {
    (void)unused; startup_timeout = 0; fail("no valid initial Hall sample within 45 seconds");
    return G_SOURCE_REMOVE;
}
static int create_input(void) {
    struct uinput_setup setup = {.id = {.bustype = BUS_VIRTUAL, .vendor = 0x045e, .product = 0x0c21}};
    snprintf(setup.name, sizeof(setup.name), "Surface Duo 2 Lid Switch");
    output = open("/dev/uinput", O_WRONLY | O_NONBLOCK | O_CLOEXEC);
    if (output < 0 || ioctl(output, UI_SET_EVBIT, EV_SW) < 0 ||
        ioctl(output, UI_SET_SWBIT, SW_LID) < 0 ||
        ioctl(output, UI_DEV_SETUP, &setup) < 0 || ioctl(output, UI_DEV_CREATE) < 0) return -1;
    return 0;
}
static void report(GObject *obj, guint id, guint64 high, guint64 low, GArray *bytes, gpointer unused) {
    (void)obj; (void)unused;
    if (id != 770 || high != 0x003335303235204cULL || low != 0x4c4148204d484f52ULL) return;
    int closed = hall_closed((const uint8_t*)bytes->data, bytes->len);
    if (closed < 0) {g_warning("Ignoring invalid/unreliable Hall event"); return;}
    if (startup_timeout) {g_source_remove(startup_timeout); startup_timeout = 0;}
    if (closed == last) return;
    if (emit) {
        if (output < 0 && create_input() < 0) {fail(strerror(errno)); return;}
        struct input_event events[] = {
            {.type = EV_SW, .code = SW_LID, .value = closed},
            {.type = EV_SYN, .code = SYN_REPORT},
        };
        ssize_t written;
        do {written = write(output, events, sizeof(events));} while (written < 0 && errno == EINTR);
        if (written != sizeof(events)) {fail("unable to write lid event"); return;}
    }
    last = closed;
    g_message("lid=%s mode=%s", closed ? "closed" : "open", emit ? "emit" : "observe");
}
static void opened(GObject *obj, GAsyncResult *res, gpointer unused) {
    (void)unused; GError *error = NULL;
    if (!ssc_sensor_open_finish((SSCSensor*)obj, res, &error)) {
        fail(error ? error->message : "sensor open failed"); g_clear_error(&error);
    }
}
static void ready(GObject *obj, GAsyncResult *res, gpointer unused) {
    (void)obj; (void)unused; GError *error = NULL; guint64 high, low;
    sensor = ssc_sensor_new_finish(res, &error);
    if (!sensor) {fail(error ? error->message : "discovery failed"); g_clear_error(&error); return;}
    g_object_get(sensor, "client", &client, "uid-high", &high, "uid-low", &low, NULL);
    if (high != 0x003335303235204cULL || low != 0x4c4148204d484f52ULL) {
        fail("discovered Hall sensor is not the validated closed-lid endpoint"); return;
    }
    g_signal_connect(client, "report", G_CALLBACK(report), NULL);
    ssc_sensor_open(sensor, NULL, opened, NULL);
}
int main(int argc, char **argv) {
    if (argc != 2 || (strcmp(argv[1], "--observe") && strcmp(argv[1], "--emit"))) {
        fprintf(stderr, "usage: %s --observe|--emit\n", argv[0]); return 2;
    }
    gchar *compatible = NULL; gsize len;
    if (!g_file_get_contents("/proc/device-tree/compatible", &compatible, &len, NULL)) return 1;
    gboolean duo = FALSE;
    for (gsize i = 0; i < len;) {
        gsize n = strnlen(compatible + i, len - i);
        if (n == strlen("microsoft,surface-duo2") && !memcmp(compatible+i,"microsoft,surface-duo2",n)) duo = TRUE;
        i += n + 1;
    }
    g_free(compatible);
    if (!duo) {fprintf(stderr, "Not a Surface Duo 2\n"); return 1;}
    emit = !strcmp(argv[1], "--emit");
    loop = g_main_loop_new(NULL, FALSE);
    g_unix_signal_add(SIGTERM, stop, NULL); g_unix_signal_add(SIGINT, stop, NULL);
    startup_timeout = g_timeout_add_seconds(45, startup_expired, NULL);
    ssc_sensor_new("hall", NULL, ready, NULL);
    g_main_loop_run(loop);
    if (output >= 0) {ioctl(output, UI_DEV_DESTROY); close(output);}
    /* Process exit closes the SSC connection and releases its subscription. */
    return result;
}
