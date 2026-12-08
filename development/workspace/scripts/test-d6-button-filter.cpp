#include "d6-button-filter.hpp"
#include <cassert>
#include <iostream>
using iptsd::apps::daemon::D6ButtonFilter;
int main() {
    D6ButtonFilter f;
    assert(!f.update(true, 0));
    assert(!f.update(false, 15));
    assert(!f.update(true, 20));
    assert(!f.update(true, 35));
    assert(f.update(true, 50));
    assert(!f.update(false, 51));
    assert(!f.update(true, 60));
    assert(!f.update(true, 200)); // stale sample does not confirm a press
    assert(f.update(true, 230));
    assert(!f.update(true, 1)); // backwards timestamp resets
    f.reset();
    assert(!f.update(true, 100));
    f.reset();
    long long time; bool pressed, proximity;
    while (std::cin >> time >> pressed >> proximity) {
        if (!proximity) f.reset();
        std::cout << (proximity && f.update(pressed, time)) << '\n';
    }
}
