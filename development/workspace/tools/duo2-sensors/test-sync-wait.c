/* Offline test of the actual patched libssc common source, no SSC hardware. */
#include "libssc-common-private.h"
#include <time.h>
#include <glib.h>

static void finish(SyncContext *ctx) {
    g_mutex_lock(&ctx->mutex);
    ctx->finished = TRUE;
    g_cond_signal(&ctx->condition);
    g_mutex_unlock(&ctx->mutex);
}
static gboolean timeout_finish(gpointer data) {
    finish(data);
    return G_SOURCE_REMOVE;
}
static gpointer thread_finish(gpointer data) {
    g_usleep(150000);
    finish(data);
    return NULL;
}
static double cpu_seconds(void) {
    struct timespec t;
    g_assert_cmpint(clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t), ==, 0);
    return t.tv_sec + t.tv_nsec / 1e9;
}
static void clear_without_result(SyncContext *ctx) {
    g_mutex_clear(&ctx->mutex);
    g_cond_clear(&ctx->condition);
}
static void test_main_context(void) {
    SyncContext ctx;
    ssc_common_init_sync_context(&ctx);
    double before = cpu_seconds();
    g_timeout_add(250, timeout_finish, &ctx);
    ssc_common_wait_sync_context(&ctx);
    double used = cpu_seconds() - before;
    g_assert_cmpfloat(used, <, 0.15);
    clear_without_result(&ctx);
}
static void test_thread_signal(void) {
    SyncContext ctx;
    ssc_common_init_sync_context(&ctx);
    GThread *thread = g_thread_new("finish", thread_finish, &ctx);
    ssc_common_wait_sync_context(&ctx);
    g_thread_join(thread);
    clear_without_result(&ctx);
}
int main(int argc, char **argv) {
    g_test_init(&argc, &argv, NULL);
    g_test_add_func("/sync/main-context-idle-cpu", test_main_context);
    g_test_add_func("/sync/other-thread-completion", test_thread_signal);
    return g_test_run();
}
