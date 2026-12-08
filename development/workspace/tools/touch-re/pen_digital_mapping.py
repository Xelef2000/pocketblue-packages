"""Bounded mappings of already-decoded pen flags, not raw-signal decoding.

Names deliberately describe storage roles rather than physical buttons: the
tip-only handoff capture can transiently set the first decoded flag.
"""


def mapped_tool(first, second, first_mapping=8, second_mapping=4):
    """Tool state for the non-Hasta, detection-state 0/1 mapping branch."""
    if first not in (0, 1) or second not in (0, 1):
        raise ValueError('Decoded flags must be binary')
    if not all(isinstance(v, int) and 0 <= v <= 255
               for v in (first_mapping, second_mapping)):
        raise ValueError('Mappings must be bytes')
    mapping = 0
    if first != second:
        mapping = first_mapping if first else second_mapping
    return {4: 2, 8: 3}.get(mapping, 1)


def button_message(first, second, auxiliary):
    """Return neutral message enum plus the unchanged auxiliary byte."""
    if first not in (0, 1) or second not in (0, 1):
        raise ValueError('Decoded flags must be binary')
    if not isinstance(auxiliary, int) or not 0 <= auxiliary <= 255:
        raise ValueError('Auxiliary field must be a byte')
    return (1, 0, 3, 3)[first * 2 + second], auxiliary
