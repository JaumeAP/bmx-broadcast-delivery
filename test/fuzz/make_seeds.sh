#!/bin/sh
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

# Writes the seed files of a fuzz target.
# Usage: make_seeds.sh BUILD_DIR TARGET OUTPUT_DIR
#   TARGET is mxf_reader, essence_parsers, mxf2raw, bmxtranswrap or raw2bmx

set -eu

if [ $# -ne 3 ]; then
    sed -n '9,11s/^# //p' "$0" >&2
    exit 2
fi

source_dir=$(cd "$(dirname "$0")/.." && pwd)
build=$(cd "$1" && pwd)
target=$2
mkdir -p "$3"
out=$(cd "$3" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

essence() { "$build/test/create_test_essence" -t "$1" -d 3 "$2"; }
raw2bmx() { "$build/apps/raw2bmx/raw2bmx" "$@" >/dev/null; }

# seed MODE FILE: the file after a first byte with the octal value MODE, which selects the parser or the options
seed() {
    name=$out/$1_$(basename "$2")
    # shellcheck disable=SC2059
    printf "\\$1" > "$name"
    cat "$2" >> "$name"
}

essence 1 pcm
essence 63 mpeg2
essence 2 dv
essence 40 vc3
python3 "$source_dir/cli/create_test_iab.py" --frames 3 iab
python3 "$source_dir/cli/create_test_iab.py" --frames 3 --fault use-case iab_use_case
cp "$source_dir/timed_text/manifest_1.txt" manifest

case $target in
    essence_parsers)
        seed 000 iab
        seed 000 iab_use_case
        seed 002 mpeg2
        seed 006 vc3
        seed 010 dv
        exit 0
        ;;
    raw2bmx)
        raw2bmx -t wave -o sound.wav -q 16 --pcm pcm
        seed 000 iab
        seed 001 iab
        seed 001 iab_use_case
        seed 002 sound.wav
        seed 004 manifest
        seed 010 mpeg2
        seed 012 vc3
        seed 016 dv
        exit 0
        ;;
esac

raw2bmx -t op1a -f 25 -o op1a.mxf --mpeg2lg_422p_hl_1080i mpeg2 -q 16 --pcm pcm
raw2bmx -t rdd9 -f 25 -o rdd9.mxf --mpeg2lg_422p_hl_1080i mpeg2 -q 16 --pcm pcm -q 16 --pcm pcm
raw2bmx -t op1a -f 25 -o dv.mxf --iecdv25 dv -q 16 --pcm pcm
raw2bmx -t op1a -f 25 -o vc3.mxf --vc3_1080p_1253 vc3
raw2bmx -t avid -f 25 -o avid --tag name value -q 16 --pcm pcm
raw2bmx -t op1a -o iab.mxf --iab iab
raw2bmx -t imf -o imf_iab.mxf --iab iab
raw2bmx -t wave -o wave.wav -q 16 --pcm pcm

for file in *.mxf wave.wav; do
    case $target in
        mxf_reader)
            cp "$file" "$out/"
            ;;
        mxf2raw)
            seed 000 "$file"
            seed 103 "$file"
            ;;
        bmxtranswrap)
            seed 000 "$file"
            seed 002 "$file"
            seed 006 "$file"
            ;;
        *)
            echo "unknown target $target" >&2
            exit 2
            ;;
    esac
done
