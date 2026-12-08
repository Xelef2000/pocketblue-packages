#include "d6-edge-filter.hpp"
#include <cassert>
#include <iostream>
#include <limits>

int main(int argc, char **)
{
    using iptsd::core::D6EdgeFilter;
    if (argc > 1) {
        D6EdgeFilter f;
        double x;
        int edge, truncated;
        std::uint32_t group;
        std::cout.precision(17);
        while (std::cin >> x >> truncated >> edge >> group)
            std::cout << f.update(x, truncated, edge, group) << '\n';
        return 0;
    }
    D6EdgeFilter f;
    assert(f.update(0, true, 16, 0) == 0);
    assert(f.update(2, true, 16, 1) == 1);
    assert(f.update(4, true, 16, 2) == 2); // one-sample ramp delay
    assert(f.update(6, true, 16, 3) == 4);
    assert(f.update(8, false, 16, 4) == 8); // interior bypass
    assert(f.update(10, true, 16, 5) == 10);
    assert(f.update(20, true, 37, 6) == 20); // another panel/edge
    assert(f.update(30, true, 37, 8) == 30); // missing frame
    assert(f.update(40, true, 37, 8) == 40); // duplicate
    assert(f.update(50, true, 37, std::nullopt) == 50);
    assert(f.update(60, true, 37, 9) == 60);
    f.reset();
    assert(f.update(70, true, 37, 10) == 70);
    f.reset();
    f.update(0, true, 16, UINT32_MAX);
    assert(f.update(2, true, 16, 0) == 1); // sequence rollover
    f.reset();
    f.update(0, true, 16, 0);
    f.update(0, true, 16, 1);
    assert(f.update(1, true, 16, 2) == .25);
    assert(f.update(1, true, 16, 3) == .75);
    assert(f.update(1, true, 16, 4) == 1); // finite settling, no overshoot
    std::cout << "PASS: bypass, edge/gap/lift resets, rollover, ramp and step\n";
}
