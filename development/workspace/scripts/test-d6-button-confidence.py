#!/usr/bin/env python3
"""Compile the exact D6 gate with data-only doubles (not a full DFT replay)."""
import argparse
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('dft_header')
args = p.parse_args()
source = Path(args.dft_header).read_text()
start = source.index('\t\tif ((button || rubber) && m_info.vendor == 0x045e')
end = source.index('\n\t\tm_stylus.button', start)
gate = source[start:end]
prefix = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>
using u64 = uint64_t;
struct Row { uint32_t magnitude; };
struct Window { std::vector<Row> x, y; };
struct Info { unsigned vendor, product; };
bool apply(bool button, Window dft, Info m_info = {0x045e, 0x0c1d},
           bool rubber = false, bool *eraser = nullptr) {
'''
suffix = r'''
 if (eraser) *eraser = rubber;
 return button;
}
int main() {
 Window real{{{1000},{10}}, {{2000},{20}}};
 Window leak{{{10},{1000}}, {{20},{2000}}};
 assert(apply(true, real));
 assert(!apply(true, leak));
 assert(!apply(false, real));
 assert(apply(true, leak, {0x045e, 0x1234}));
 assert(apply(true, leak, {0x1234, 0x0c1d}));
 assert(!apply(true, {{{100},{100}}, {{100},{100}}}));
 assert(apply(true, {{{UINT32_MAX},{UINT32_MAX}}, {{UINT32_MAX},{0}}}));
 assert(!apply(true, {{{UINT32_MAX},{UINT32_MAX}}, {{0},{UINT32_MAX}}}));
 bool eraser = false;
 assert(!apply(false, real, {0x045e, 0x0c1d}, true, &eraser));
 assert(eraser);
 assert(!apply(false, leak, {0x045e, 0x0c1d}, true, &eraser));
 assert(!eraser);
 assert(!apply(false, leak, {0x045e, 0x1234}, true, &eraser));
 assert(eraser);
 assert(!apply(false, real, {0x045e, 0x0c1d}, false, &eraser));
 assert(!eraser);
 return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='duo2-button-confidence-') as directory:
    binary = str(Path(directory)/'test')
    subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=undefined', '-x', 'c++', '-', '-o', binary],
                   input=prefix+gate+suffix, text=True, check=True)
    subprocess.run([binary], check=True)
print('PASS: exact gate; device scope, assertion/release, ties and 64-bit sums')
