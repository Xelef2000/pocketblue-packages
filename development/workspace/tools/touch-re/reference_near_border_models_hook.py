"""Private replay substitution: independent executor, vendor-derived model data.

Do not describe this as independently trained models or redistributable weights.
No native predictor instructions run for the explicitly selected entries.
"""
from unicorn import UC_HOOK_CODE, arm64_const as arm

from extract_pen_decision_program import NEAR_SUPPORTED, SUPPORTED, ALL_SUPPORTED, extract_program


def install_reference_near_border_models(runtime):
    return _install(runtime, NEAR_SUPPORTED)


def install_reference_position_models(runtime):
    return _install(runtime, SUPPORTED)


def install_reference_predictor_models(runtime):
    return _install(runtime, ALL_SUPPORTED)


def _install(runtime, supported):
    programs, metadata = {}, {}
    for address in supported:
        programs[address], metadata[f'{address:x}'] = extract_program(runtime, address)
        metadata[f'{address:x}']['calls'] = 0
    stats = {'calls': 0, 'models': metadata,
             'model_data': 'private vendor-derived compiled predictor data',
             'scope': 'independent inference executor, not independently trained models'}

    def replace(uc, address, size, unused):
        features = runtime.read(uc.reg_read(arm.UC_ARM64_REG_X0), '<25Q')
        result = programs[address].evaluate_bits(features)
        uc.reg_write(arm.UC_ARM64_REG_D0, result)
        stats['calls'] += 1
        stats['models'][f'{address:x}']['calls'] += 1
        uc.reg_write(arm.UC_ARM64_REG_PC, uc.reg_read(arm.UC_ARM64_REG_LR))

    for address in supported:
        runtime.uc.hook_add(UC_HOOK_CODE, replace, begin=address, end=address)
    return stats
