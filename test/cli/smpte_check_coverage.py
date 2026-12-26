#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative-test coverage of tools/smpte_check: which rep.error / rep.warn calls no test ever reaches.

Usage: smpte_check_coverage.py CHECKER_DIR TEST_DIR WORKDIR [--max-missing N]

Runs smpte_check_mutants.py in this process with the samples that test_smpte_conformance.cmake writes into TEST_DIR (the
build's test/cli directory), under a line tracer limited to the checker's own files, then lists every `rep.error(...)` and
`rep.warn(...)` call whose line was not executed, with the clause and the start of its message. Exit status 0 when every call
is reached or the number missed is at most N (default 0), 1 otherwise.
"""

import ast
import glob
import os
import sys

checker_dir = os.path.abspath(sys.argv[1])
test_dir = os.path.abspath(sys.argv[2])
workdir = os.path.abspath(sys.argv[3])
limit = int(sys.argv[sys.argv.index("--max-missing") + 1]) if "--max-missing" in sys.argv else 0

sys.path.insert(0, checker_dir)
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

executed = set()
files = {os.path.join(checker_dir, f) for f in os.listdir(checker_dir) if f.endswith(".py")}


def tracer(frame, event, arg):
    name = frame.f_code.co_filename
    if name not in files:
        return None
    if event == "line":
        executed.add((name, frame.f_lineno))
    return tracer


def sample(name):
    path = os.path.join(test_dir, name)
    if not os.path.exists(path):
        raise SystemExit("missing sample %s (run test_smpte_conformance first)" % path)
    return path


def run():
    import smpte_check_mutants as mutants
    import mxf_smpte_check as checker

    argv = ["smpte_check_mutants.py", os.path.join(checker_dir, "mxf_smpte_check.py"), sample("smpte_op1a.mxf"), workdir] + [
        sample(n) for n in ("smpte_op1a_part.mxf", "smpte_opatom.mxf", "smpte_mca.mxf", "smpte_avc.mxf", "smpte_rdd9.mxf",
                            "smpte_op1a_min.mxf", "smpte_adm.mxf", "smpte_xavc.mxf", "smpte_imf_adm.mxf", "smpte_op1a_24.mxf")]
    mutants.main(argv)
    # Cases of test_smpte_conformance.cmake that expect a failure, run with the same options.
    for name, kwargs in (("smpte_op1a.mxf", {"profile": checker.load_profile("uhd")}),
                         ("smpte_rdd9.mxf", {"profile": checker.load_profile("ard-hdf")}),
                         ("smpte_opatom.mxf", {"profile": checker.load_profile("hd")}),
                         ("smpte_op1a.mxf", {"profile": checker.load_profile("ed2")})):
        checker.check(sample(name), **kwargs)
    import runpy
    argv_saved = sys.argv
    for script, args in (("smpte_st429_6_unit.py", [checker_dir]),
                         ("smpte_base_unit.py", [checker_dir]),
                         ("smpte_profile_unit.py", [checker_dir]),
                         ("smpte_dolby_e_metadata_unit.py", [checker_dir]),
                         ("smpte_loudness_unit.py", [checker_dir]),
                         ("smpte_adm_unit.py", [checker_dir, sample("smpte_adm.mxf"), sample("smpte_imf_adm.mxf")]),
                         ("smpte_imf_unit.py", [checker_dir, sample("smpte_imf_audio.mxf"), sample("smpte_imf_j2c.mxf")]),
                         ("smpte_st410_unit.py", [checker_dir]),
                         ("smpte_bs2088_unit.py", [checker_dir]),
                         ("smpte_st12_unit.py", [checker_dir]),
                         ("smpte_tech3250_unit.py", [checker_dir]),
                         ("smpte_st337_unit.py", [checker_dir]),
                         ("smpte_dolby_e_bursts_unit.py", [checker_dir]),
                         ("smpte_rdd57_unit.py", [checker_dir]),
                         ("smpte_dcp_iab_unit.py", [checker_dir]),
                         ("smpte_mca_unit.py", [checker_dir, sample("smpte_mca.mxf")]),
                         ("smpte_codec_unit.py", [checker_dir]),
                         ("smpte_mpeg2_unit.py", [checker_dir]),
                         ("smpte_xavc_unit.py", [checker_dir]),
                         ("smpte_avc_unit.py", [checker_dir]),
                         ("smpte_gc_unit.py", [checker_dir]),
                         ("smpte_wave_unit.py", [checker_dir]),
                         ("smpte_iab_unit.py", [checker_dir]),
                         ("smpte_iab_bitstream_unit.py", [checker_dir]),
                         ("smpte_st429_20_unit.py", [checker_dir]),
                         ("smpte_st429_3_unit.py", [checker_dir]),
                         ("smpte_cinema_profile_unit.py", [checker_dir, os.path.join(os.path.dirname(os.path.abspath(__file__)), "cinema_profiles_test.tsv")]),
                         ("smpte_essence_unit.py", [checker_dir, sample("smpte_op1a.mxf")]),
                         ("smpte_rdd_unit.py", [checker_dir, sample("smpte_op1a.mxf")]),
                         ("smpte_container_unit.py", [checker_dir, sample("smpte_op1a.mxf")]),
                         ("smpte_structure_unit.py", [checker_dir, sample("smpte_op1a.mxf"), sample("smpte_opatom.mxf")])):
        sys.argv = [script] + args
        try:
            runpy.run_path(os.path.join(here, script), run_name="__main__")
        except SystemExit:
            pass
    sys.argv = argv_saved
    for path in sorted(glob.glob(os.path.join(test_dir, "*.mxf"))):
        for kwargs in ({}, {"rdd9": True}, {"rdd32": True}, {"imf": True}, {"imf_adm": True}, {"rdd57": True}):
            try:
                checker.check(path, **kwargs)
            except checker.NotMXF:
                pass


os.makedirs(workdir, exist_ok=True)
sys.settrace(tracer)
import threading  # noqa: E402
threading.settrace(tracer)
run()
sys.settrace(None)

missing = []
for path in sorted(files):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("error", "warn") \
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "rep":
            if (path, node.lineno) in executed:
                continue
            clause = node.args[0].value if node.args and isinstance(node.args[0], ast.Constant) else "?"
            text = node.args[1] if len(node.args) > 1 else None
            while isinstance(text, (ast.BinOp, ast.Call)):
                text = text.left if isinstance(text, ast.BinOp) else (text.func.value if isinstance(text.func, ast.Attribute) else None)
            text = text.value if isinstance(text, ast.Constant) else "?"
            missing.append("%s:%d %s %s %r" % (os.path.basename(path), node.lineno, node.func.attr, clause, text[:70]))

for line in missing:
    print("NOT REACHED " + line)
print("%d rep.error/rep.warn calls not reached by any test" % len(missing))
sys.exit(0 if len(missing) <= limit else 1)
