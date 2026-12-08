#!/usr/bin/env python3
"""Test exact interpolation function using synthetic phase-aligned profiles."""
import sys
from pathlib import Path
import subprocess
import tempfile

source = Path(sys.argv[1]).read_text()
start = source.index('\t[[nodiscard]] f64 interpolate_position(')
end = source.index('\n\t[[nodiscard]] f64 interpolate_frequency', start)
body = source[start:end]
prefix = r'''
#include <algorithm>
#include <array>
#include <cmath>
#include <cassert>
#include <cstdint>
using f64=double; using u8=uint8_t;
namespace casts { template<class T, class U> T to(U x) { return static_cast<T>(x); } }
namespace ipts::protocol::dft {
constexpr int NUM_COMPONENTS=9;
struct Row { int first; std::array<int16_t,9> real{},imag{}; };
}
struct Decoder {
 struct { double dft_position_min_amp=50, dft_position_exp=-.7; } m_config;
'''
suffix = r'''
};
ipts::protocol::dft::Row profile(int first, double centre, int lo, int hi) {
 ipts::protocol::dft::Row r; r.first=first;
 for(int i=0;i<9;i++) if(first+i>=lo && first+i<=hi) {
  double d=first+i-centre;
  r.real[i]=std::lround(20000*std::pow(1+d*d,-1/.7));
 }
 return r;
}
int main() {
 Decoder d;
 auto left=profile(-4,-.4,0,20), right=profile(16,20.4,0,20);
 assert(std::abs(d.interpolate_position(left,true)+.4)<.01);
 assert(std::abs(d.interpolate_position(right,true)-20.4)<.01);
 assert(d.interpolate_position(left)==0);
 assert(d.interpolate_position(right)==20);
 auto centre=profile(6,10.2,0,20);
 assert(d.interpolate_position(centre)==d.interpolate_position(centre,true));
 assert(std::abs(d.interpolate_position(centre,true)-10.2)<.01);
 auto extreme=profile(-4,-1,0,20);
 assert(d.interpolate_position(extreme,true)>=-.5);
 ipts::protocol::dft::Row empty{};
 assert(std::isnan(d.interpolate_position(empty,true)));
 auto weak_inner=profile(16,20.4,0,20);
 for(auto &v:weak_inner.real) v=std::lround(v/100.0);
 assert(std::isnan(d.interpolate_position(weak_inner)));
 assert(std::isfinite(d.interpolate_position(weak_inner,true)));
 assert(std::abs(d.interpolate_position(weak_inner,true)-20.4)<.1);
 // Vertical uses the peak but retains legacy bounds and normalization.
 assert(std::isfinite(d.interpolate_position(weak_inner,false,true)));
 assert(d.interpolate_position(weak_inner,false,true)==20);
 assert(d.interpolate_position(left,false,true)==0);
 assert(d.interpolate_position(right,false,true)==20);
 assert(d.interpolate_position(centre,false,true)==d.interpolate_position(centre));
 assert(std::isnan(d.interpolate_position(empty,false,true)));
 auto wrong_phase=weak_inner;
 wrong_phase.real[2]=-wrong_phase.real[2];
 assert(std::isnan(d.interpolate_position(wrong_phase,true)));
 assert(std::isnan(d.interpolate_position(wrong_phase,false,true)));
 // Coordinate-only right-edge path leaves all other interpolation modes alone.
 assert(d.interpolate_position(left,true,false,true)==d.interpolate_position(left,true));
 assert(d.interpolate_position(centre,true,false,true)==d.interpolate_position(centre,true));
 assert(d.interpolate_position(right,false,true,true)==d.interpolate_position(right,false,true));
 assert(std::isnan(d.interpolate_position(empty,true,false,true)));
 double previous=-1;
 for(int n=0;n<=140;n++) {
  const double position=19.4+n*.01;
  auto r=profile(position<19.5?15:16,position,0,20);
  double current=d.interpolate_position(r,true,false,true);
  assert(std::isfinite(current));
  assert(current>=previous-.002);
  if(n) assert(current-previous<.03); // Includes window transition.
  assert(current<=20.5);
  previous=current;
 }
 assert(previous==20.5); // Outer half-cell endpoint remains reachable.
 auto overshoot=profile(16,20.3,0,20);
 assert(d.interpolate_position(overshoot,true,false,true)<d.interpolate_position(overshoot,true));
 auto top=profile(-4,-.4,0,29), interior=profile(12,16.2,0,29);
 assert(d.interpolate_position(top,false,true,false,true)==d.interpolate_position(top,false,true));
 assert(d.interpolate_position(interior,false,true,false,true)==d.interpolate_position(interior,false,true));
 assert(d.interpolate_position(right,true,false,true,true)==d.interpolate_position(right,true,false,true));
 previous=-1;
 for(int n=0;n<=170;n++) {
  double position=28.4+n*.01;
  auto r=profile(position<28.5?24:25,position,0,29);
  double current=d.interpolate_position(r,false,true,false,true);
  assert(std::isfinite(current));
  assert(current>=previous-.002);
  if(n) assert(current-previous<.03);
  assert(current<=29);
  previous=current;
 }
 assert(previous==29); // No permanent post-clamp inset of the endpoint.
 assert(std::isnan(d.interpolate_position(empty,false,true,false,true)));
}
'''
with tempfile.TemporaryDirectory(prefix='duo2-cell-tests-') as tmp:
    binary=str(Path(tmp)/'test')
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                    '-fsanitize=undefined','-x','c++','-','-o',binary],
                   input=prefix+body+suffix,text=True,check=True)
    subprocess.run([binary],check=True)
print('PASS: exact interpolation; half-cell edges, legacy bounds, interior, weak signal')
