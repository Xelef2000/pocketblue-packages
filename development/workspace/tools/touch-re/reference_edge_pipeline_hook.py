"""Explicit composition of four independently verified edge stages."""
from reference_edge_gate_hook import install_reference_edge_gate
from reference_edge_position_hook import install_reference_edge_position
from reference_edge_ratios_hook import install_reference_edge_ratios
from reference_voltage_normalization_hook import install_reference_voltage_normalization


def install_reference_edge_pipeline(runtime):
    return {name: install(runtime) for name, install in (
        ('voltage_normalization', install_reference_voltage_normalization),
        ('edge_gate', install_reference_edge_gate),
        ('edge_ratios', install_reference_edge_ratios),
        ('edge_position', install_reference_edge_position))}


def install_reference_signal_pipeline(runtime):
    return _install_signal_pipeline(runtime, False)


def install_reference_power_signal_pipeline(runtime):
    return _install_signal_pipeline(runtime, True)


def _install_signal_pipeline(runtime, whole_power):
    from reference_edge_samples_hook import install_reference_edge_samples
    from reference_edge_bounds_hook import install_reference_edge_bounds
    from reference_dft_peak_hook import install_reference_dft_peak
    from reference_dft_window_hook import install_reference_dft_window
    from reference_power_assembly_hook import install_reference_power_assembly
    components = install_reference_edge_pipeline(runtime)
    components.update({
        'edge_samples': install_reference_edge_samples(runtime),
        'edge_pre_bounds': install_reference_edge_bounds(runtime, before_gate=True),
        'edge_bounds': install_reference_edge_bounds(runtime),
        'dft_peak': install_reference_dft_peak(runtime)})
    if whole_power:
        components['power_assembly'] = install_reference_power_assembly(runtime)
    else:
        components['dft_window'] = install_reference_dft_window(runtime)
    return components
