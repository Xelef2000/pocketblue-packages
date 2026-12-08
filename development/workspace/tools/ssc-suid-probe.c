#include <stdio.h>

typedef int gboolean;
typedef unsigned int guint;
typedef unsigned long long guint64;
typedef void *gpointer;
typedef struct _GMainLoop GMainLoop;
typedef struct _GObject GObject;
typedef struct _GAsyncResult GAsyncResult;
typedef struct _SSCSensor SSCSensor;
typedef struct {
	guint domain;
	int code;
	char *message;
} GError;

extern GMainLoop *g_main_loop_new(gpointer context, gboolean running);
extern void g_main_loop_run(GMainLoop *loop);
extern void g_main_loop_quit(GMainLoop *loop);
extern void g_main_loop_unref(GMainLoop *loop);
extern guint g_timeout_add_seconds(guint interval,
	gboolean (*function)(gpointer), gpointer data);
extern void g_error_free(GError *error);
extern void g_free(gpointer mem);
extern void g_object_get(gpointer object, const char *first_property_name, ...);
extern void g_object_unref(gpointer object);
extern void ssc_sensor_new(char *data_type, gpointer cancellable,
	void (*callback)(GObject *, GAsyncResult *, gpointer), gpointer user_data);
extern SSCSensor *ssc_sensor_new_finish(GAsyncResult *res, GError **error);

#define FALSE 0
#define G_SOURCE_REMOVE 0

static GMainLoop *loop;
static int result = 2;

static void sensor_ready(GObject *source, GAsyncResult *res, gpointer user_data)
{
	GError *error = NULL;
	SSCSensor *sensor;
	guint64 uid_high = 0, uid_low = 0;
	gboolean available = FALSE;
	char *data_type = NULL;

	sensor = ssc_sensor_new_finish(res, &error);
	if (!sensor) {
		fprintf(stderr, "%s: unavailable: %s\n", (char *)user_data,
			error ? error->message : "unknown error");
		if (error)
			g_error_free(error);
		result = 1;
		g_main_loop_quit(loop);
		return;
	}

	g_object_get(sensor,
		"data-type", &data_type,
		"uid-high", &uid_high,
		"uid-low", &uid_low,
		"available", &available,
		NULL);
	printf("%s: available=%d suid=%016llx:%016llx\n",
		data_type, available,
		(unsigned long long)uid_high, (unsigned long long)uid_low);
	g_free(data_type);
	g_object_unref(sensor);
	result = 0;
	g_main_loop_quit(loop);
}

static gboolean timed_out(gpointer user_data)
{
	fprintf(stderr, "%s: timed out\n", (char *)user_data);
	result = 124;
	g_main_loop_quit(loop);
	return G_SOURCE_REMOVE;
}

int main(int argc, char **argv)
{
	if (argc != 2) {
		fprintf(stderr, "usage: %s DATA_TYPE\n", argv[0]);
		return 2;
	}

	loop = g_main_loop_new(NULL, FALSE);
	g_timeout_add_seconds(5, timed_out, argv[1]);
	ssc_sensor_new(argv[1], NULL, sensor_ready, argv[1]);
	g_main_loop_run(loop);
	g_main_loop_unref(loop);
	return result;
}
