#!/usr/bin/env python3
"""Exercise the real netlink completion function with AddressSanitizer."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HEADER = r'''
#include <gio/gio.h>
#include <linux/netlink.h>
typedef gboolean (*MsgFunc)(GTask *, struct nlmsghdr *, GError **);
typedef struct { GHashTable *transactions; } MMNetlink;
typedef struct {
    MMNetlink *self;
    guint32 sequence_id;
    GSource *timeout_source;
    GTask *completion_task;
    MsgFunc completion_fn;
} Transaction;
'''
MAIN = r'''
static gboolean done(GTask *task, struct nlmsghdr *hdr, GError **error) {
    (void)hdr; (void)error; g_task_return_boolean(task, TRUE); return TRUE;
}
int main(void) {
    MMNetlink self = {.transactions = g_hash_table_new_full(g_direct_hash, g_direct_equal, NULL, g_free)};
    GTask *task = g_task_new(NULL, NULL, NULL, NULL);
    Transaction *tr = g_new0(Transaction, 1);
    tr->self = &self; tr->sequence_id = 3;
    tr->completion_task = g_object_ref(task); tr->completion_fn = done;
    g_hash_table_insert(self.transactions, GUINT_TO_POINTER(3), tr);
    struct nlmsghdr hdr = {0};
    transaction_complete(tr, &hdr, 0);
    g_assert_true(g_task_propagate_boolean(task, NULL));
    g_assert_cmpuint(g_hash_table_size(self.transactions), ==, 0);
    g_object_unref(task); g_hash_table_unref(self.transactions);
    return 0;
}
'''

def extract(path):
    s = Path(path).read_text()
    start = s.index('static void\ntransaction_complete (')
    return s[start:s.index('\nstatic void\n', start + 1)]

flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gio-2.0'], text=True).split()
with tempfile.TemporaryDirectory() as td:
    for name, path in zip(('original','patched'), sys.argv[1:], strict=True):
        source = Path(td)/f'{name}.c'; binary = Path(td)/name
        source.write_text(HEADER + extract(path) + MAIN)
        subprocess.run([os.environ.get('CC', 'cc'),'-g','-O1','-fsanitize=address',str(source),'-o',str(binary),*flags],check=True)
        result = subprocess.run([str(binary)],capture_output=True,text=True,
                                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0', 'LD_LIBRARY_PATH':subprocess.check_output(['pkg-config','--variable=libdir','gio-2.0'],text=True).strip()})
        if name == 'original':
            assert result.returncode != 0 and 'heap-use-after-free' in result.stderr, result.stderr
            print('original: AddressSanitizer reproduced heap-use-after-free')
        else:
            assert result.returncode == 0, result.stderr
            print('patched: completion callback returned success after transaction removal; ASan clean')
