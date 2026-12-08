#include "../pmaports-duo2-input-work/temp/iptsd/d6-writing-filter.hpp"
#include <cassert>
#include <limits>

int main()
{
    iptsd::core::D6WritingFilter f;
    double x=.2,y=.3;
    f.update(x,y,true,false,0,0); assert(x==.2&&y==.3);
    x=.3; y=.4; f.update(x,y,true,false,0,16);
    assert(std::abs(x-(.2+.1*2/3))<1e-12);
    assert(std::abs(y-(.3+.1*2/3))<1e-12);
    x=.7; f.update(x,y,false,false,0,17); assert(x==.7); // hover unfiltered
    x=.2; f.update(x,y,true,false,0,18); assert(x==.2); // new stroke exact
    x=.8; f.update(x,y,true,false,1,19); assert(x==.8); // panel reset
    x=.9; f.update(x,y,true,true,1,20); assert(x==.9); // tool reset
    x=.6; f.update(x,y,true,true,1,61); assert(x==.6); // gap reset
    x=.5; f.update(x,y,true,true,1,60); assert(x==.5); // backwards clock
    x=.4; f.update(x,y,true,true,1,60); assert(x==.4); // duplicate timestamp
    f.reset(); x=.2; f.update(x,y,true,true,1,61); assert(x==.2);
    x=std::numeric_limits<double>::quiet_NaN();f.update(x,y,true,true,1,62);
    x=.3; f.update(x,y,true,true,1,63); assert(x==.3);
    // No endpoint inset: constant input converges to the exact coordinate.
    for(int i=1;i<200;i++) {x=1;y=1;f.update(x,y,true,true,1,63+i*15);}
    assert(x>1-1e-12&&y>1-1e-12);
}
