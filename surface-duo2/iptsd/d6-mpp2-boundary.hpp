// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <chrono>
#include <cmath>
#include <cstdint>
#include <optional>

namespace iptsd::core {

// Type7 follows Type6. Consume only the previous group's boundary estimate
// at the next normal Type6 event; never generate a second coordinate event.
class D6Mpp2Boundary {
    std::optional<std::uint32_t> saved_group;
    int saved_edge = 0;
    double saved_value = 0;
    std::int64_t saved_ms = 0;
    static std::int64_t clock_ms()
    {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }
public:
    void reset() { saved_group.reset(); }

    void capture(std::optional<std::uint32_t> group,
                 std::optional<std::uint32_t> primary_group,
                 int edge, double value, std::int64_t now_ms = clock_ms())
    {
        reset();
        if (!group || group != primary_group || !std::isfinite(value) ||
            value < 0 || value > 1)
            return;
        saved_group = group;
        saved_edge = edge;
        saved_value = value;
        saved_ms = now_ms;
    }

    double select(double fallback, bool truncated, int edge,
                  std::optional<std::uint32_t> group,
                  std::int64_t now_ms = clock_ms()) const
    {
        if (!truncated || !group || !saved_group || edge != saved_edge ||
            now_ms < saved_ms || now_ms - saved_ms > 50 ||
            static_cast<std::uint32_t>(*group - *saved_group) != 1)
            return fallback;
        return saved_value;
    }
};

} // namespace iptsd::core
