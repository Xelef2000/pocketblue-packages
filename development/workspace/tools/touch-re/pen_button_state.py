"""Independent bounded digital-button state machine.

Input/output enum numbers remain neutral pending end-to-end signal tracing.
This does not decode raw pen symbols or classify tip versus eraser.
"""


class ButtonState:
    def __init__(self):
        self.state = 0
        self.pending = False
        self.count = 0

    def update(self, signal):
        if signal not in range(4) or self.state not in range(3):
            raise ValueError('Unmodeled button state/input')
        if not isinstance(self.count, int) or not 0 <= self.count <= 255:
            raise ValueError('Counter must be uint8')
        if signal == 0:
            self.state, self.pending, self.count = 2, False, 0
        elif self.state == 0:
            if signal == 3:
                self.state, self.pending = 1, False
        elif signal == 1:
            self.state = 0
        elif signal == 2:
            if self.pending:
                self.state = 0
            else:
                self.pending = True
        elif self.state == 2 and signal == 3:
            self.pending = False
            self.count = (self.count + 1) & 255
            if self.count >= 4:
                self.state = 1
        return self.state
