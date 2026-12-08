#!/usr/bin/env python3
"""Compile the real counting functions against a minimal bearer-list fixture.

Usage: check-bearer-count.py original-mm-iface-modem.c patched-mm-iface-modem.c
The original must abort for the IPA case (zero plain slots, one active mux);
the fixed source must pass plain, multiplexed and mixed active-list checks.
"""
from pathlib import Path
import resource
import subprocess
import sys
import tempfile

HEADER = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>
typedef unsigned guint;
typedef bool gboolean;
typedef int GError;
typedef unsigned MMIfaceModemCountBearersFlags;
enum {MM_IFACE_MODEM_COUNT_BEARERS_FLAG_ACTIVE=1,
MM_IFACE_MODEM_COUNT_BEARERS_FLAG_CONNECTED=2,
MM_IFACE_MODEM_COUNT_BEARERS_FLAG_MULTIPLEXED=4};
typedef enum {MM_BEARER_STATUS_DISCONNECTED, MM_BEARER_STATUS_CONNECTING,
MM_BEARER_STATUS_CONNECTED} MMBearerStatus;
typedef struct { MMBearerStatus status; bool mux; } MMBaseBearer;
typedef struct {unsigned plain_max, mux_max, len; MMBaseBearer items[20];} MMBearerList;
typedef MMBearerList MMIfaceModem;
typedef void (*MMBearerListForeachFunc)(MMBaseBearer *, void *);
#define g_autoptr(T) T *
#define g_object_get(self,key,out,end) (*(out) = (self))
#define g_set_error(...) ((void)0)
#define FALSE false
#define TRUE true
#define MM_BASE_BEARER(b) (b)
#define MM_GDBUS_BEARER(b) (b)
#define g_assert(x) assert(x)
static MMBearerStatus mm_base_bearer_get_status(MMBaseBearer *b) {return b->status;}
static bool mm_gdbus_bearer_get_multiplexed(MMBaseBearer *b) {return b->mux;}
static guint mm_bearer_list_get_max_active(MMBearerList *l) {return l->plain_max;}
static guint mm_bearer_list_get_max_active_multiplexed(MMBearerList *l) {return l->mux_max;}
static void mm_bearer_list_foreach(MMBearerList *l, MMBearerListForeachFunc f, void *ctx) {
for (guint i=0;i<l->len;i++) f(&l->items[i],ctx);
}
'''
MAIN = r'''
int main(void) {
    MMBearerList ipa = {.plain_max=0, .mux_max=16, .len=1,
                       .items={{MM_BEARER_STATUS_CONNECTED,true}}};
    guint count=99, max=99;
    assert(mm_iface_modem_count_bearers(&ipa,1,&count,&max,NULL));
    assert(count==1 && max==16);
    assert(mm_iface_modem_count_bearers(&ipa,2,&count,&max,NULL));
    assert(count==1 && max==16);
    assert(mm_iface_modem_count_bearers(&ipa,4,&count,&max,NULL));
    assert(count==1 && max==16);
    MMBearerList mixed = {.plain_max=1, .mux_max=16, .len=3,
       .items={{MM_BEARER_STATUS_CONNECTED,false},{MM_BEARER_STATUS_CONNECTED,true},
               {MM_BEARER_STATUS_DISCONNECTED,false}}};
    assert(mm_iface_modem_count_bearers(&mixed,1,&count,&max,NULL));
    assert(count==2 && max==17);
    assert(mm_iface_modem_count_bearers(&mixed,4,&count,&max,NULL));
    assert(count==1 && max==16);
    MMBearerList plain = {.plain_max=1,.mux_max=0,.len=1,
                         .items={{MM_BEARER_STATUS_CONNECTED,false}}};
    assert(mm_iface_modem_count_bearers(&plain,1,&count,&max,NULL));
    assert(count==1 && max==1);
    return 0;
}
'''

def extract(path):
    text = Path(path).read_text()
    end = text.index('\n/*****************************************************************************/', text.index('mm_iface_modem_count_bearers ('))
    start = text.rfind('typedef struct {', 0, text.index('} CountBearersContext;'))
    return text[start:end]

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
with tempfile.TemporaryDirectory() as td:
    for name, path in zip(('original', 'patched'), sys.argv[1:], strict=True):
        source = Path(td)/f'{name}.c'; binary = Path(td)/name
        source.write_text(HEADER+extract(path)+MAIN)
        subprocess.run(['cc','-Wall','-Wextra','-Wno-unused-parameter',str(source),'-o',str(binary)],check=True)
        result=subprocess.run([str(binary)],capture_output=True,text=True)
        assert result.returncode == (-6 if name=='original' else 0), result.stderr
        print(f'{name}: '+('reproduced SIGABRT with an active IPA multiplexed bearer' if name=='original' else 'IPA, mixed and plain bearer cases passed'))
