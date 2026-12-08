#!/usr/bin/env python3
"""Package the offline replay and its local imports, excluding research adapters."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import zipfile


def sources(root):
    pending = [('__main__.py', root / 'replay-owned-touch.py')]
    result = {}
    while pending:
        name, path = pending.pop()
        if name in result:
            continue
        data = path.read_bytes()
        result[name] = data
        for node in ast.walk(ast.parse(data, filename=str(path))):
            if isinstance(node, ast.Import):
                modules = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    raise ValueError('Relative imports are not supported')
                modules = [node.module]
            else:
                continue
            for module in modules:
                module = module.split('.')[0]
                local = root / (module + '.py')
                if local.exists():
                    if not (module.startswith('touch_') or module == 'hid_bundles'):
                        raise ValueError('Unexpected local dependency: ' + module)
                    pending.append((local.name, local))
                elif module not in sys.stdlib_module_names:
                    raise ValueError('Non-standard dependency: ' + module)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    files = sources(args.source)
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}
    files['SOURCE_MANIFEST.json'] = json.dumps(manifest, indent=2).encode()
    with zipfile.ZipFile(args.output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    print(json.dumps(dict(modules=len(manifest), bytes=args.output.stat().st_size,
        sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())))


if __name__ == '__main__':
    main()
