#!/usr/bin/env python3
"""Compile the exact primary tilt block with measurement stubs; not full replay."""
from pathlib import Path
import subprocess
import sys
import tempfile

source=Path(sys.argv[1]).read_text()
marker=source.index('// Secondary edge measurements may disappear;')
start=source.rfind('\t\tif (is_surface_duo_2)',0,marker)
end=source.index('\n\t\tif (is_surface_duo_2) {\n\t\t\tconst auto &row',marker)
body=source[start:end]
prefix=r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <limits>
#include <optional>
#include <utility>
using f64=double;
struct Row { unsigned magnitude=20000; double position=0; int first=0; };
struct Window { std::array<Row,2> x{},y{}; unsigned group=0; };
struct Decoder {
 struct {
   std::optional<std::pair<double,double>> value;
   auto select(unsigned, int) const { return value; }
 } m_d6_secondary_tilt;
 struct { unsigned dft_tilt_min_mag=10000; bool invert_x=false,invert_y=false;
          double width=100,height=100,dft_tilt_distance=10; } m_config;
 struct { double azimuth=.7,altitude=.4; } m_stylus;
 double interpolate_position(const Row &r,bool=false) { return r.position; }
 void update(Window dft,bool is_surface_duo_2) {
 double x=.5,y=.5,width=42,height=30;
'''
suffix=r'''
 }
};
int main() {
 Decoder d; Window w;
 w.x[1].position=15; w.y[1].position=21;
 d.update(w,true); assert(d.m_stylus.altitude>0);
 auto good=d.m_stylus;
 w.x[1].magnitude=10000; // exact threshold is invalid
 d.update(w,true); assert(d.m_stylus.altitude==0 && d.m_stylus.azimuth==0);
 d.m_stylus=good; d.update(w,false);
 assert(d.m_stylus.altitude==good.altitude && d.m_stylus.azimuth==good.azimuth);
 w.x[1].magnitude=20000; d.update(w,true);
 assert(d.m_stylus.altitude==good.altitude);
 w.y[1].magnitude=0; d.update(w,true); assert(d.m_stylus.altitude==0);
 w.y[1].magnitude=20000; d.update(w,true); assert(d.m_stylus.altitude>0);
 w.x[1].position=std::numeric_limits<double>::quiet_NaN();
 d.update(w,true); assert(d.m_stylus.altitude==0 && d.m_stylus.azimuth==0);
 w.x[1].position=15; d.update(w,true); assert(d.m_stylus.altitude>0);
 w.y[1].position=std::numeric_limits<double>::quiet_NaN();
 d.update(w,true); assert(d.m_stylus.altitude==0 && d.m_stylus.azimuth==0);
 // Guarded helper result is used only when direct calculation is unavailable.
 d.m_d6_secondary_tilt.value=std::pair{.3,.4};
 d.update(w,true); assert(std::abs(d.m_stylus.altitude-std::asin(.5))<1e-12);
 w.y[1].position=21;
 d.update(w,true); assert(d.m_stylus.altitude==good.altitude);
 d.m_d6_secondary_tilt.value.reset();
 w.y[1].magnitude=0; d.update(w,true); assert(d.m_stylus.altitude==0);
}
'''
with tempfile.TemporaryDirectory(prefix='duo2-tilt-test-') as directory:
    binary=str(Path(directory)/'test')
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                    '-fsanitize=undefined','-x','c++','-','-o',binary],
                   input=prefix+body+suffix,text=True,check=True)
    subprocess.run([binary],check=True)
print('PASS: exact primary tilt block; weak axes, threshold, invalid fit, recovery, non-D6 unchanged, fallback and direct precedence')
