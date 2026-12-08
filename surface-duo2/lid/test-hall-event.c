#include <assert.h>
#include "hall-event.h"
int main(void) {
    uint8_t p[] = {8, 0, 16, 3};
    assert(hall_closed(p, 4) == 0);
    p[1] = 1; assert(hall_closed(p, 4) == 1);
    for (int i = 2; i < 256; i++) {p[1] = i; assert(hall_closed(p, 4) == -1);}
    p[1] = 0;
    for (int i = 0; i < 4; i++) assert(hall_closed(p, i) == -1);
    for (int i = 0; i < 256; i++) {p[3] = i; assert(hall_closed(p, 4) == (i >= 1 && i <= 3 ? 0 : -1));}
    const uint8_t reverse[] = {16, 3, 8, 1}, duplicate[] = {8, 1, 8, 0};
    assert(hall_closed(reverse, 4) == 1);
    assert(hall_closed(duplicate, 4) == -1);
    assert(hall_closed(NULL, 0) == -1);
}
