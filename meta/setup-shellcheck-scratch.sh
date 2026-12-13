#!/bin/sh
# Installs the official ShellCheck release binary into a scratch directory (never the home folder), after checking
# its SHA-256 against the digest GitHub publishes for the release asset. Prints the path of the binary.
#
#   meta/setup-shellcheck-scratch.sh SCRATCH_DIR
#   "$(meta/setup-shellcheck-scratch.sh "$SCRATCH")" meta/dolby_e_delivery/dolby_e_delivery.sh
#
# The archive goes in SCRATCH_DIR/downloads/shellcheck and the binary in SCRATCH_DIR/tools/shellcheck-VERSION.
# To update: change VERSION and the digests below, taken from the "digest" field of each asset in
# https://api.github.com/repos/koalaman/shellcheck/releases/tags/VERSION
set -eu

VERSION=v0.11.0

[ $# -eq 1 ] || { echo "usage: $0 SCRATCH_DIR" >&2; exit 2; }
scratch=$1

system=$(uname -s)
machine=$(uname -m)
case "${system}.${machine}" in
    Darwin.arm64) asset=darwin.aarch64; digest=339b930feb1ea764467013cc1f72d09cd6b869ebf1013296ba9055ab2ffbd26f ;;
    Darwin.x86_64) asset=darwin.x86_64; digest=c2c15e08df0e8fbc374c335b230a7ee958c313fa5714817a59aa59f1aa594f51 ;;
    Linux.x86_64) asset=linux.x86_64; digest=b7af85e41cc99489dcc21d66c6d5f3685138f06d34651e6d34b42ec6d54fe6f6 ;;
    *) echo "$0: no digest recorded for ${system} ${machine}" >&2; exit 2 ;;
esac

bin_dir=${scratch}/tools/shellcheck-${VERSION}
binary=${bin_dir}/shellcheck
if [ -x "${binary}" ]; then
    echo "${binary}"
    exit 0
fi

download_dir=${scratch}/downloads/shellcheck
archive=${download_dir}/shellcheck-${VERSION}.${asset}.tar.gz
mkdir -p "${download_dir}" "${bin_dir}"
if [ ! -f "${archive}" ]; then
    curl -fsSL --max-time 300 -o "${archive}" \
        "https://github.com/koalaman/shellcheck/releases/download/${VERSION}/shellcheck-${VERSION}.${asset}.tar.gz"
fi

if command -v sha256sum >/dev/null 2>&1; then
    actual=$(sha256sum "${archive}" | cut -d ' ' -f 1)
elif command -v shasum >/dev/null 2>&1; then
    actual=$(shasum -a 256 "${archive}" | cut -d ' ' -f 1)
else
    echo "$0: need sha256sum or shasum" >&2
    exit 2
fi
if [ "${actual}" != "${digest}" ]; then
    echo "$0: SHA-256 mismatch for ${archive}: ${actual}, expected ${digest}" >&2
    rm -f "${archive}"
    exit 1
fi

partial=${binary}.partial
rm -f "${partial}"
if tar -xzOf "${archive}" "shellcheck-${VERSION}/shellcheck" >"${partial}"; then
    chmod 755 "${partial}"
    mv "${partial}" "${binary}"
else
    rm -f "${partial}"
    echo "$0: could not extract ${archive}" >&2
    exit 1
fi
echo "${binary}"
