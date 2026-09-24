// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <array>
#include <cstdint>

namespace iptsd::core {
// One physical pen, two independent receiver streams. No coordinate filtering.
class D6PenOwner {
    int owner = -1;
    int challenger = -1;
    std::int64_t challenge_ms = 0;
    std::array<std::int64_t, 2> last_good {};
    std::array<double, 2> quality {};
public:
    struct Decision { bool release; bool emit; };
    Decision update(int panel, bool proximity, double strength, std::int64_t now)
    {
        if (panel < 0 || panel > 1)
            return {false, false};
        if (!proximity) {
            if (challenger == panel) challenger = -1;
            if (owner != panel) return {false, false};
            owner = -1;
            challenger = -1;
            return {true, false};
        }
        last_good[panel] = now;
        quality[panel] = strength;
        if (owner == panel) return {false, true};
        if (owner == -1) {
            owner = panel;
            challenger = -1;
            return {false, true};
        }
        const bool expired = now < last_good[owner] || now-last_good[owner] > 50;
        if (!expired) {
            // A persistent, substantially stronger receiver may take over.
            // Two primary reports, not two arbitrary DFT fragments, are required.
            if (!(strength > 4 * quality[owner])) {
                challenger = -1;
                return {false, false};
            }
            if (challenger != panel || now <= challenge_ms || now-challenge_ms > 30) {
                challenger = panel;
                challenge_ms = now;
                return {false, false};
            }
        }
        owner = panel;
        challenger = -1;
        return {true, true}; // Always break contact before publishing the new panel.
    }
};
} // namespace iptsd::core
