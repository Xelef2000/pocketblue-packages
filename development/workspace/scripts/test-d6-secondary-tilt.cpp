#include "../pmaports-duo2-input-work/temp/iptsd/d6-secondary-tilt.hpp"
#include <cassert>
#include <limits>

int main()
{
    iptsd::core::D6SecondaryTilt cache;
    assert(!cache.select(2, 1, 10));
    cache.capture(1, 1, 42, .3, .4, 100);
    assert(cache.select(2, 42, 100));
    assert(cache.select(2, 42, 125));
    assert(!cache.select(2, 42, 126));
    assert(!cache.select(2, 42, 99));
    assert(!cache.select(1, 42, 110));
    assert(!cache.select(3, 42, 110));
    assert(!cache.select(2, 43, 110));
    assert(!cache.select(std::nullopt, 42, 110));
    cache.reset(); // Lift/invalid report.
    assert(!cache.select(2, 42, 110));
    cache.capture(0xffffffffu, 0xffffffffu, 42, 0, 1, 100);
    assert(cache.select(0, 42, 110));
    cache.capture(1, 2, 42, .3, .4, 100);
    assert(!cache.select(2, 42, 110));
    for (double bad : {1.01, std::numeric_limits<double>::infinity(),
                       std::numeric_limits<double>::quiet_NaN()}) {
        cache.capture(1, 1, 42, .3, .4, 100);
        cache.capture(1, 1, 42, bad, 0, 101);
        assert(!cache.select(2, 42, 110));
        cache.capture(1, 1, 42, 0, bad, 101);
        assert(!cache.select(2, 42, 110));
    }
    cache.capture(1, 1, 42, .8, .8, 100);
    assert(!cache.select(2, 42, 110));
    cache.capture(1, 1, 42, .3, .4, 100);
    assert(cache.select(2, 42, 110)->first == .3);
}
