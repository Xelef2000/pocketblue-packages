/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DUO2_HALL_EVENT_H
#define DUO2_HALL_EVENT_H
#include <stddef.h>
#include <stdint.h>
/* The validated Duo Hall event contains enum fields 1 (near) and 2 (accuracy).
 * Reject missing, duplicate, unknown, unreliable or malformed fields rather
 * than letting ambiguous input suspend the device. */
static inline int hall_closed(const uint8_t *p, size_t n) {
    if (n != 4) return -1;
    int state = -1, accuracy = -1;
    for (size_t i = 0; i < n; i += 2) {
        if (p[i] == 8 && state == -1) state = p[i + 1];
        else if (p[i] == 16 && accuracy == -1) accuracy = p[i + 1];
        else return -1;
    }
    return state >= 0 && state <= 1 && accuracy >= 1 && accuracy <= 3 ? state : -1;
}
#endif
