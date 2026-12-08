#include "d6-mpp2-boundary.hpp"
#include <cassert>
#include <iostream>
#include <limits>

int main() {
    iptsd::core::D6Mpp2Boundary c;
    assert(c.select(.9,true,37,1)==.9);
    c.capture(1,1,37,.99);
    assert(c.select(.9,true,37,2)==.99);
    assert(c.select(.9,false,37,2)==.9); // interior
    assert(c.select(.9,true,16,2)==.9); // other boundary/panel
    assert(c.select(.9,true,37,1)==.9); // duplicate group
    assert(c.select(.9,true,37,3)==.9); // missing alternate
    assert(c.select(.9,true,37,std::nullopt)==.9);
    c.capture(2,3,37,.99); // invalid matching clears previous sample
    assert(c.select(.9,true,37,2)==.9);
    c.capture(3,3,37,std::numeric_limits<double>::quiet_NaN());
    assert(c.select(.9,true,37,4)==.9);
    c.capture(3,3,37,1.1);
    assert(c.select(.9,true,37,4)==.9);
    c.capture(3,3,37,.99);
    c.reset();
    assert(c.select(.9,true,37,4)==.9);
    c.capture(UINT32_MAX,UINT32_MAX,37,.99);
    assert(c.select(.9,true,37,0)==.99);
    c.capture(10,10,37,.99,100);
    assert(c.select(.9,true,37,11,150)==.99);
    assert(c.select(.9,true,37,11,151)==.9);
    assert(c.select(.9,true,37,11,99)==.9);
    iptsd::core::D6Mpp2Boundary vertical;
    vertical.capture(20,20,25+256*16,.98,1000);
    assert(vertical.select(.9,true,25+256*16,21,1015)==.98);
    assert(vertical.select(.9,true,25+256*37,21,1015)==.9); // other panel
    assert(vertical.select(.9,true,-4+256*16,21,1015)==.9); // other vertical edge
    assert(vertical.select(.9,false,25+256*16,21,1015)==.9); // interior
    vertical.reset();
    assert(vertical.select(.9,true,25+256*16,21,1015)==.9);
    std::cout << "PASS: exact previous-group selection, fallback, reset, rollover\n";
}
