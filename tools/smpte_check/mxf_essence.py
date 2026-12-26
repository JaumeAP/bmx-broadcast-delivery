#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Essence Container checks of mxf_smpte_check.py: ST 379-1 layout, Track Numbers, ST 382 mapping, interleave."""

import struct
from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403
from mxf_structure import Model, _int_item, _seconds, _strong_ref, _track_view, batch_refs



GC_KEY_PREFIX = bytes.fromhex("060e2b34010201")  # ST 379-1 Table 2 bytes 1-7; byte 8 is the registry version
GC_ITEM_TYPES = {0x05: "CP picture", 0x06: "CP sound", 0x07: "CP data", 0x15: "GC picture", 0x16: "GC sound", 0x17: "GC data", 0x18: "GC compound"}
GC_SYSTEM_ITEMS = (0x04, 0x14)
MAX_ELEMENTS = 127  # of an Item, ST 379-1 5.1


def check_gc_layout(rep, body_sid, template, constrained):
    """ST 379-1 5.3, 6.2.1 and 7.1: the keys of the first Content Package of a Generic Container.
    constrained: the container signals ST 379-2 (Container Constraints SubDescriptor), which adds 8.5.1 and the fixed byte 8
    of Tables 2 and 3."""
    where = "BodySID %d" % body_sid
    items_seen = []
    for key in template:
        item = key[12]
        if item in GC_SYSTEM_ITEMS:
            if key[:5] != LOCAL_SET_PREFIX[:5] or key[6] != 0x01:  # Table 1: Sets and Packs, byte 6 is the pack or set kind
                rep.error("379-1:6.2.1", "%s: System Item key %s does not match Table 1 bytes 1 to 7" % (where, key.hex()))
        elif key[:7] != GC_KEY_PREFIX:
            rep.error("379-1:7.1", "%s: essence key %s does not start with the Table 2 bytes 1 to 7" % (where, key.hex()))
            continue
        if item not in GC_ITEM_TYPES and item not in GC_SYSTEM_ITEMS:
            rep.error("379-1:7.1", "%s: essence key %s has Item Type %02xh, not in Table 1 or Table 2" % (where, key.hex(), item))
        if item in GC_ITEM_TYPES and not (1 <= key[14] <= 0x7F and key[15] <= 0x7F and 1 <= key[13] <= 0x7F):
            rep.error("379-1:7.1", "%s: essence key %s has Element Count, Type or Number out of range" % (where, key.hex()))
        if constrained and key[7] != 0x01:
            rep.error("379-2:%s" % ("9.2.1" if item in GC_SYSTEM_ITEMS else "10.1"), "%s: key %s has the version %02xh in byte 8, shall be 01h" % (where, key.hex(), key[7]))
        # 04h and 14h are both System Items, 05h and 15h Picture Items, and so on
        if not items_seen or items_seen[-1] & 0x0F != item & 0x0F:
            if any(seen & 0x0F == item & 0x0F for seen in items_seen):
                rep.error("379-1:5.3", "%s: Content Package has two %02xh Items; an Item is a contiguous group of Elements" % (where, item))
            items_seen.append(item)
        elif items_seen[-1] != item:
            items_seen.append(item)
    if constrained and len(set(template)) != len(template):
        rep.error("379-2:8.5.1", "%s: Content Package has Elements with identical keys; multiple Elements of one track shall be combined" % where)
    system = [k for k in template if k[12] in GC_SYSTEM_ITEMS]
    if system:
        if template[0][12] not in GC_SYSTEM_ITEMS:
            rep.error("379-1:5.3", "%s: Content Package has a System Item that does not come first" % where)
        elif template[0][14] != 0x01:
            rep.error("379-1:6.2.1", "%s: first System Item element has Element Identifier %02xh, shall be 01h" % (where, template[0][14]))
    elif len(template) > 1:
        rep.info("379-1:5.3", "%s: Content Package of %d Elements without a System Item, one Element is recommended" % (where, len(template)))
    for item in items_seen:
        keys = [k for k in template if k[12] == item]
        if len(keys) > MAX_ELEMENTS:
            rep.error("379-1:5.1", "%s: Item %02xh has %d Elements, shall be up to %d" % (where, item, len(keys), MAX_ELEMENTS))
        if item in GC_ITEM_TYPES:
            numbers = [k[15] for k in dict.fromkeys(keys)]
            if len(set(numbers)) != len(numbers):
                rep.error("379-1:7.1", "%s: Item %02xh has Elements with the same Element Number, shall be unique in the Item" % (where, item))
            elif any(b != a + 1 for a, b in zip(numbers, numbers[1:])):
                rep.warn("379-1:7.1", "%s: Item %02xh has the Element Numbers %s, each one should be the one before plus 1" % (where, item, numbers))
            if any(k[13] != len(keys) for k in keys):
                rep.warn("379-1:7.1", "%s: Item %02xh has %d Elements, Element Count byte says %s" % (where, item, len(keys), sorted({k[13] for k in keys})))


