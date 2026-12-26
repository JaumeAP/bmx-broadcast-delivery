# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""AES-128 decryption of single blocks (FIPS 197), for the few blocks of an ST 429-6 Encrypted Triplet that mxf_st429_6.py reads."""


def _times2(a):
    return (a << 1 ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _multiply(a, b):
    product = 0
    while b:
        if b & 1:
            product ^= a
        a = _times2(a)
        b >>= 1
    return product


def _sbox():
    """5.1.1: the inverse in GF(2^8), then the affine transformation."""
    box = [0x63] * 256
    p = q = 1
    while True:
        p ^= _times2(p)  # p goes through all values as powers of 3, q through their inverses
        for shift in (1, 2, 4):
            q = (q ^ q << shift) & 0xFF
        if q & 0x80:
            q ^= 0x09
        rotations = (q << n | q >> 8 - n for n in range(5))
        value = 0x63
        for r in rotations:
            value ^= r & 0xFF
        box[p] = value
        if p == 1:
            return box


SBOX = _sbox()
INVERSE_SBOX = [SBOX.index(n) for n in range(256)]
INVERSE_MIX = [[_multiply(n, factor) for n in range(256)] for factor in (14, 11, 13, 9)]
INVERSE_SHIFT = [(n - 4 * (n % 4)) % 16 for n in range(16)]


def expand_key(key):
    """The 11 round keys (5.2)."""
    words = [list(key[n : n + 4]) for n in range(0, 16, 4)]
    constant = 1
    for n in range(4, 44):
        word = words[-1]
        if n % 4 == 0:
            word = [SBOX[b] for b in word[1:] + word[:1]]
            word[0] ^= constant
            constant = _times2(constant)
        words.append([a ^ b for a, b in zip(words[n - 4], word)])
    return [sum(words[n : n + 4], []) for n in range(0, 44, 4)]


def decrypt_block(round_keys, block):
    state = [a ^ b for a, b in zip(block, round_keys[10])]
    for n in range(9, -1, -1):
        state = [INVERSE_SBOX[state[INVERSE_SHIFT[i]]] ^ round_keys[n][i] for i in range(16)]
        if n:
            state = [INVERSE_MIX[0][state[c + r]] ^ INVERSE_MIX[1][state[c + (r + 1) % 4]] ^ INVERSE_MIX[2][state[c + (r + 2) % 4]]
                     ^ INVERSE_MIX[3][state[c + (r + 3) % 4]] for c in (0, 4, 8, 12) for r in range(4)]
    return bytes(state)


def decrypt_cbc_block(round_keys, previous, block):
    """One block of the CBC mode of NIST SP 800-38A; previous: the ciphertext block before it, or the Initialization Vector."""
    return bytes(a ^ b for a, b in zip(decrypt_block(round_keys, block), previous))
