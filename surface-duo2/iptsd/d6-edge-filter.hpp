// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <cmath>
#include <cstdint>
#include <optional>

namespace iptsd::core {

// Three-sample triangular filter for a truncated horizontal window only.
// At ~67 Hz, a steady ramp is delayed by one frame (~15 ms); a step settles
// in two frames. Never carry history across lift, a missing frame or an edge
// change. Interior coordinates pass through untouched.
class D6EdgeFilter {
    std::optional<std::uint32_t> previous_group;
    int previous_edge = 0;
    unsigned count = 0;
    double older = 0;
    double previous = 0;

public:
    void reset()
    {
        previous_group.reset();
        count = 0;
    }

    double update(double value, bool truncated, int edge,
                  std::optional<std::uint32_t> group)
    {
        if (!truncated || !group || !std::isfinite(value)) {
            reset();
            return value;
        }
        if (!previous_group || edge != previous_edge ||
            static_cast<std::uint32_t>(*group - *previous_group) != 1)
            count = 0;

        double result = value;
        if (count == 1)
            result = (previous + value) / 2;
        else if (count >= 2)
            result = (older + 2 * previous + value) / 4;

        older = previous;
        previous = value;
        previous_group = group;
        previous_edge = edge;
        if (count < 2)
            ++count;
        return result;
    }
};

} // namespace iptsd::core
