"""Independent bounded internal-state to PenMsgInfo flags/pressure conversion.

This is reporting, NOT the raw-signal tool/contact classifier. Tool value3 maps
to eraser, but this stage cannot determine whether that classification is true.
"""


def report_flags_pressure(track_state, tool_state, contact_state, accelerated_type, pressure):
    if track_state not in range(6) or tool_state not in range(4):
        raise ValueError('Unmodeled track/tool state')
    if contact_state not in range(3) or accelerated_type not in range(3):
        raise ValueError('Unmodeled contact/accelerated-report state')
    if not isinstance(pressure, int) or not 0 <= pressure <= 65535:
        raise ValueError('Pressure must be uint16')
    if track_state == 0:
        return 0, 0
    contact = contact_state == 1 or (accelerated_type == 2 and track_state != 4)
    flags = (17 if tool_state == 3 else 3) if contact else 1
    if tool_state == 3:
        flags |= 8
    elif tool_state == 2:
        flags |= 4
    return flags, pressure if contact else 0
