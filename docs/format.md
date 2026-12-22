# Format procedure

How to choose and check the source format of a repository. It is meant to be used in any repository.

## Choose the style file

1. The repository has a `.clang-format`: use it. Do not reformat the code to another style.
2. No `.clang-format`, and the repository is a fork whose parent has one: copy the parent's.
3. Neither has one: study the code, the parent's code for a fork, and generate the file that changes the fewest lines.

## Study the code

1. Take the sources to study, without vendored code. For a fork, the parent's tree:

   ```bash
   git archive <parent commit> src include apps test tools | tar -x -C <empty directory>
   ```

2. Score the styles that come with clang-format (`LLVM`, `Google`, `Chromium`, `Mozilla`, `WebKit`, `Microsoft`,
   `GNU`): the score is the number of lines the style would change.
3. Search the options one at a time and keep each value that lowers the score:
   `python3 -I tools/format_study/study.py <directory>`. The search starts from the style written in the script.
4. Save the result as the style file, with the parent commit, the clang-format version and the match in a comment.

## Check it

Check only the lines a change touches: `git clang-format --diff main`. In CI this is the `format` job of
[`.github/workflows/quality.yml`](../.github/workflows/quality.yml).

## This repository

The fork uses [`.clang-format`](../.clang-format). The study of `ebu/bmx` `ee0191d6` is in
[`tools/format_study/parent.clang-format`](../tools/format_study/parent.clang-format): 88.6% of 127990 lines unchanged
with clang-format 18. The best preset, `Microsoft` with `IndentWidth: 4` and `ColumnLimit: 0`, keeps 81.4%. It is not
applied.
