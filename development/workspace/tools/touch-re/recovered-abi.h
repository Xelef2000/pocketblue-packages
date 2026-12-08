/* Research layouts for stock Duo 2 Android 2023.501.541, ARM64 little-endian.
 * Inferred from service call sites and loads, not original vendor headers.
 * This is not yet sufficient to initialize or run the full middleware.
 */
#ifndef DUO2_TOUCH_RECOVERED_ABI_H
#define DUO2_TOUCH_RECOVERED_ABI_H
#include <stdint.h>
#include <stddef.h>

/* Passed by value in x2/x3 to ProcessIncomingReport(this, device, report).
 * Length uses the low 32 bits of x2; pointer is x3. Padding is not a field.
 * Evidence: service processHeatCollection 0x1ebe0; MW dispatch 0x2e64ac.
 */
struct duo2_hid_report {
    uint32_t length;
    uint32_t abi_padding;
    uint8_t *data;
};

/* HeatService::init 0x1dc00 initializes two adjacent 16-byte records:
 * report 0x0a -> {id=1, region_or_kind=2, descriptor collection pointer};
 * report 0x3c -> {id=2, region_or_kind=1, descriptor collection pointer}.
 * The exact vendor type/name of region_or_kind is still unresolved.
 */
struct duo2_eos_heat_device {
    uint8_t id;
    uint8_t abi_padding[3];
    uint32_t region_or_kind;
    const void *hid_collection;
};

/* Tracker records: count byte at buffer+0, records start at +4, stride 24.
 * Reporter::FillTouchReport 0x392bf8 and SendTouchReports 0x395b60.
 * Flag at +21 == 1 -> state 0; otherwise +20 == 0 -> 7, else -> 2.
 * These names describe observed conversion, not full vendor semantics.
 */
struct duo2_general_finger_report {
    float x, y, extent_a, extent_b;
    uint16_t contact_id;
    uint16_t orientation_hundredths;
    uint8_t release_flag;
    uint8_t suppress_flag;
    uint8_t unknown_16[2];
};

/* Intermediate 32-byte record passed from Reporter to HeatAdaptorEos.
 * Float geometry converts with FCVTMS (floor), not truncation toward zero.
 * FillTouchReport preserves padding bytes 11, 30 and 31.
 */
struct duo2_heat_touch_report {
    uint64_t timestamp;
    uint16_t contact_id;
    uint8_t state_flags;
    uint8_t padding_0b;
    int32_t x, y, extent_a, extent_b;
    uint16_t orientation_hundredths;
    uint8_t padding_1e[2];
};

/* Output consumed by InputEvdev::TouchReports (service ELF VA 0x25024).
 * Stride is 31 bytes. state_flags == 7 emits active touch; other values
 * take the lift path. contact_id == 0xfe is handled as a heartbeat marker.
 * extents feed ABS_MT_TOUCH_MAJOR/MINOR after max/min selection. Orientation
 * is reduced by 180 when greater than 90. Unknown bytes stay unnamed.
 */
struct __attribute__((packed)) duo2_touch_report {
    uint8_t unknown_00[2];
    uint16_t contact_id;
    uint8_t state_flags;
    int32_t x;
    int32_t y;
    int32_t extent_a;
    int32_t extent_b;
    uint16_t orientation;
    uint8_t device_identity[8]; /* first 8 bytes of EosHeatDevice, copied by adaptor */
};

/* Pen callback consumer InputEvdev::PenReports, service ELF VA 0x25308.
 * These fields are inferred from consumer loads, not original vendor headers.
 * Producer HeatAdaptorEos::SendPenReports 0x2d6e9c copies device identity
 * into the tail; the remaining six bytes still have unresolved semantics.
 * State: (flags & 6) == 4 denotes a present pen. Masking bit5 gives
 * 4=hover, 5=inking, 12=eraser hover, 28=eraser contact in this consumer.
 * Bit5 feeds BTN_STYLUS. Tilt feeds Android MT orientation, not ABS_TILT_X/Y.
 */
struct __attribute__((packed)) duo2_pen_report {
    uint8_t unknown_00[2];
    uint8_t state_flags;
    int32_t x, y;
    uint16_t pressure;
    int16_t tilt_a_hundredths, tilt_b_hundredths;
    uint32_t unknown_11;
    uint16_t unknown_15;
    uint8_t device_identity[8];
};

/* Intermediate HeatPenReport: producer walks 40-byte records. Leading eight
 * bytes are not interpreted here. Do not infer their type from touch records.
 */
struct duo2_heat_pen_report {
    uint8_t unknown_00[8];
    uint8_t state_flags;
    uint8_t padding_09[3];
    int32_t x, y;
    uint16_t pressure;
    int16_t tilt_a_hundredths, tilt_b_hundredths;
    uint8_t unknown_1a[2];
    uint32_t unknown_1c;
    uint16_t unknown_20;
    uint8_t unknown_22[6];
};

_Static_assert(sizeof(struct duo2_pen_report) == 31, "PenReport stride");
_Static_assert(offsetof(struct duo2_pen_report, x) == 3, "PenReport x");
_Static_assert(offsetof(struct duo2_pen_report, pressure) == 11, "PenReport pressure");
_Static_assert(offsetof(struct duo2_pen_report, tilt_b_hundredths) == 15, "PenReport tilt b");
_Static_assert(offsetof(struct duo2_pen_report, device_identity) == 23, "PenReport identity");
_Static_assert(sizeof(struct duo2_heat_pen_report) == 40, "HeatPenReport stride");
_Static_assert(offsetof(struct duo2_heat_pen_report, x) == 12, "HeatPenReport x");
_Static_assert(offsetof(struct duo2_heat_pen_report, pressure) == 20, "HeatPenReport pressure");

_Static_assert(sizeof(struct duo2_general_finger_report) == 24, "GeneralFingerReport stride");
_Static_assert(sizeof(struct duo2_heat_touch_report) == 32, "HeatTouchReport stride");
_Static_assert(offsetof(struct duo2_heat_touch_report, x) == 12, "HeatTouchReport x");
_Static_assert(sizeof(void *) == 8, "Requires a 64-bit analysis host");
_Static_assert(sizeof(struct duo2_hid_report) == 16, "HidReport size");
_Static_assert(offsetof(struct duo2_hid_report, data) == 8, "HidReport data");
_Static_assert(sizeof(struct duo2_eos_heat_device) == 16, "EosHeatDevice size");
_Static_assert(offsetof(struct duo2_eos_heat_device, hid_collection) == 8, "Collection pointer");
_Static_assert(sizeof(struct duo2_touch_report) == 31, "TouchReport stride");
_Static_assert(offsetof(struct duo2_touch_report, x) == 5, "TouchReport x");
_Static_assert(offsetof(struct duo2_touch_report, y) == 9, "TouchReport y");
_Static_assert(offsetof(struct duo2_touch_report, orientation) == 21, "TouchReport orientation");
#endif