def check_track_numbers(rep, sets, state):
    """ST 379-1 6.3 and 7.3, 377-1 9.5.7: File Package Essence Track Numbers equal bytes 13 to 16 of the Element keys."""
    model = Model(sets)
    packages = {uid: items for uid, (kind, items) in model.packages.items() if kind == KIND_SOURCE_PACKAGE}
    for kind, items in sets:
        if kind != 0x23 or len(items.get(0x3F07, b"")) != 4 or len(items.get(0x2701, b"")) != 32:
            continue
        body_sid = struct.unpack(">I", items[0x3F07])[0]
        package = packages.get(items[0x2701])
        if package is None or body_sid not in state:
            continue
        template = state[body_sid]["template"]
        elements = {int.from_bytes(k[12:16], "big") for k in template if k[12] not in GC_SYSTEM_ITEMS}
        system = {int.from_bytes(k[12:16], "big") for k in template if k[12] in GC_SYSTEM_ITEMS}  # 6.3: may have a Track
        views = model.tracks_of(package)
        numbers = [_int_item(v.items, 0x4804, ">I", 4) for v in views if v.role == "essence"]
        numbers = [n for n in numbers if n is not None]
        if len(set(numbers)) != len(numbers):
            rep.error("379-1:7.3", "BodySID %d: File Package Essence Tracks share a Track Number" % body_sid)
        orphans = []
        if not any(k[12] == 0x18 for k in template):  # the mapping document of a Compound Item numbers the Tracks of its components
            orphans = [("Track Number %08x matches no essence element key" % n) for n in sorted(set(numbers) - elements - system)]
        orphans += [("essence element %08x has no Track in the File Package" % n) for n in sorted(elements - set(numbers))]
        for text in orphans[:MAX_ORPHANS]:
            rep.error("379-1:7.3", "BodySID %d: %s" % (body_sid, text))
        if len(orphans) > MAX_ORPHANS:
            rep.error("379-1:7.3", "BodySID %d: and %d more" % (body_sid, len(orphans) - MAX_ORPHANS))


MAX_INTERLEAVE_SECONDS = 1  # ST 378 7.2.2 says "a limited duration (typically 1 frame)" and sets no number


def check_op1a_qualifiers(rep, op, sets, state):
    """ST 378 6.4.1, 6.4.2 and 7.2.2, 377-1 Table 11: qualifier bits 1 and 2 of an OP1a label. Bit 2 is compared with the
    Essence Container layout, state (InterleaveCheck.state): a container whose element grouping repeats is streamable; one
    that holds several elements once each, for more than MAX_INTERLEAVE_SECONDS, is not interleaved."""
    if op[14] & 0x02:
        rep.warn("378:6.4.1", "Operational Pattern qualifier bit 1 is 1 (external essence), OP1a essence should be in the file for interchange")
    if op[14] & 0x04:
        if any(st["groups"] > 1 for st in state.values()):
            rep.error("378:6.4.2", "Operational Pattern qualifier bit 2 is 1 (non-stream file), but the Essence Container is interleaved or frame wrapped")
        else:
            rep.warn("378:6.4.2", "Operational Pattern qualifier bit 2 is 1 (non-stream file), OP1a Essence Containers should be streamable")
        return
    model = Model(sets)
    for kind, items in sets:
        if kind != 0x23:
            continue
        st = state.get(_int_item(items, 0x3F07, ">I", 4))
        package = model.packages.get(items.get(0x2701))
        if st is None or package is None or st["groups"] > 1:
            continue
        elements = [k for k in st["template"] if k[12] not in GC_SYSTEM_ITEMS]
        lengths = [_seconds(v.duration, v.rate) for v in model.tracks_of(package[1]) if v.role == "essence"]
        longest = max((s for s in lengths if s is not None), default=0)
        if len(elements) > 1 and longest > MAX_INTERLEAVE_SECONDS:
            rep.error("378:6.4.2", "Operational Pattern qualifier bit 2 is 0 (stream file), but the %d elements of the Essence Container are not interleaved: each one occurs once in %s s" % (
                len(elements), float(longest)))


