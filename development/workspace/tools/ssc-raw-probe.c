/* Minimal diagnostic client for an arbitrary Qualcomm SSC data type.
 *
 * This deliberately uses libssc's exported generic SSCSensor API so a new
 * firmware sensor can be inspected before a typed libssc class is written.
 */
#include <stdint.h>
#include <stdio.h>

typedef int gboolean;
typedef unsigned int guint;
typedef uint32_t guint32;
typedef uint64_t guint64;
typedef void *gpointer;
typedef struct _GMainLoop GMainLoop;
typedef struct _GObject GObject;
typedef struct _GAsyncResult GAsyncResult;
typedef struct _SSCSensor SSCSensor;
typedef struct {
	char *data;
	guint len;
} GArray;
typedef struct {
	guint domain;
	int code;
	char *message;
} GError;

extern GMainLoop *g_main_loop_new(gpointer, gboolean);
extern void g_main_loop_run(GMainLoop *);
extern void g_main_loop_quit(GMainLoop *);
extern void g_main_loop_unref(GMainLoop *);
extern guint g_timeout_add_seconds(guint, gboolean (*)(gpointer), gpointer);
extern guint g_signal_connect_data(gpointer, const char *, gpointer, gpointer,
				   gpointer, guint);
extern void g_error_free(GError *);
extern void g_object_get(gpointer, const char *, ...);
extern void g_object_unref(gpointer);
extern void ssc_sensor_new(char *, gpointer,
			   void (*)(GObject *, GAsyncResult *, gpointer), gpointer);
extern SSCSensor *ssc_sensor_new_finish(GAsyncResult *, GError **);
extern void ssc_sensor_open(SSCSensor *, gpointer,
			    void (*)(GObject *, GAsyncResult *, gpointer), gpointer);
extern gboolean ssc_sensor_open_finish(SSCSensor *, GAsyncResult *, GError **);

#define FALSE 0
#define G_SOURCE_REMOVE 0

static GMainLoop *loop;
static SSCSensor *sensor;

static gboolean timed_out(gpointer unused)
{
	(void)unused;
	g_main_loop_quit(loop);
	return G_SOURCE_REMOVE;
}

static void report_received(gpointer client, guint32 msg_id, guint64 uid_high,
			    guint64 uid_low, GArray *buf, gpointer unused)
{
	guint i;

	(void)client;
	(void)unused;
	printf("report msg=%u suid=%016llx:%016llx len=%u data=",
	       msg_id, (unsigned long long)uid_high,
	       (unsigned long long)uid_low, buf->len);
	for (i = 0; i < buf->len; i++)
		printf("%02x", (unsigned char)buf->data[i]);
	putchar('\n');
	fflush(stdout);
}

static void sensor_opened(GObject *source, GAsyncResult *res, gpointer unused)
{
	GError *error = NULL;

	(void)source;
	(void)unused;
	if (!ssc_sensor_open_finish(sensor, res, &error)) {
		fprintf(stderr, "open failed: %s\n",
			error ? error->message : "unknown error");
		if (error)
			g_error_free(error);
		g_main_loop_quit(loop);
	}
}

static void sensor_ready(GObject *source, GAsyncResult *res, gpointer unused)
{
	GError *error = NULL;
	gpointer client = NULL;

	(void)source;
	(void)unused;
	sensor = ssc_sensor_new_finish(res, &error);
	if (!sensor) {
		fprintf(stderr, "discovery failed: %s\n",
			error ? error->message : "unknown error");
		if (error)
			g_error_free(error);
		g_main_loop_quit(loop);
		return;
	}

	g_object_get(sensor, "client", &client, NULL);
	g_signal_connect_data(client, "report", (gpointer)report_received,
			      NULL, NULL, 0);
	ssc_sensor_open(sensor, NULL, sensor_opened, NULL);
}

int main(int argc, char **argv)
{
	if (argc != 2) {
		fprintf(stderr, "usage: %s DATA_TYPE\n", argv[0]);
		return 2;
	}

	loop = g_main_loop_new(NULL, FALSE);
	g_timeout_add_seconds(60, timed_out, NULL);
	ssc_sensor_new(argv[1], NULL, sensor_ready, NULL);
	g_main_loop_run(loop);
	if (sensor)
		g_object_unref(sensor);
	g_main_loop_unref(loop);
	return 0;
}
