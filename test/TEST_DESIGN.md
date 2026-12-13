<!-- Copyright © 2026 Jaume Puig. All rights reserved. -->

# Test design

Rules for writing, extending and judging the tests of this repository. Standalone copy of the build-rules `test-design`
skill, kept here because the plugin is not available to everyone who builds this repository. No generator derives
expectations from the code under test.

1. Framework: C and C++ logic tests use the framework this repository already has (CTest, registered in
   `test/CMakeLists.txt`); no new framework is introduced. Python tests use unittest (`unittest.TestCase`, standard
   library). Shell tests use a CTest script. Any other existing framework stays until the owner asks to convert it.
1. Expected values come from the specification or from the vendor's reference files, never from the code under test.
1. Every test must be able to fail: each comparison has a negative control. `test/negative_control.py FILE OLD NEW
   --command CMD [--expect REGEX]` applies one deliberate fault in a temporary worktree of HEAD and requires the run
   to fail with exit 1; the file must be tracked and unmodified.
1. Mutation testing, on request or for critical code, never in a commit or push step. A surviving mutant is a gap in the
   tests.
1. Oracle comparisons: against an independent implementation or the vendor's reference files, volatile fields removed
   first; every expected difference listed; any other fails.
1. A check that is not implemented is reported as not implemented with its reason: not a pass, and not a failure unless
   the repository says so.
1. A selector that matches nothing is an error, not an empty run.
1. Every run reports the counts of passed, failed, expected failures, skipped and not implemented.
1. Performance, when a baseline file exists: measured with the platform's sampling profiler, platform and configuration
   stated; the baseline changes only on request.