WAVE_ITEM_LENGTHS = {0x3D0A: 2, 0x3D0B: 1, 0x3D09: 4, 0x3D32: 16, 0x3D0D: 1, 0x3D0F: 2, 0x3D08: 1}
WAVE_DESCRIPTOR_KINDS = (0x47, 0x48)  # AES3 Audio Essence Descriptor, Wave Audio Essence Descriptor


def track_descriptors(sets):
    """(BodySID, Track Number) -> (Descriptor set kind, Descriptor Items, Edit Rate of the Track), for each File Package Track."""
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    descriptors = {}
    for kind, items in sets:
        if kind != 0x23 or len(items.get(0x3F07, b"")) != 4 or len(items.get(0x2701, b"")) != 32:
            continue
        body_sid = struct.unpack(">I", items[0x3F07])[0]
        for pkind, package in sets:
            if pkind != KIND_SOURCE_PACKAGE or package.get(0x4401) != items[0x2701]:
                continue
            desc = _strong_ref(package, 0x4701, by_uid)
            subs = [by_uid[r] for r in (batch_refs(desc[1].get(0x3F01, b"")) or []) if r in by_uid] if desc and desc[0] == 0x44 else [desc]
            for ref in batch_refs(package.get(0x4403, b"")) or []:
                if ref not in by_uid or by_uid[ref][0] not in TRACK_KINDS:
                    continue
                view = _track_view(by_uid, by_uid[ref][1])
                number, track_id = _int_item(view.items, 0x4804, ">I", 4), _int_item(view.items, 0x4801, ">I", 4)
                for sub in subs:
                    if sub is not None and (len(subs) == 1 or _int_item(sub[1], 0x3006, ">I", 4) == track_id):
                        descriptors[(body_sid, number)] = (sub[0], sub[1], view.rate)
    return descriptors


