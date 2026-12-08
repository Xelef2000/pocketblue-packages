"""Private fixture exporter. Native code is used only by this export step."""
import sys
import runpy
import json
import inspect
import zipfile
import hashlib
from pathlib import Path
from stock_runtime import StockRuntime, SHA256
from extract_pen_decision_program import ALL_SUPPORTED, extract_program

destination = sys.argv.pop(1)
original = StockRuntime.call


def call(r, address, *args, **kwargs):
    if address != 0x349D60:
        return original(r, address, *args, **kwargs)
    context = inspect.currentframe().f_back.f_locals
    options = context['args']
    programs = {}
    for entry in ALL_SUPPORTED:
        program = extract_program(r, entry)[0]
        programs[str(entry)] = {'operations': program.operations,
                                'constants': list(program.constants.items())}
    regions = []
    for seg in r.elf.iter_segments():
        if seg['p_type'] == 'PT_LOAD' and not seg['p_flags'] & 1:
            regions.append((seg['p_vaddr'], seg['p_memsz']))
    regions += [(0x2000000, 0x2000000), (0x5000000, 0x100000)]
    if r.heap_capacity_mib == 64:
        regions.append((0x8000000, 0x2000000))
    manifest = {'format': 'duo2-private-pen-data-v1', 'library_sha256': SHA256,
                'symbols': r.symbols, 'external': r.external,
                'heap': r.heap, 'heap_used_bytes': r.heap_used_bytes,
                'heap_capacity_mib': r.heap_capacity_mib,
                'manager': context['manager'], 'parser': context['parser'],
                'info': context['info'], 'regions': [],
                'capture_sha256': hashlib.sha256(options.capture.read_bytes()).hexdigest(),
                'descriptor_sha256': hashlib.sha256(options.descriptor.read_bytes()).hexdigest(),
                'include_pen_control': options.include_pen_control,
                'include_pen_recontact_control': options.include_pen_recontact_control,
                'tracking_feedback': options.tracking_feedback,
                'position_seed': context['position_seed'],
                'captured_voltage_seed': context['captured_voltage_seed']}
    if options.voltage_state_snapshot:
        manifest['voltage_snapshot'] = json.loads(options.voltage_state_snapshot.read_text())
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for index, (start, size) in enumerate(regions):
            data = bytes(r.uc.mem_read(start, size)); name = f'region-{index}.bin'
            archive.writestr(name, data)
            manifest['regions'].append({'start': start, 'size': size, 'file': name,
                                         'sha256': hashlib.sha256(data).hexdigest()})
        archive.writestr('programs.json', json.dumps(programs))
        manifest['programs_sha256'] = hashlib.sha256(archive.read('programs.json')).hexdigest()
        archive.writestr('manifest.json', json.dumps(manifest))
    print(json.dumps({'fixture': destination, 'models': len(programs),
                      'regions': len(regions), 'native_execution_required_for_export': True}))
    raise SystemExit(0)


StockRuntime.call = call
runpy.run_path(str(Path(__file__).with_name('probe-pen-replay.py')), run_name='__main__')
