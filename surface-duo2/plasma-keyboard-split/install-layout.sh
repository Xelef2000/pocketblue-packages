#!/bin/bash
# Install the Duo 2 layouts for the current Plasma user.
set -euo pipefail

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
stock=/usr/share/plasma/keyboard/layouts
target=${XDG_DATA_HOME:-"$HOME/.local/share"}/plasma/keyboard/layouts
marker=$target/.duo2-split-layout

test -f "$stock/fallback/main.qml"
if [[ -e "$target" && ! -f "$marker" ]]; then
    echo "Existing keyboard layouts at $target. Install stopped to preserve them." >&2
    exit 1
fi

install -d "$target"
touch "$marker"
for path in "$stock"/*; do
    name=${path##*/}
    case "$name" in
        en_US|en_GB)
            install -d "$target/$name"
            # Leave numeric, dialpad and handwriting files on their normal fallback.
            for kind in digits dialpad numbers handwriting; do
                install -m644 "$path/$kind.fallback" "$target/$name/$kind.fallback"
            done
            install -m644 "$here"/layout/*.qml "$target/$name/"
            ;;
        *)
            if [[ ! -e "$target/$name" ]]; then
                ln -s "$path" "$target/$name"
            fi
            ;;
    esac
done
