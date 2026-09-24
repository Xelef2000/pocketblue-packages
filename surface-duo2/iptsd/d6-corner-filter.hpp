// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <chrono>
#include <cmath>
#include <cstdint>
#include <optional>

namespace iptsd::core {

// Extra EMA only at intersections of two truncated sensor axes. At 67 Hz
// alpha=.65 adds ~8 ms steady-ramp lag. No deadband or persistent offset.
class D6CornerFilter {
    std::optional<std::uint32_t> previous_group;
    int previous_window = 0;
    std::int64_t previous_ms = 0;
    double previous_x = 0;
    double previous_y = 0;

    static std::int64_t clock_ms()
    {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }

public:
    void reset() { previous_group.reset(); }

    void update(double &x, double &y, bool corner, int window,
                std::optional<std::uint32_t> group,
                std::int64_t now_ms = clock_ms())
    {
        if (!corner || !group || !std::isfinite(x) || !std::isfinite(y) ||
            x < 0 || x > 1 || y < 0 || y > 1) {
            reset();
            return;
        }
        if (previous_group && window == previous_window &&
            static_cast<std::uint32_t>(*group - *previous_group) == 1 &&
            now_ms > previous_ms && now_ms - previous_ms <= 25) {
            x = .65 * x + .35 * previous_x;
            y = .65 * y + .35 * previous_y;
        }
        previous_group = group;
        previous_window = window;
        previous_ms = now_ms;
        previous_x = x;
        previous_y = y;
    }
};

} // namespace iptsd::core
