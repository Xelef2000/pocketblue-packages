"""Read previously exported private decision programs; no native decoder."""
ALL_SUPPORTED = (11268256, 11269828, 11263924, 11265968, 11254796, 11259284, 11248340, 11238164, 10531864, 10544172, 10560132, 10582204, 10606632, 10623520, 11271688, 11290260, 11305892, 11324800, 10648528, 10746840, 10850100, 10982616, 11086020, 11165280)
def extract_program(runtime, address):
    if address not in ALL_SUPPORTED: raise ValueError("Unverified predictor")
    return runtime.programs[address], {}