def check_wave_mapping(rep, sets, stats, all_ecs):
    """ST 382: Essence Container label and Sound Element key, length field sizes (6.5.5), Wave and AES3 Audio
    Essence Descriptor Items (A.1, A.2), PCM Block Align and Average Bytes Per Second (7.2), element size (6.2)."""
    wave_labels = {ec[14] for ec in all_ecs if ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[12] == 0x02 and ec[13] == 0x06}
    descriptors = track_descriptors(sets)

    for kind, items in sets:
        if kind not in WAVE_DESCRIPTOR_KINDS:
            continue
        clause = "382:A.2" if kind == 0x47 else "382:A.1"
        for tag, name in ((0x3D0A, "Block Align"), (0x3D09, "Average Bytes Per Second")):
            if tag not in items:
                rep.error(clause, "Audio Essence Descriptor lacks required %s (%04Xh)" % (name, tag))
        for tag, size in WAVE_ITEM_LENGTHS.items():
            if tag in items and len(items[tag]) != size:
                rep.error(clause, "Local Tag %04Xh is %d bytes, shall be %d" % (tag, len(items[tag]), size))
        channels, bits = _int_item(items, 0x3D07, ">I", 4), _int_item(items, 0x3D01, ">I", 4)
        block, average = _int_item(items, 0x3D0A, ">H", 2), _int_item(items, 0x3D09, ">I", 4)
        rate = items.get(0x3D03)
        if 0x3D06 not in items and None not in (channels, bits, block):  # no Sound Essence Compression: linear PCM
            if block != channels * ((bits + 7) // 8):
                rep.error("382:7.2", "Block Align %d, but %d channels of %d bits need %d" % (block, channels, bits, channels * ((bits + 7) // 8)))
            elif average is not None and rate is not None and len(rate) == 8:
                num, den = struct.unpack(">ii", rate)
                if den > 0 and average != num * block // den:
                    rep.error("382:7.2", "Average Bytes Per Second %d, but %d Hz and Block Align %d give %d" % (average, num // den, block, num * block // den))

    for (body_sid, key), (count, low, high, sizes) in sorted(stats.items()):
        if key[12] != 0x16 or key[14] not in (1, 2, 3, 4) or not wave_labels:
            continue
        where = "BodySID %d Sound Element %s" % (body_sid, key.hex())
        if key[14] not in wave_labels:
            rep.error("382:10", "%s: no Essence Container label with Content Kind %02xh" % (where, key[14]))
        need = 4 if key[14] in (1, 3) else 8
        if sizes != {need}:
            rep.error("382:6.5.5", "%s: KLV length field of %s bytes, shall be %d" % (where, "/".join(str(n) for n in sorted(sizes)), need))
        found = descriptors.get((body_sid, int.from_bytes(key[12:16], "big")))
        if need == 4 and found is not None and count > 2:
            _, items, edit_rate = found
            block, raw = _int_item(items, 0x3D0A, ">H", 2), items.get(0x3D03)
            if block and raw is not None and len(raw) == 8 and edit_rate:
                num, den = struct.unpack(">ii", raw)
                if den > 0 and (high - low) > 10 * block:
                    rep.error("382:6.2", "%s: element sizes differ by %d samples, shall be constant within +-5" % (where, (high - low) // block))
                elif den > 0 and _int_item(items, 0x3D02, ">B", 1) == 1 and Fraction(num, den) / edit_rate % 1 == 0 and high != low:
                    rep.error("382:6.2", "%s: Locked and sample rate is a multiple of the Edit Rate, so every element shall have the same size" % where)


MAX_STAT_KEYS = 4096
MAX_ORPHANS = 20


class InterleaveCheck:
    """10.6 and ST 379-1: in an interleaved Essence Container every Essence Element grouping (Content Package) has
    the same KLV Packets in the same order as the first one. A grouping starts at the key of the first packet."""

    def __init__(self, rep):
        self.rep = rep
        self.state = {}  # BodySID -> state
        self.stats_truncated = False
        self.encrypted = []  # (BodySID, items) of the ST 429-6 Encrypted Triplets read
        self.encrypted_bad = []  # (BodySID, reason) of those that did not parse
        self.stats = {}  # (BodySID, key) -> [packets, smallest length, largest length, set of length field sizes]

    def feed(self, body_sid, key, length=0, field_size=0):
        sk = (body_sid, key)
        stat = self.stats.get(sk)
        if stat is None:
            if len(self.stats) >= MAX_STAT_KEYS:
                self.stats_truncated = True
                stat = [0, length, length, set()]  # not kept: bounds memory on files with garbage keys
            else:
                stat = self.stats[sk] = [0, length, length, set()]
        stat[0] += 1
        stat[1], stat[2] = min(stat[1], length), max(stat[2], length)
        stat[3].add(field_size)
        st = self.state.get(body_sid)
        if st is None:
            self.state[body_sid] = {"template": [key], "done": False, "pos": 1, "groups": 1, "bad": False}
            return
        if st["bad"]:
            return
        template = st["template"]
        if not st["done"]:
            if key == template[0]:
                st.update(done=True, groups=2, pos=1)
            else:
                template.append(key)
                st["pos"] += 1
            return
        if key == template[0]:
            if st["pos"] != len(template):
                self._fail(body_sid, st, "has %d KLV Packets, the first has %d" % (st["pos"], len(template)))
                return
            st["groups"] += 1
            st["pos"] = 1
        elif st["pos"] >= len(template) or key != template[st["pos"]]:
            self._fail(body_sid, st, "has KLV key %s at packet %d, the first has %s" % (
                key.hex(), st["pos"] + 1, template[st["pos"]].hex() if st["pos"] < len(template) else "none"))
        else:
            st["pos"] += 1

    def _fail(self, body_sid, st, text):
        st["bad"] = True
        self.rep.error("10.6", "BodySID %d: Essence Element grouping %d %s" % (body_sid, st["groups"], text))

    def finish(self, constrained=()):
        """constrained: the BodySIDs of the containers that signal ST 379-2."""
        if self.stats_truncated:
            self.rep.warn("10.6", "more than %d distinct essence keys: statistics are partial" % MAX_STAT_KEYS)
        for body_sid, st in self.state.items():
            check_gc_layout(self.rep, body_sid, st["template"], body_sid in constrained)
            if st["done"] and not st["bad"] and st["pos"] != len(st["template"]):
                self._fail(body_sid, st, "has %d KLV Packets, the first has %d" % (st["pos"], len(st["template"])))
