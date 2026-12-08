#!/usr/bin/env python3
"""Compile the exact focus-serial function against minimal data-only doubles."""
from pathlib import Path
import subprocess
import tempfile

source = Path('out/mutter-touch/mutter-50.4/src/wayland/meta-wayland-tablet-tool.c').read_text()
start = source.index('gboolean\nmeta_wayland_tablet_tool_check_focus_serial (')
end = source.index('\n}', start)+2
function = source[start:end]
prefix = r'''
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
typedef int gboolean;
#define FALSE 0
#define TRUE 1
#define G_MAXUINT32 UINT32_MAX
struct wl_client { int unused; };
struct wl_resource { struct wl_client *client; };
typedef struct { struct wl_resource *resource; } Surface;
typedef struct { Surface *focus_surface; void *current_tablet; uint32_t proximity_serial; } MetaWaylandTabletTool;
static int invalid_calls;
static struct wl_client *wl_resource_get_client(struct wl_resource *resource) {
  if (!resource) { invalid_calls++; return NULL; }
  return resource->client;
}
'''
suffix = r'''
int main(void) {
  struct wl_client client, other;
  struct wl_resource resource = { &client };
  Surface surface = { &resource };
  MetaWaylandTabletTool tool = { &surface, &resource, 10 };
  assert(meta_wayland_tablet_tool_check_focus_serial(&tool, &client, 10));
  assert(!meta_wayland_tablet_tool_check_focus_serial(&tool, &other, 10));
  assert(!meta_wayland_tablet_tool_check_focus_serial(&tool, &client, 11));
  tool.current_tablet = NULL;
  assert(!meta_wayland_tablet_tool_check_focus_serial(&tool, &client, 10));
  tool.current_tablet = &resource;
  tool.focus_surface = NULL;
  assert(!meta_wayland_tablet_tool_check_focus_serial(&tool, &client, 10));
  tool.focus_surface = &surface;
  surface.resource = NULL;
  assert(!meta_wayland_tablet_tool_check_focus_serial(&tool, &client, 10));
  return invalid_calls ? 1 : 0;
}
'''
with tempfile.TemporaryDirectory(prefix='duo2-tablet-focus-') as directory:
    for patched in (False, True):
        body = function
        if patched:
            body = body.replace('  if (tool->current_tablet == NULL)',
                '  if (tool->focus_surface->resource == NULL)\n    return FALSE;\n  if (tool->current_tablet == NULL)')
        binary = str(Path(directory)/'test')
        subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-x', 'c', '-', '-o', binary],
                       input=prefix+body+suffix, text=True, check=True)
        result = subprocess.run([binary])
        assert result.returncode == (0 if patched else 1)
        print('patched: all six scenarios pass' if patched else 'baseline: NULL-resource call reproduced')
