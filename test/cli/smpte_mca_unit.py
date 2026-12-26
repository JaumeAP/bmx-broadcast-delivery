#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_mca.py (ST 377-4 MCA labels).

The sets and Local Tag map of a valid sample are copied, an MCA label is broken in memory and checked again; Items that
the writer always sets correctly are also fed to the helper functions directly. The valid variant of each case must not
raise the clause. Usage: smpte_mca_unit.py CHECKER_DIR MCA_SAMPLE
"""

import copy
import struct
import sys

checker_dir, sample = sys.argv[1:3]
sys.path.insert(0, checker_dir)
import mxf_mca as m  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0
seen = {}
original = c.check_mca


def spy(rep, sets, ul_tags):
    seen["args"] = (sets, ul_tags)
    return original(rep, sets, ul_tags)


c.check_mca = spy
c.check(sample)
c.check_mca = original
sets0, tags0 = seen["args"]


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, bad, good, clause, text):
    rep = c.Report()
    good(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = c.Report()
    bad(rep)
    expect(rep, name, clause, text, True)


def mca(mutate):
    def run(rep):
        sets = copy.deepcopy(sets0)
        mutate(sets, tags0)
        m.check_mca(rep, sets, tags0)
    return run


def label(sets, kind=None):
    return next(items for k, items in sets if k in m.MCA_KINDS and (kind is None or k == kind))


def tag(ul):
    return tags0[m._ul_key(ul)]


def unset(ul):
    return lambda sets, tags: label(sets).pop(tag(ul), None)


def put(ul, value):
    return lambda sets, tags: label(sets).__setitem__(tag(ul), value)


def both(*fs):
    return lambda sets, tags: [f(sets, tags) for f in fs]


def extra_label(kind):
    def f(sets, tags):
        items = dict(label(sets))
        items[0x3C0A] = bytes([0xCD]) * 16
        sets.append((kind, items))
    return f


nothing = mca(lambda sets, tags: None)
case("abstract MCA label", mca(extra_label(0x6A)), nothing, "377-4:6.1", "is abstract")
case("unreferenced MCA label", mca(extra_label(m.KIND_AUDIO_CHANNEL)), nothing, "377-4:6.1", "is not referenced by an Essence Descriptor")
case("MCA Label Dictionary ID", mca(unset(m.UL_DICTIONARY_ID)), nothing, "377-4:6.3", "MCA Label Dictionary ID missing")
case("MCA Link ID", mca(unset(m.UL_LINK_ID)), nothing, "377-4:6.3", "MCA Link ID missing")
case("MCA Tag Symbol", mca(unset(m.UL_TAG_SYMBOL)), nothing, "377-4:6.3", "MCA Tag Symbol missing")
case("MCA Content without Use Class", mca(both(unset(m.UL_USE_CLASS), put(m.UL_CONTENT, bytes(16)))), nothing, "377-4:6.3.15", "MCA Content and MCA Use Class")
case("Spoken Language Attribute without language", mca(both(unset(m.UL_SPOKEN_LANGUAGE), put(m.UL_SPOKEN_LANGUAGE_ATTRIBUTE, bytes(16)))), nothing,
     "377-4:6.3.19", "MCA Spoken Language Attribute without")
case("Additional Languages without language", mca(both(unset(m.UL_SPOKEN_LANGUAGE), put(m.UL_ADDITIONAL_LANGUAGES, b"en\x00"))), nothing, "377-4:6.3.20",
     "Additional Spoken Languages without")
case("Additional Attributes without Additional Languages", mca(both(unset(m.UL_ADDITIONAL_LANGUAGES), put(m.UL_ADDITIONAL_ATTRIBUTES, b"x\x00"))), nothing,
     "377-4:6.3.21", "Additional Language Attributes without")
case("Additional Attributes count", mca(both(put(m.UL_ADDITIONAL_LANGUAGES, b"en fr\x00"), put(m.UL_ADDITIONAL_ATTRIBUTES, b"x\x00"))), nothing,
     "377-4:6.3.21", "1 Additional Language Attributes for 2")


# 6.3.6 and 6.3.20: well-formed RFC 5646 tags (examples of RFC 5646 Appendix A)
case("Spoken Language tag", mca(put(m.UL_SPOKEN_LANGUAGE, b"english_US\x00")), mca(put(m.UL_SPOKEN_LANGUAGE, b"en-US\x00")), "377-4:6.3.6", "well-formed")
case("Additional Languages tag", mca(both(put(m.UL_SPOKEN_LANGUAGE, b"en"), put(m.UL_ADDITIONAL_LANGUAGES, b"fr e\x00"))),
     mca(both(put(m.UL_SPOKEN_LANGUAGE, b"en"), put(m.UL_ADDITIONAL_LANGUAGES, b"fr ca-ES\x00"))), "377-4:6.3.20", "well-formed")
for text, good in (("de", True), ("i-enochian", True), ("zh-Hant", True), ("zh-cmn-Hans-CN", True), ("sl-rozaj-biske", True), ("es-419", True),
                   ("de-CH-1901", True), ("x-whatever", True), ("de-Latn-DE-1996", True), ("en-US-u-islamcal", True), ("en-a-myext-b-another", True),
                   ("ca-ES-valencia", True), ("de-419-DE", False), ("a-DE", False), ("", False), ("en-", False), ("en US", False)):
    count += 1
    if m.is_language_tag(text) != good:
        failures.append("is_language_tag(%r) is %s" % (text, not good))


class Fake(dict):
    def has(self, ul):
        return ul in self


def parsed(kind, items, packages=(), raw=None):
    return (kind, "label", Fake(items), raw if raw is not None else {0x3C0A: b"u" * 16}, set(packages), kind)


def links(channel_packages, group_packages):
    channel = parsed(m.KIND_AUDIO_CHANNEL, {m.UL_SOUNDFIELD_GROUP_LINK: b"g" * 16, m.UL_LINK_ID: b"c" * 16}, channel_packages)
    group = parsed(m.KIND_SOUNDFIELD_GROUP, {m.UL_LINK_ID: b"g" * 16}, group_packages)
    return lambda rep: m._check_links(rep, [channel, group], {(m.KIND_SOUNDFIELD_GROUP, b"g" * 16): set(group_packages)})


def group_link(value):
    group = parsed(m.KIND_SOUNDFIELD_GROUP, {m.UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK: value, m.UL_LINK_ID: b"g" * 16})
    return lambda rep: m._check_links(rep, [group], {})


case("GroupOfSoundfieldGroupsLinkID not an array", group_link(b"x"), group_link(struct.pack(">II", 0, 16)), "377-4:6.5.1", "is not a UUID array")
case("link into another File Package", links({b"a"}, {b"b"}), links({b"a"}, {b"a"}), "377-4:6.1", "is in another File Package")


def channels(*values, groups=None):
    parsed_labels = [parsed(m.KIND_AUDIO_CHANNEL, {m.UL_CHANNEL_ID: v, **({m.UL_SOUNDFIELD_GROUP_LINK: groups[n]} if groups else {})},
                            raw={0x3C0A: bytes([n]) * 16}) for n, v in enumerate(values)]
    owners = {bytes([n]) * 16: [(b"descriptor", None)] for n in range(len(values))}
    return lambda rep: m._check_channel_ids(rep, parsed_labels, owners)


case("MCA Channel ID length", channels(b"\x00\x01"), channels(struct.pack(">I", 1)), "377-4:6.3.5", "is 2 bytes, shall be 4")
case("MCA Channel ID zero", channels(struct.pack(">I", 0)), channels(struct.pack(">I", 1)), "377-4:6.3.5", "MCA Channel ID is 0")
case("two labels on one channel", channels(struct.pack(">I", 1), struct.pack(">I", 1)), channels(struct.pack(">I", 1), struct.pack(">I", 2)), "377-4:5.1.1.1",
     "share MCA Channel ID 1")
ONE = struct.pack(">I", 1)
case("one channel in two Soundfield Groups", channels(ONE, ONE, groups=(b"g" * 16, b"h" * 16)), channels(ONE, ONE, groups=(b"g" * 16, b"g" * 16)),
     "377-4:5.1.1.1", "is in two Soundfield Groups")


# 6.3.2: labels that share an MCA Link ID describe the same channel or group
def link_ids(*labels):
    """labels: (kind, MCA Channel ID or MCA Label Dictionary ID, Essence Descriptor), all with one MCA Link ID."""
    found = [parsed(kind, {m.UL_LINK_ID: b"l" * 16, (m.UL_CHANNEL_ID if kind == m.KIND_AUDIO_CHANNEL else m.UL_DICTIONARY_ID): value},
                    raw={0x3C0A: bytes([n]) * 16}) for n, (kind, value, _) in enumerate(labels)]
    owners = {bytes([n]) * 16: [(desc, None)] for n, (_, _, desc) in enumerate(labels)}
    return lambda rep: m._check_link_ids(rep, found, owners)


AC, SG = m.KIND_AUDIO_CHANNEL, m.KIND_SOUNDFIELD_GROUP
repeated_group = link_ids((SG, b"51", b"d1"), (SG, b"51", b"d2"))
for name, bad in (("two channels", link_ids((AC, ONE, b"d1"), (AC, struct.pack(">I", 2), b"d1"))),
                  ("channels of two descriptors", link_ids((AC, ONE, b"d1"), (AC, ONE, b"d2"))),
                  ("two kinds of label", link_ids((AC, ONE, b"d1"), (SG, b"51", b"d1"))),
                  ("two Soundfield Groups", link_ids((SG, b"51", b"d1"), (SG, b"ST", b"d1")))):
    case("one MCA Link ID, " + name, bad, repeated_group, "377-4:6.3.2", "describe different things")


def one_link_id(sets, tags):
    for kind, items in sets:
        if kind in m.MCA_KINDS:
            items[tag(m.UL_LINK_ID)] = b"l" * 16


case("one MCA Link ID on every label of the sample", mca(one_link_id), nothing, "377-4:6.3.2", "describe different things")


# 6.2: Set Keys, Tables 1 and 2
def set_key(text):
    return lambda rep: m.check_mca_keys(rep, [(0, bytes.fromhex(text), 0, 0)])


for kind in ("6b", "6c", "6d"):
    for name, bad_key in (("version", "060e2b34025301020d01010101 01%s00"), ("structure kind", "060e2b34025301010d01010102 01%s00"),
                          ("reserved byte", "060e2b34025301010d01010101 01%s01"), ("registry designator", "060e2b34020501010d01010101 01%s00")):
        case("MCA Set Key %s %s" % (kind, name), set_key(bad_key % kind), set_key("060e2b34025301010d01010101 01%s00" % kind),
             "377-4:6.2", "is not the key of Tables 1 and 2")

if failures:
    print("\n".join(failures))
    print("%d of %d MCA cases failed" % (len(failures), count))
    sys.exit(1)
print("%d MCA cases passed" % count)
