#include "../pmaports-duo2-input-work/temp/iptsd/d6-pen-owner.hpp"
#include <cassert>

int main()
{
    iptsd::core::D6PenOwner o;
    auto d=o.update(1,true,100000,0); assert(d.emit&&!d.release);
    d=o.update(0,false,0,1); assert(!d.emit&&!d.release);
    d=o.update(0,true,3000,2); assert(!d.emit&&!d.release);
    d=o.update(1,true,100000,15); assert(d.emit&&!d.release);
    d=o.update(1,false,0,20); assert(!d.emit&&d.release);
    d=o.update(0,true,120000,21); assert(d.emit&&!d.release);
    d=o.update(1,false,0,22); assert(!d.emit&&!d.release);
    d=o.update(1,true,130000,30); assert(!d.emit&&!d.release);
    d=o.update(1,true,130000,72); assert(d.emit&&d.release); // owner timeout
    d=o.update(0,true,600000,73); assert(!d.emit&&!d.release);
    d=o.update(1,true,130000,80); assert(d.emit&&!d.release);
    d=o.update(0,true,600000,88); assert(d.emit&&d.release);
    d=o.update(1,true,3000,89); assert(!d.emit&&!d.release);
    // A new challenge cannot reuse a stale first assertion.
    d=o.update(1,true,3000000,100); assert(!d.emit);
    o.update(0,true,600000,125);
    d=o.update(1,true,3000000,135); assert(!d.emit);
    d=o.update(1,true,3000000,150); assert(d.emit&&d.release);
    d=o.update(-1,true,1,151); assert(!d.emit&&!d.release);
    // Every emitted cross-panel contact must be separated by a release.
    iptsd::core::D6PenOwner random;
    unsigned seed=7;
    int published=-1;
    bool down=false;
    std::int64_t now=0;
    for(int i=0;i<10000;i++) {
        seed=seed*1664525u+1013904223u;
        const int panel=static_cast<int>((seed>>8)&1);
        const bool proximity=(seed&7)!=0;
        now+=static_cast<std::int64_t>((seed>>12)%60);
        auto result=random.update(panel,proximity,static_cast<double>((seed>>16)+2000),now);
        if(result.release) down=false;
        if(result.emit) {
            assert(proximity);
            assert(!down||published==panel);
            published=panel;
            down=true;
        }
    }
}
