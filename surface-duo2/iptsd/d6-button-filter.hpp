// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <cstdint>
#include <optional>

namespace iptsd::apps::daemon {

// D6 occasionally asserts the side button for a single (~15 ms) frame.
// Confirm presses for 25 ms; never delay release or bridge a reporting gap.
class D6ButtonFilter {
    std::optional<std::int64_t> since;
    std::optional<std::int64_t> last;

public:
    bool update(bool pressed, std::int64_t now_ms)
    {
        if (!pressed) {
            reset();
            return false;
        }
        if (!last || now_ms < *last || now_ms - *last > 50)
            since = now_ms;
        last = now_ms;
        return now_ms - *since >= 25;
    }

    void reset()
    {
        since.reset();
        last.reset();
    }
};

} // namespace iptsd::apps::daemon
