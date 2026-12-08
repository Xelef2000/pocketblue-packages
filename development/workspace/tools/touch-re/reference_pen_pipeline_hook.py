"""Explicit parser, reconstructed processing core and scalar-state composition.

Native processing orchestration and privately derived predictor parameters remain
required. Installed components with zero calls are reported as unexercised.
"""
from reference_pen_core_hook import install_reference_pen_core
from reference_pen_parser_hook import install_reference_pen_parser
from reference_pen_scalars_hook import install_reference_pen_scalars


def install_reference_pen_pipeline(runtime):
    components = install_reference_pen_core(runtime)
    components['parser'] = install_reference_pen_parser(runtime)
    components.update(install_reference_pen_scalars(runtime))
    return components
