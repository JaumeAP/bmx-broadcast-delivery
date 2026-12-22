import subprocess, difflib, pathlib, sys, json
from concurrent.futures import ThreadPoolExecutor
root = pathlib.Path(sys.argv[1])
files = [p for p in root.rglob('*') if p.suffix in ('.c', '.cpp', '.h')]
src = {p: p.read_text(errors='replace').splitlines() for p in files}
total = sum(map(len, src.values()))

def style_arg(style):
    return '{' + ', '.join(f'{k}: {json.dumps(v) if isinstance(v, dict) else v}' for k, v in style.items()) + '}'

def score(style):
    arg = '--style=' + style_arg(style)
    def one(p):
        out = subprocess.run(['clang-format', arg, '--assume-filename=x.cpp'], input='\n'.join(src[p]) + '\n',
                             capture_output=True, text=True, check=True).stdout.splitlines()
        m = difflib.SequenceMatcher(None, src[p], out, autojunk=False)
        return len(src[p]) - sum(b.size for b in m.get_matching_blocks())
    with ThreadPoolExecutor(4) as ex:
        return sum(ex.map(one, files))

wrap = dict(AfterClass='true', AfterStruct='true', AfterUnion='true', AfterEnum='true', AfterFunction='true',
            AfterNamespace='true', AfterControlStatement='Never', BeforeElse='false', BeforeCatch='false',
            SplitEmptyFunction='false', SplitEmptyRecord='false')
style = dict(BasedOnStyle='LLVM', IndentWidth=4, ContinuationIndentWidth=4, UseTab='Never', ColumnLimit=120,
             PointerAlignment='Right', DerivePointerAlignment='false', AccessModifierOffset=-4,
             IndentCaseLabels='true', NamespaceIndentation='None', BreakBeforeBraces='Custom', BraceWrapping=wrap,
             AllowShortFunctionsOnASingleLine='Inline', AllowShortIfStatementsOnASingleLine='Never',
             AllowShortLoopsOnASingleLine='false', SortIncludes='Never')
options = dict(ColumnLimit=[0, 100, 120, 130], ContinuationIndentWidth=[4, 8], IndentCaseLabels=['true', 'false'],
    AllowShortFunctionsOnASingleLine=['None', 'Empty', 'Inline', 'All'],
    AllowShortIfStatementsOnASingleLine=['Never', 'WithoutElse'], AlignAfterOpenBracket=['Align', 'DontAlign'],
    AlignOperands=['Align', 'DontAlign'], AlignTrailingComments=['true', 'false'],
    BinPackArguments=['true', 'false'], BinPackParameters=['true', 'false'],
    AllowAllParametersOfDeclarationOnNextLine=['true', 'false'], BreakBeforeBinaryOperators=['None', 'NonAssignment'],
    BreakConstructorInitializers=['BeforeColon', 'BeforeComma', 'AfterColon'],
    AlignEscapedNewlines=['Right', 'Left', 'DontAlign'], SpaceAfterCStyleCast=['true', 'false'],
    MaxEmptyLinesToKeep=[1, 2, 3], ReflowComments=['true', 'false'], SpacesBeforeTrailingComments=[1, 2],
    FixNamespaceComments=['true', 'false'])
best = score(style)
print(f'files={len(files)} lines={total} current={best}', flush=True)
for key, values in options.items():
    for v in values:
        if str(style.get(key)) == str(v):
            continue
        s = score({**style, key: v})
        if s < best:
            best, style[key] = s, v
            print(f'{key}={v} -> {s}', flush=True)
print(f'best={best} match={100 * (total - best) / total:.1f}%')
print(style_arg(style))
