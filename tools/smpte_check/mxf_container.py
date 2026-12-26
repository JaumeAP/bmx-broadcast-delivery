# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Content Packages, System Items, wrapping and index of a Generic Container (SMPTE ST 379-1 and ST 379-2), for
mxf_smpte_check.py. The keys of the Content Package are in mxf_essence.py (check_gc_layout)."""

from mxf_klv import *  # noqa: F401,F403
from mxf_essence import GC_SYSTEM_ITEMS, MAX_INTERLEAVE_SECONDS
from mxf_mca import _Items, _ul
from mxf_packages import index_entries
from mxf_sdticp import Faults
from mxf_structure import Model, _int_item, _seconds, _strong_ref, batch_refs

UL_SUB_DESCRIPTORS = _ul("060e2b34.01010109.06010104.06100000")

FRAME, CLIP, CUSTOM = "frame", "clip", "custom"
# Mapping Kind (byte 14 of the Essence Container label) -> (index of the byte that has the wrapping, value -> wrapping).
# A value that is not here is not looked at: the label does not tell the wrapping or its document is not known.
_FRAME_CLIP = {1: FRAME, 2: CLIP}
_FRAME_CLIP_CUSTOM = {1: FRAME, 2: CLIP, 3: CUSTOM}
WRAPPINGS = {
    0x01: (12, {2: FRAME}),  # ST 386, D-10
    0x02: (15, _FRAME_CLIP),  # ST 383, DV
    0x04: (15, _FRAME_CLIP),  # ST 381-1, MPEG elementary streams
    0x05: (15, {n: (FRAME if n % 4 == 1 else CLIP) for n in range(128) if n % 4 in (1, 2)}),  # ST 384, uncompressed
    0x06: (14, {1: FRAME, 2: CLIP, 3: FRAME, 4: CLIP, 8: CUSTOM, 9: CUSTOM, 0x0A: CUSTOM, 0x0B: CUSTOM}),  # ST 382, BWF and AES3
    0x07: (15, _FRAME_CLIP),  # ST 381-1, MPEG packetized elementary streams
    0x0A: (14, _FRAME_CLIP_CUSTOM),  # ST 388, A-law
    0x0C: (14, {1: FRAME, 2: CLIP, 4: FRAME, 6: FRAME}),  # ST 422, JPEG 2000
    0x0D: (12, {2: FRAME}),  # ST 436-1, VBI
    0x0E: (12, {2: FRAME}),  # ST 436-1, ANC
    0x0F: (15, _FRAME_CLIP),  # ST 381-3, AVC NAL units
    0x10: (15, _FRAME_CLIP),  # ST 381-3, AVC byte stream
    0x11: (14, _FRAME_CLIP),  # ST 2019-4, VC-3
    0x13: (15, {1: CLIP}),  # ST 429-5, timed text
    0x15: (14, _FRAME_CLIP),  # ST 2042-4, VC-2
    0x1C: (14, _FRAME_CLIP),  # RDD 44, ProRes
    0x1D: (15, {1: CLIP, 2: FRAME}),  # ST 2067-201 and RDD 60, IAB
    0x21: (14, {1: FRAME, 2: FRAME, 3: CLIP}),  # ST 2124, JPEG XS
    0x25: (14, _FRAME_CLIP),  # ST 2127-1, MGA
}
PICTURE_ITEMS = (0x05, 0x15)


def wrapping_of(label):
    """FRAME, CLIP, CUSTOM or None for an Essence Container label."""
    if len(label) != 16 or label[8:12] != ESSENCE_ITEM_DESIGNATOR or label[12] != 0x02:
        return None
    at, values = WRAPPINGS.get(label[13], (0, {}))
    return values.get(label[at])


class Container:
    """What the Header Metadata says of one Essence Container."""

    def __init__(self, model, package, ul_tags):
        views = model.tracks_of(package)
        self.tracks = [v for v in views if v.role == "essence"]
        self.timecodes = [v for v in views if v.role == "timecode"]
        self.descriptor = _strong_ref(package, 0x4701, model.by_uid)
        self.sub_descriptors = []
        self.file_descriptors = []  # (Items, Linked Track ID), the Multiple Descriptor with None
        labels = []
        if self.descriptor is not None:
            kind, items = self.descriptor
            self.sub_descriptors = batch_refs(_Items(items, ul_tags).get(UL_SUB_DESCRIPTORS) or b"") or []
            nested = batch_refs(items.get(0x3F01, b"")) or [] if kind == 0x44 else []
            parts = [model.by_uid[r][1] for r in nested if r in model.by_uid] or [items]
            self.file_descriptors = [(items, None)] + [(p, p.get(0x3006)) for p in parts if p is not items and 0x3006 in p]
            labels = [p[0x3004] for p in parts if 0x3004 in p]
        self.wrappings = {wrapping_of(label) for label in labels}

    def units(self):
        """(Edit Units of the longest Essence Track with its Origin, its duration in seconds), None when not known."""
        known = [((v.origin or 0) + v.duration, v.rate) for v in self.tracks if v.duration is not None and v.duration >= 0 and v.rate]
        return max(((n, _seconds(n, rate)) for n, rate in known), key=lambda u: u[1], default=(None, None))


def essence_containers(sets, ul_tags):
    """BodySID -> Container."""
    model = Model(sets)
    out = {}
    for kind, items in sets:
        body_sid = _int_item(items, 0x3F07, ">I", 4)
        package = model.packages.get(items.get(0x2701))
        if kind == 0x23 and body_sid and package is not None and package[0] == KIND_SOURCE_PACKAGE:
            out[body_sid] = Container(model, package[1], ul_tags)
    return out


def constrained_containers(rep, sets, headers):
    """379-2 7: BodySIDs of the containers that signal ST 379-2, by a Container Constraints SubDescriptor in the SubDescriptors
    of the top-most File Descriptor. headers: essence_containers()."""
    uids = {items.get(0x3C0A) for kind, items in sets if kind == KIND_CONTAINER_CONSTRAINTS}
    if not uids:
        return set()
    rep.info("379-2:7", "Container Constraints SubDescriptor present: ST 379-2 constraints apply")
    signalled = {sid for sid, h in headers.items() if uids & set(h.sub_descriptors)}
    if len(uids - {ref for h in headers.values() for ref in h.sub_descriptors}):
        rep.error("379-2:7", "Container Constraints SubDescriptor is not in the SubDescriptors of the top-most File Descriptor of an Essence Container")
    return signalled


def check_containers(rep, headers, constrained, packages, index_segments, data):
    """packages: content_packages(). An encrypted container is left out: its elements are Triplets."""
    for body_sid, content in sorted(packages.items()):
        if any(e.key[4] == 0x02 and e.key[12] not in GC_SYSTEM_ITEMS for e in content[0].elements):
            continue
        header = headers.get(body_sid)
        check_packets(rep, body_sid, content, body_sid in constrained, data)
        if header is None or not header.wrappings or None in header.wrappings:
            for document in ("ST 379-1", "ST 379-2"):
                rep.not_read(document, "the wrapping of BodySID %d, its Essence Container label does not give it" % body_sid)
        if header is not None:
            check_wrapping(rep, body_sid, header, content)
            if body_sid in constrained:
                check_constrained_wrapping(rep, body_sid, header, content, index_segments)


def check_packets(rep, body_sid, content, constrained, data):
    """379-1 5: nothing but KLV Fill between the elements. 6.2.2: the System Item values follow the coding that byte 6 of
    their keys names. 379-2 8.2 and 8.3: at most one KLV Fill after each element, at the same places in each Content Package."""
    faults = Faults("BodySID %d, Content Package" % body_sid)
    first = [len(e.fill) for e in content[0].elements]
    for n, package in enumerate(content):
        for e in package.elements:
            if e.key[12] in GC_SYSTEM_ITEMS:
                text = pack_fault(e.key, bytes(data[e.vpos : e.vpos + e.length]))
                if text:
                    faults.add("error", "379-1:6.2.2", n, "System Item element %s: %s" % (e.key.hex(), text))
            for pos, _, _ in e.fill:
                key = bytes(data[pos : pos + 16])
                if not is_fill(key):
                    faults.add("error", "379-1:5", n, "KLV Packet %s between the elements is not a Generic Container element" % key.hex())
        if constrained:
            if any(len(e.fill) > 1 for e in package.elements):
                faults.add("error", "379-2:8.2", n, "more than one KLV Fill item after an element")
            if [len(e.fill) for e in package.elements] != first:
                faults.add("error", "379-2:8.3", n, "KLV Fill items not at the places they have in the first one")
    faults.finish(rep)


def pack_fault(key, value):
    """What is wrong in a pack or Local Set, by the coding that byte 6 of its key gives (ST 336), or None."""
    coding = key[5]
    if coding == 0x05:
        return None  # fixed-length pack: its document gives the length
    if coding & 0x07 == 0x04 and coding & 0x18 == 0:
        tag_size = 0  # variable-length pack: lengths and values
    elif coding & 0x07 == 0x03:
        tag_size = {0x00: 1, 0x08: None, 0x10: 2, 0x18: 4}[coding & 0x18]  # None: BER object identifier
    else:
        return "byte 6 is %02xh, not a fixed-length pack, a variable-length pack or a Local Set" % coding
    length_size = {0x00: None, 0x20: 1, 0x40: 2, 0x60: 4}[coding & 0x60]  # None: BER
    at = 0
    try:
        while at < len(value):
            if tag_size is None:
                while value[at] & 0x80:
                    at += 1
                at += 1
            else:
                at += tag_size
            if length_size is None:
                size, at = read_ber(value, at)
            else:
                if at + length_size > len(value):
                    return "its value ends inside an item"
                size, at = int.from_bytes(value[at : at + length_size], "big"), at + length_size
            at += size
    except (IndexError, ValueError):
        return "its value ends inside an item"
    return None if at == len(value) else "its items do not end where its value ends"


def check_wrapping(rep, body_sid, header, content):
    """379-1 5.4.1 and 5.4.2: one Content Package in a clip-wrapped container; in a frame-wrapped one, a Content Package
    for each frame."""
    where = "BodySID %d" % body_sid
    if CLIP in header.wrappings and len(content) > 1:
        rep.error("379-1:5.4.2", "%s: the Essence Container label says clip wrapping, the container has %d Content Packages, shall be 1" % (where, len(content)))
    units, seconds = header.units()
    if header.wrappings == {FRAME} and len(content) == 1 and units is not None and units > 1 and seconds > MAX_INTERLEAVE_SECONDS:
        rep.error("379-1:5.4.1", "%s: the Essence Container label says frame wrapping, the one Content Package holds %d Edit Units" % (where, units))


def check_constrained_wrapping(rep, body_sid, header, content, index_segments):
    """379-2 8.1, 8.4 and 8.5: the duration of the Content Packages against the File Package Tracks, one element in a clip
    wrapping, and the meaning of the Stream Offsets."""
    where = "BodySID %d" % body_sid
    lengths = {_seconds(v.duration, v.rate) for v in header.tracks if v.duration is not None and v.duration >= 0 and v.rate}
    if len(lengths) > 1:
        rep.error("379-2:8.5", "%s: the Essence Tracks have different durations (%s s)" % (where, ", ".join(str(float(s)) for s in sorted(lengths))))
    rates = {v.rate for v in header.tracks}
    units, _ = header.units()
    if header.wrappings == {FRAME}:
        if len(rates) > 1:
            rep.error("379-2:8.4.1", "%s: the Essence Tracks have different Edit Rates, the Content Package has one duration" % where)
        elif units is not None and len(content) < units:
            rep.error("379-2:8.4.1", "%s: %d Content Packages for %d Edit Units, each one shall last one Edit Unit" % (where, len(content), units))
    if header.wrappings != {CLIP}:
        return
    elements = content[0].elements
    if len(content) > 1 or len(elements) > 1:
        rep.error("379-2:8.4.2", "%s: clip wrapping with %d elements, shall be one" % (where, sum(len(p.elements) for p in content)))
        return
    if elements[0].key[12] in PICTURE_ITEMS and units == 1:
        rep.error("379-2:8.1", "%s: clip wrapping of one picture, shall be identified as frame wrapping" % where)
    for _, seg in index_segments:
        if seg["body_sid"] != body_sid or seg["start"] is None:
            continue
        size = elements[0].length
        if seg["eubc"]:
            last = (seg["start"] + (seg["duration"] or 0)) * seg["eubc"]
            if last > size:
                rep.error("379-2:8.4.4", "%s: the Index Table goes to byte %d of the value of the clip, it has %d" % (where, last, size))
            continue
        offsets = [(n, offset) for n, _, _, _, offset, _ in index_entries(seg)]
        if any(offset >= size for _, offset in offsets):
            rep.error("379-2:8.4.4", "%s: a Stream Offset is not in the value of the clip, it has %d bytes" % (where, size))
        if any(n == 0 and offset for n, offset in offsets):
            rep.error("379-2:8.4.4", "%s: the first Stream Offset is not 0, the stream begins at the first byte of the value" % where)
