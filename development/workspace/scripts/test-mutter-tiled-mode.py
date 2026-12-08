#!/usr/bin/env python3
"""Compile the exact mode-selection functions with small data-only test doubles.

This is not a replacement for Mutter's full monitor/session tests.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'out/mutter-touch/mutter-50.4/src/backends/meta-monitor.c'
PATCH = (Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'pocketblue-packages/surface-duo2/mutter/match-preferred-tiled-mode.patch').resolve()
PRELUDE = r'''
#include <stdio.h>
#include <stddef.h>
typedef int gboolean;
typedef struct { int width, height; double refresh_rate; int refresh_rate_mode, flags; } MetaCrtcModeInfo;
typedef struct { MetaCrtcModeInfo info; } MetaCrtcMode;
typedef struct {
  struct { unsigned tile_w, tile_h; } tile_info;
  MetaCrtcMode *preferred_mode;
  unsigned n_modes;
  MetaCrtcMode **modes;
} MetaOutputInfo;
typedef struct { MetaOutputInfo info; } MetaOutput;
static const MetaOutputInfo *meta_output_get_info(MetaOutput *o) { return &o->info; }
static const MetaCrtcModeInfo *meta_crtc_mode_get_info(MetaCrtcMode *m) { return &m->info; }
'''
TESTS = r'''
int main(void) {
  MetaCrtcMode m60={{1344,1892,60,0,0}}, m90={{1344,1892,90,0,0}};
  MetaCrtcMode duplicate={{1344,1892,90,0,0}}, vrr={{1344,1892,90,1,0}};
  MetaCrtcMode flagged={{1344,1892,90,0,1}}, small={{800,600,90,0,0}};
  MetaCrtcMode absent={{1344,1892,75,0,0}};
  MetaCrtcMode *modes[]={&duplicate,&m60,&m90,&vrr,&flagged,&small};
  MetaOutput output={{{1344,1892},&m90,6,modes}};
  int failures=0;
#define CHECK(label, ref, expected) do { \
  if (find_tiled_crtc_mode(&output, ref) != expected) { \
    fprintf(stderr,"FAIL: %s\n",label); failures++; \
  } else puts("PASS: " label); \
} while(0)
  CHECK("requested 60 does not use preferred 90", &m60, &m60);
  CHECK("matching preferred wins over equivalent earlier mode", &m90, &m90);
  CHECK("refresh-rate mode matches", &vrr, &vrr);
  CHECK("flags match", &flagged, &flagged);
  CHECK("unsupported refresh returns no mode", &absent, NULL);
  output.info.preferred_mode=&small;
  CHECK("non-tiled preferred falls back", &m60, &m60);
  output.info.preferred_mode=&m60;
  CHECK("reverse 90 request with preferred 60", &m90, &duplicate);
  return failures ? 1 : 0;
}
'''

with tempfile.TemporaryDirectory(prefix='duo2-mutter-mode-test-') as directory:
    root = Path(directory)
    copied = root / 'src/backends/meta-monitor.c'
    copied.parent.mkdir(parents=True)
    copied.write_text(SOURCE.read_text())
    for patched in (False, True):
        if patched:
            subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=root, check=True)
        source = copied.read_text()
        start = source.rindex('static gboolean', 0, source.index('is_crtc_mode_tiled ('))
        end = source.index('\nstatic MetaMonitorMode *\ncreate_tiled_monitor_mode', start)
        unit = root / 'test.c'
        unit.write_text(PRELUDE + source[start:end] + TESTS)
        binary = root / 'test'
        subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', str(unit), '-o', str(binary)], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True)
        print(('PATCHED' if patched else 'BASELINE') + ':\n' + result.stdout + result.stderr)
        if patched and result.returncode != 0:
            raise SystemExit('Patched regression failed')
        if not patched and (result.returncode == 0 or 'FAIL: requested 60' not in result.stderr):
            raise SystemExit('Baseline did not reproduce the bug')
