# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Partitions of an MXF file against each other (ST 377-1 6 and 7), for mxf_smpte_check.py: their number and order, the Stream
IDs, the order of the items inside them, the KLV Alignment Grid, BodyOffset, and the Header Metadata repetitions."""

import collections
import hashlib
import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_sdticp import Faults
from mxf_structure import Model, batch_refs

FILL, INDEX, METADATA, ESSENCE, OTHER = "Fill item", "Index Table Segment", "Header Metadata", "essence", "other"
REFERENCE_ITEM = bytes.fromhex("06010104")  # bytes 9 to 12 of the Item ULs of the references between sets, Annex H
STRONG_GROUPS = (0x02, 0x05, 0x06)  # byte 13: one strong reference, a Batch and an Array of them
WEAK_PRIMARY_PACKAGE = 0x3B08


def is_strong(ul):
    """The Item UL is one of a strong reference (Annexes A to F)."""
    return ul is not None and ul[:4] == b"\x06\x0e\x2b\x34" and ul[8:12] == REFERENCE_ITEM and ul[12] in STRONG_GROUPS


def references(value):
    """The Instance UIDs of a StrongRef, or of a Batch or Array of them."""
    return [value] if len(value) == 16 else batch_refs(value) or []


def is_generalized(op):
    """8.3.3: byte 13 of a Generalized Operational Pattern is 01h to 03h."""
    return 1 <= op[12] <= 3


def _category(key):
    if is_fill(key):
        return FILL
    if key[:14] == INDEX_KEY_PREFIX:
        return INDEX
    if key[8:12] == ESSENCE_ITEM_DESIGNATOR or key[4] == 0x01:
        return ESSENCE
    if key == PRIMER_KEY or (key[4] == 0x02 and key[5] in (0x13, 0x53)):
        return METADATA
    return OTHER


def _name(p):
    return "%s partition at %d" % (KIND_NAMES[p["kind"]], p["offset"])


def check_partitions(rep, partitions, klvs, data, base, index_segments):
    """Everything of clauses 6 and 7 that compares partitions, or the items of one partition."""
    klvs = [k for k in klvs if k[1] != RIP_KEY]
    contents = []
    for n, p in enumerate(partitions):
        stop = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        contents.append(klvs[p["klv_index"] + 1 : stop])
    own = [(p, items) for p, items in zip(partitions, contents) if p["status"] != GENERIC_STREAM_STATUS]
    _check_kinds(rep, partitions, data, base)
    _check_stream_ids(rep, partitions, index_segments)
    for p, items in own:
        _check_order(rep, p, items)
    _check_segments(rep, own)
    ends = {id(p): (partitions[n + 1]["offset"] if n + 1 < len(partitions) else klvs[-1][2] + klvs[-1][3] - base) for n, p in enumerate(partitions)}
    _check_grid(rep, own, ends, base)


def _check_kinds(rep, partitions, data, base):
    """6.2.1, 6.2.7, 6.6: one Header Partition, at most one Footer Partition, at the end; the Run-In."""
    header = partitions[0]
    generalized = is_generalized(header["op"])
    for p in partitions[1:]:
        if p["kind"] == 2:
            rep.error("6.2.1", "%s: the Header Partition shall be the first partition of the file" % _name(p))
    for p in partitions[:-1]:
        if p["kind"] == 4:
            rep.error("6.2.7", "%s: the Footer Partition shall be the last partition of the file" % _name(p))
    if base and generalized:
        rep.error("6.2.1", "Run-In of %d bytes, shall not be present in a Generalized Operational Pattern" % base)
    if data[:base].find(PARTITION_PREFIX[:11]) >= 0:
        rep.error("6.6", "the Run-In has the first 11 bytes of the Partition Pack label")
    if partitions[-1]["kind"] == 4:
        for p in partitions[:-1]:
            if p["status"] in (2, 4) and p["footer"] == 0:
                rep.error("6.2.7", "%s: FooterPartition is 0 in a closed partition of a file with a Footer Partition" % _name(p))
    elif generalized:
        rep.error("6.2.7", "no Footer Partition, shall be present in a Generalized Operational Pattern")


def _check_stream_ids(rep, partitions, index_segments):
    """6.2.1: BodySID and IndexSID values are unique in the file; index and essence of one partition belong together."""
    bodies = {p["body_sid"] for p in partitions if p["status"] != GENERIC_STREAM_STATUS} - {0}
    generic = {p["body_sid"] for p in partitions if p["status"] == GENERIC_STREAM_STATUS} - {0}
    indexes = {p["index_sid"] for p in partitions} - {0}
    for sid in sorted(bodies & generic):
        rep.error("6.2.1", "Stream ID %d is both an Essence Container and a Generic Stream" % sid)
    for sid in sorted(indexes & (bodies | generic)):
        # SMPTE 377M-2004 allowed it, note 1 of 6.2.1
        finding = rep.warn if partitions[0]["minor"] == 2 else rep.error
        finding("6.2.1", "Stream ID %d is both a BodySID and an IndexSID" % sid)
    owner = {}
    for n, seg in index_segments:
        p = partitions[n]
        if p.get("has_essence") and seg["body_sid"] is not None and seg["body_sid"] != p["body_sid"]:
            rep.error("6.2.1", "%s: Index Table Segment for BodySID %d in a partition with essence of BodySID %d" % (
                _name(p), seg["body_sid"], p["body_sid"]))
        first = owner.setdefault(seg["body_sid"], seg["index_sid"])
        if first != seg["index_sid"]:
            rep.error("11.1", "BodySID %s is indexed by IndexSID %s and IndexSID %s" % (seg["body_sid"], first, seg["index_sid"]))
            owner[seg["body_sid"]] = seg["index_sid"]


def _check_order(rep, p, items):
    """6.4: Partition Pack, Header Metadata, Index Table Segments, essence, each one followed by one Fill item at most."""
    order = {METADATA: 0, INDEX: 1, ESSENCE: 2}
    reached, previous = -1, "Partition Pack"
    metadata_end = items[0][0] + p["hbc"] if items and p["hbc"] else None
    faults = Faults("%s, byte" % _name(p))
    for pos, key, vpos, length in items:
        category = _category(key)
        if category == FILL and previous == FILL:
            inside = metadata_end is not None and vpos + length < metadata_end
            if reached == 2 or inside:
                faults.add("warn", "6.3.3", pos, "adjacent KLV Fill items, should be one")
            else:
                faults.add("error", "6.4", pos, "more than one KLV Fill item between the items of the partition")
        elif category in order:
            if order[category] < reached:
                faults.add("error", "6.4", pos, "%s after %s" % (category, [name for name, n in order.items() if n == reached][0]))
            reached = max(reached, order[category])
        previous = category
    faults.finish(rep)
    if p["kind"] == 4 and reached == 2:
        rep.error("6.2.1", "%s: essence in the Footer Partition" % _name(p))


def _check_segments(rep, own):
    """7.1, 6.2.6: BodyOffset is the count of the bytes of the container before the partition, and each segment starts with the
    first element of an Edit Unit."""
    sizes, first_keys = {}, {}
    for p, items in own:
        essence = [k for k in items if _category(k[1]) == ESSENCE]
        if not essence or p["body_sid"] == 0:
            continue
        sid = p["body_sid"]
        expected = sizes.get(sid, 0)
        if p["body_offset"] != expected:
            rep.error("7.1", "%s: BodyOffset %d, the Essence Container has %d bytes before this partition" % (_name(p), p["body_offset"], expected))
        if essence[0][1] != first_keys.setdefault(sid, essence[0][1]):
            rep.error("6.2.6", "%s: the Essence Container segment does not start on an Edit Unit boundary (element %s)" % (
                _name(p), essence[0][1][12:].hex()))
        sizes[sid] = expected + items[-1][2] + items[-1][3] - essence[0][0]


def _check_grid(rep, own, ends, base):
    """6.4.1: the KLV Alignment Grid starts at the Partition Pack, and the partition ends on it."""
    grids = {}
    unaligned = collections.OrderedDict()
    for p, items in own:
        kag = p["kag"]
        essence = next((k for k in items if _category(k[1]) == ESSENCE), None)
        if essence is not None and kag:
            first = grids.setdefault(p["body_sid"], kag)
            if first != kag:
                rep.error("6.4.1", "%s: KAG %d, other partitions of BodySID %d have %d" % (_name(p), kag, p["body_sid"], first))
        if not 1 < kag <= 1048576:
            continue
        if (ends[id(p)] - p["offset"]) % kag:
            rep.error("6.4.1", "%s: the partition does not end on its KLV Alignment Grid of %d bytes" % (_name(p), kag))
        starts = [("the Preface", k) for k in items if k[1] == PREFACE_KEY]
        starts += [("an Index Table Segment", k) for k in items if _category(k[1]) == INDEX]
        starts += [("the first Content Package", essence)] if essence is not None else []
        for what, k in starts:
            if (k[0] - base - p["offset"]) % kag:
                unaligned.setdefault(what, (p, kag))
    for what, (p, kag) in unaligned.items():
        rep.warn("6.4.1", "%s: %s is not aligned to the KLV Alignment Grid of %d bytes, should be" % (_name(p), what, kag))
    if any(p["kag"] > 1 for p, _ in own) and any(p["kag"] <= 1 for p, _ in own):
        rep.warn("6.4.1", "some partitions use a KLV Alignment Grid and others do not")


# --- Header Metadata repetitions
class Metadata:
    """The sets of the Header Metadata of one partition, with their keys and the Item ULs of its Primer Pack."""

    def __init__(self, partition, data):
        self.partition = partition
        self.sets = []  # (key, {Local Tag: value})
        self.uls = {}
        for _, key, vpos, length in partition["hm"]:
            value = data[vpos : vpos + length]
            try:
                if key == PRIMER_KEY:
                    self.uls = dict(parse_primer(value)[1])
                elif key[:5] == LOCAL_SET_PREFIX and key[5] in (0x13, 0x53) and not is_fill(key):
                    self.sets.append((bytes(key), dict(parse_set_items(key, value))))
            except ValueError:
                pass  # reported by check_header_metadata, or below as a difference between the repetitions
        self.by_uid = {items[0x3C0A]: (key, items) for key, items in self.sets if 0x3C0A in items}
        self.digests = {}

    def _digest(self, uid):
        """A value that is the same for two sets with the same Items, strong references followed and Instance UIDs left out."""
        if uid not in self.by_uid:
            return b"unresolved"
        if uid not in self.digests:
            self.digests[uid] = b"cycle"
            key, items = self.by_uid[uid]
            h = hashlib.sha256(key)
            for part in sorted(self._items(items)):
                h.update(struct.pack(">I", len(part)) + part)
            self.digests[uid] = h.digest()
        return self.digests[uid]

    def _items(self, items):
        for tag, value in items.items():
            ul = self.uls.get(tag, struct.pack(">H", tag))
            if tag == 0x3C0A:
                continue
            if is_strong(ul):
                # an Array is ordered; a Batch is not (4.3)
                refs = [self._digest(r) for r in references(value)]
                value = b"".join(sorted(refs) if ul[12] == 0x05 else refs)
            elif tag == WEAK_PRIMARY_PACKAGE and value in self.by_uid:
                value = self.by_uid[value][1].get(0x4401, b"")
            yield bytes(ul[:7] + ul[8:]) + bytes(value)

    def kinds(self):
        """Set key -> the count of each digest."""
        out = {}
        for key, items in self.sets:
            out.setdefault(key, collections.Counter())[self._digest(items.get(0x3C0A))] += 1
        return out

    def own_kinds(self):
        """As kinds(), without following the references: names the sets that differ, not the ones that point to them."""
        out = {}
        for key, items in self.sets:
            plain = {t: v for t, v in items.items() if not is_strong(self.uls.get(t))}
            out.setdefault(key, collections.Counter())[tuple(sorted(self._items(plain)))] += 1
        return out


def check_repetitions(rep, partitions, data):
    """6.2.3: the Header Metadata of all closed partitions is the same, and the Incomplete status says whether a Best Effort
    Item has its Distinguished Value."""
    instances = [Metadata(p, data) for p in partitions if p["hm"]]
    for m in instances:
        p = m.partition
        unknown = sorted(set(distinguished_values(m)))
        if p["status"] in (3, 4) and unknown:
            rep.error("6.2.3", "%s: the partition is complete, but %s is not known (Distinguished Value)" % (_name(p), ", ".join(unknown)))
        elif p["status"] in (1, 2) and not unknown:
            rep.error("6.2.3", "%s: the partition is incomplete, but no Best Effort Item has its Distinguished Value" % _name(p))
    for p in partitions:
        if p["status"] in (1, 2) and p["hbc"] == 0:
            rep.error("6.2.3", "%s: the partition is incomplete, but it has no Header Metadata" % _name(p))
    closed = [m for m in instances if m.partition["status"] in (2, 4)]
    for m in closed[1:]:
        first = closed[0]
        if m.kinds() == first.kinds():
            continue
        a, b = first.own_kinds(), m.own_kinds()
        differ = sorted(key[13:15].hex() for key in set(a) | set(b) if a.get(key) != b.get(key))
        rep.error("6.2.3", "the Header Metadata of the closed partitions at %d and %d differs: %s" % (
            first.partition["offset"], m.partition["offset"], "sets of kind %s" % ", ".join(differ) if differ else "the references between the sets"))


# Best Effort Items: Local Tag -> (name, values that stand for "not known"), Annexes B.8 and F.4 to F.5
BEST_EFFORT_PICTURE = {
    0x320C: ("Frame Layout", (b"\xff",)),
    0x3203: ("Stored Width", (bytes(4),)),
    0x3202: ("Stored Height", (bytes(4),)),
    0x320E: ("Aspect Ratio", (bytes(8),)),
    0x320D: ("Video Line Map", (struct.pack(">IIII", 2, 4, 0, 0),)),
}
BEST_EFFORT_CDCI = {0x3301: ("Component Depth", (bytes(4),)), 0x3302: ("Horizontal Subsampling", (bytes(4),))}
BEST_EFFORT_RGBA = {0x3401: ("Pixel Layout", (bytes(16),))}
BEST_EFFORT_SOUND = {
    0x3D03: ("Audio Sampling Rate", (struct.pack(">ii", 0, 1), bytes(8))),
    0x3D07: ("Channel Count", (bytes(4),)),
    0x3D01: ("Quantization Bits", (bytes(4),)),
}
# ST 2067-201 5.9: the Channel Count of immersive audio is ignored, so its 0 does not make the file incomplete
KIND_IAB_DESCRIPTOR = 0x7B


def best_effort_items(kind, items):
    """(clause, Best Effort Items) of a File Descriptor, by its kind, or by its Items when it is a subclass of another document."""
    groups = {t >> 8 for t in items}
    cdci, rgba = kind == 0x28 or 0x33 in groups, kind == 0x29 or 0x34 in groups
    if kind == 0x27 or cdci or rgba or 0x32 in groups:
        yield "F.4.1", BEST_EFFORT_PICTURE
    if cdci:
        yield "F.4.2", BEST_EFFORT_CDCI
    if rgba:
        yield "F.4.3", BEST_EFFORT_RGBA
    if kind == 0x42 or 0x3D in groups:
        yield "F.5", BEST_EFFORT_SOUND


def distinguished_values(metadata):
    """Names of the Best Effort Items that have their Distinguished Value."""
    sets = [(key[14], items) for key, items in metadata.sets if key[8:12] == b"\x0d\x01\x01\x01" and key[13] == 0x01]
    for kind, items in sets:
        for _, table in best_effort_items(kind, items):
            for tag, (name, unknown) in table.items():
                if items.get(tag) in unknown and not (kind == KIND_IAB_DESCRIPTOR and tag == 0x3D07):
                    yield name
    model = Model(sets)
    for kind, track in sets:
        if kind != KIND_TIMELINE_TRACK:
            continue
        sequence = model.by_uid.get(track.get(0x4803), (None, {}))[1]
        parts = [sequence] + [model.by_uid[r][1] for r in batch_refs(sequence.get(0x1001, b"")) or [] if r in model.by_uid]
        if any(s.get(0x0202) == b"\xff" * 8 for s in parts):
            yield "Duration"
