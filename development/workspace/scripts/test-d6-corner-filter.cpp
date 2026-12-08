#include "d6-corner-filter.hpp"
#include <cassert>
#include <cmath>
#include <iostream>
#include <limits>

using iptsd::core::D6CornerFilter;
void close(double a, double b) { assert(std::abs(a-b)<1e-12); }

int main() {
    D6CornerFilter f;
    double x=.9, y=.8;
    f.update(x,y,true,4121,1,100);
    close(x,.9); close(y,.8);
    x=1; y=1;
    f.update(x,y,true,4121,2,115);
    close(x,.965); close(y,.93);
    x=.8; y=.7;
    f.update(x,y,false,4121,3,130); // interior bypass clears history
    close(x,.8); close(y,.7);
    x=1; y=1; f.update(x,y,true,4121,4,145); close(x,1);
    x=.8; f.update(x,y,true,9497,5,160); close(x,.8); // other panel
    x=.9; f.update(x,y,true,9497,7,175); close(x,.9); // group gap
    x=.8; f.update(x,y,true,9497,7,190); close(x,.8); // duplicate
    x=.9; f.update(x,y,true,9497,8,216); close(x,.9); // stale
    x=.8; f.update(x,y,true,9497,9,215); close(x,.8); // backwards
    x=.9; f.update(x,y,true,9497,10,215); close(x,.9); // same ms
    x=.8; f.update(x,y,true,9497,std::nullopt,230); close(x,.8);
    x=.9; f.update(x,y,true,9497,11,245); close(x,.9);
    f.reset(); x=.8; f.update(x,y,true,9497,12,260); close(x,.8);
    x=std::numeric_limits<double>::quiet_NaN();
    f.update(x,y,true,9497,13,275); assert(std::isnan(x));
    x=.9; f.update(x,y,true,9497,14,290); close(x,.9);
    x=1.1; f.update(x,y,true,9497,15,305); close(x,1.1);
    x=.8; f.update(x,y,true,9497,UINT32_MAX,320); close(x,.8);
    x=1; f.update(x,y,true,9497,0,345); close(x,.93); // wrap,25ms
    // Converges to a stationary value, unlike a deadband.
    for(unsigned i=1;i<50;i++) { x=1; y=1; f.update(x,y,true,9497,i,345+15*i); }
    close(x,1); close(y,1);
    // Synthetic ramp: extra lag ~.35/.65 frames, no accumulated bias.
    f.reset();
    for(unsigned i=0;i<100;i++) { x=.5+i*.001; y=.5; f.update(x,y,true,9497,i,15*i); }
    close(.599-x,.001*.35/.65);
    std::cout << "PASS: corner EMA, bypass/reset, groups/windows, time guards, convergence/ramp\n";
}
