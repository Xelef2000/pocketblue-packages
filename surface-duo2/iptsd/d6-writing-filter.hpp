// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <cmath>
#include <cstdint>

namespace iptsd::core {
// Small, contact-only EMA. First sample and all hover coordinates pass through.
class D6WritingFilter {
    bool valid = false;
    int previous_panel = -1;
    bool previous_eraser = false;
    std::int64_t previous_ms = 0;
    double previous_x = 0, previous_y = 0;
public:
    void reset() { valid = false; }
    void update(double &x, double &y, bool contact, bool eraser, int panel,
                std::int64_t now)
    {
        if (!contact || !std::isfinite(x) || !std::isfinite(y) ||
            x < 0 || x > 1 || y < 0 || y > 1) {
            reset();
            return;
        }
        if (valid && panel == previous_panel && eraser == previous_eraser &&
            now > previous_ms && now-previous_ms <= 40) {
            const double dt = static_cast<double>(now-previous_ms);
            const double alpha = dt/(dt+8.0);
            x = previous_x + alpha*(x-previous_x);
            y = previous_y + alpha*(y-previous_y);
        }
        valid = true;
        previous_panel = panel;
        previous_eraser = eraser;
        previous_ms = now;
        previous_x = x;
        previous_y = y;
    }
};
} // namespace iptsd::core
