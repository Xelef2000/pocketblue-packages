"""Build a reproducible standard-library-only pen replay archive.

Private initialized data/model fixtures are separate inputs, never embedded.
The same algorithm sources serve oracle hooks and this direct-call runner.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import zipfile


def build(root, output):
    pending = ['replay_pen_data']
    files = {}
    while pending:
        name = pending.pop()
        filename = name + '.py'
        if filename in files:
            continue
        source = root / filename
        if not source.exists():
            if name not in {'argparse', 'base64', 'collections', 'dataclasses', 'datetime',
                            'hashlib', 'json', 'math', 'pathlib', 'struct', 'zipfile'}:
                raise ValueError('Unexpected external dependency: ' + name)
            continue
        text = source.read_text().replace('from unicorn import', 'from pen_registers import')
        text = text.replace('from extract_pen_decision_program import', 'from pen_model_fixture import')
        files[filename] = text.encode()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom) and node.module:
                pending.append(node.module)
            elif isinstance(node, ast.Import):
                pending.extend(alias.name for alias in node.names)
    files['__main__.py'] = b'from replay_pen_data import main\nmain()\n'
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}
    files['source-manifest.json'] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (2026, 11, 9, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return {'modules': len(manifest), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.output)))
