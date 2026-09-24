// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <chrono>
#include <cmath>
#include <cstdint>
#include <optional>
#include <utility>

namespace iptsd::core {
// Store a same-report transmitter displacement, never an absolute position.
class D6SecondaryTilt {
    std::optional<std::uint32_t> saved_group;
    int saved_window = 0;
    std::int64_t saved_ms = 0;
    std::pair<double, double> saved_vector;
    static std::int64_t clock_ms()
    {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
    }
public:
    void reset() { saved_group.reset(); }
    void capture(std::optional<std::uint32_t> group,
                 std::optional<std::uint32_t> primary_group, int window,
                 double x, double y, std::int64_t now_ms = clock_ms())
    {
        reset();
        // Components are normalized to transmitter separation: length <= 1.
        if (!group || group != primary_group || !std::isfinite(x) ||
            !std::isfinite(y) || std::hypot(x, y) > 1.0)
            return;
        saved_group = group;
        saved_window = window;
        saved_ms = now_ms;
        saved_vector = {x, y};
    }
    std::optional<std::pair<double, double>> select(
        std::optional<std::uint32_t> group, int window,
        std::int64_t now_ms = clock_ms()) const
    {
        if (!group || !saved_group || window != saved_window ||
            static_cast<std::uint32_t>(*group - *saved_group) != 1 ||
            now_ms < saved_ms || now_ms - saved_ms > 25)
            return std::nullopt;
        return saved_vector;
    }
};
} // namespace iptsd::core
