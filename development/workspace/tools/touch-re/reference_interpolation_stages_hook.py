"""Five owned interpolation stages; native scheduling/list orchestration remains."""
from reference_triangle_hook import install_reference_triangle
from reference_pressure_interpolation_hook import install_reference_pressure_interpolation
from reference_pressure_exit_hook import install_reference_pressure_exit
from reference_angle_interpolation_hook import install_reference_angle_interpolation
from reference_interpolation_correction_hook import install_reference_interpolation_correction


def install_reference_interpolation_stages(runtime):
    return {name: install(runtime) for name, install in (
        ('triangle', install_reference_triangle),
        ('pressure', install_reference_pressure_interpolation),
        ('pressure_exit', install_reference_pressure_exit),
        ('angles', install_reference_angle_interpolation),
        ('retained_correction', install_reference_interpolation_correction))}
