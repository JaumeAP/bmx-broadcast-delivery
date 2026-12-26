# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Header Metadata sets of an MXF file (ST 377-1 4, 9, Annexes A to E), for mxf_smpte_check.py: set keys, value types, the tree
of strong references, the Preface batches, Tracks and their components, descriptive and application metadata plug-ins."""

import collections
import struct
import urllib.parse

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items, _ul, _ul_key, _utf16
from mxf_partitions import best_effort_items, is_generalized, is_strong, references
from mxf_structure import Model, _int_item, _seconds, batch_refs, is_encrypted_label

KIND_DM_SEGMENT, KIND_DM_SOURCE_CLIP = 0x41, 0x45
KIND_PACKAGE_MARKER, KIND_APPLICATION_PLUG_IN, KIND_APPLICATION_REFERENCED = 0x60, 0x61, 0x62
KIND_NETWORK_LOCATOR, KIND_TEXT_LOCATOR = 0x32, 0x33
KIND_MULTIPLE_DESCRIPTOR = 0x44

# Table 17: set kind -> name
SET_NAMES = {
    0x2F: "Preface", 0x30: "Identification", 0x18: "Content Storage", 0x23: "Essence Container Data", 0x36: "Material Package",
    0x37: "Source Package", 0x3B: "Timeline Track", 0x39: "Event Track", 0x3A: "Static Track", 0x0F: "Sequence", 0x11: "Source Clip",
    0x14: "Timecode Component", 0x41: "DM Segment", 0x45: "DM Source Clip", 0x09: "Filler", 0x60: "Package Marker",
    0x25: "File Descriptor", 0x27: "Generic Picture Essence Descriptor", 0x28: "CDCI Descriptor", 0x29: "RGBA Descriptor",
    0x42: "Generic Sound Essence Descriptor", 0x43: "Generic Data Essence Descriptor", 0x44: "Multiple Descriptor",
    0x32: "Network Locator", 0x33: "Text Locator", 0x61: "Application Plug-In", 0x62: "Application Referenced Object",
}
BER_LENGTH_KINDS = {0x09, 0x60, 0x61, 0x62}  # Table 17: byte 6 of the key may be 13h
ABSTRACT_KINDS = {0x01, 0x34, 0x24, 0x59, 0x38, 0x02, 0x03, 0x06, 0x08, 0x66}  # Table 19
NOT_DESCRIPTORS = set(SET_NAMES) - {0x25, 0x27, 0x28, 0x29, 0x42, 0x43, 0x44}

UL_SUB_DESCRIPTORS = _ul("060e2b34.01010109.06010104.06100000")
UL_APPLICATION_PLUG_INS = _ul("060e2b34.0101010c.06010104.020e0000")
UL_PACKAGE_MARKER = _ul("060e2b34.0101010c.06010104.020f0000")
UL_APPLICATION_SCHEMES = _ul("060e2b34.0101010c.01020210.02030000")
UL_RIP_PRESENT = _ul("060e2b34.0101010e.04040503.00000000")
UL_DM_PLUG_IN = _ul("060e2b34.0101010c.05200701.0e000000")
UL_DM_SCHEME = _ul("060e2b34.0101010c.04060804.00000000")
UL_LINKED_FRAMEWORK = _ul("060e2b34.0101010c.05200701.0c000000")
UL_LINKED_OBJECT = _ul("060e2b34.0101010c.05200701.11000000")
UL_APPLICATION_INSTANCE = _ul("060e2b34.0101010c.05200701.0d000000")
UL_APPLICATION_SCHEME = _ul("060e2b34.0101010c.04060803.00000000")
UL_LINKED_APPLICATION = _ul("060e2b34.0101010c.05200701.0b000000")
UL_DM_ENVIRONMENT = _ul("060e2b34.0101010c.05200701.10000000")
UL_SOURCE_CONTAINER = _ul("060e2b34.01010109.06010102.02000000")
UL_TIMEBASE_TRACK = _ul("060e2b34.0101010c.06010103.0e000000")

# Items of a fixed type, by their static Local Tag -> clause
TIMESTAMPS = {0x3B02: "A.2", 0x3C06: "A.3", 0x4405: "B.1", 0x4404: "B.1"}
PRODUCT_VERSIONS = {0x3C03: "A.3", 0x3C07: "A.3"}
STRINGS = {0x3C01: "A.3", 0x3C02: "A.3", 0x3C04: "A.3", 0x3C08: "A.3", 0x4402: "B.1", 0x4802: "B.6", 0x4001: "B.4", 0x4101: "B.5", 0x0602: "B.30"}
LABELS = {0x3B09: "A.2", 0x0201: "B.8", 0x3004: "F.2", 0x3005: "F.2", 0x3201: "F.4.1", 0x3210: "F.4.1", 0x321A: "F.4.1", 0x3219: "F.4.1",
          0x3D06: "F.5", 0x3E01: "F.6"}
UUIDS = {0x3C0A: "A.1", 0x0102: "A.1", 0x3C09: "A.3", 0x3C05: "A.3"}
BOOLEANS = {0x1503: "B.17", 0x3D02: "F.5", 0x330B: "F.4.2"}
BATCHES = {0x3B0A: "A.2", 0x3B0B: "A.2", 0x1901: "A.4", 0x1902: "A.4", 0x6102: "B.32", 0x6103: "B.33"}
FIXED_LENGTHS = {0x3B02: 8, 0x3B03: 16, 0x3B08: 16, 0x3B09: 16, 0x3C09: 16, 0x3C05: 16, 0x3C06: 8, 0x3C03: 10, 0x3C07: 10, 0x0102: 16,
                 0x0101: 16, 0x3C0A: 16, 0x2701: 32, 0x3F06: 4, 0x3F07: 4, 0x4701: 16, 0x6101: 16, 0x0601: 8, 0x3E01: 16}
LENGTH_CLAUSES = {0x3B: "A.2", 0x3C: "A.3", 0x01: "A.1", 0x27: "A.5", 0x3F: "A.5", 0x47: "E.2", 0x61: "B.32", 0x06: "B.30", 0x3E: "F.6"}

REQUIRED = {
    0x2F: ("A.2", ((0x3B02, "Last Modified Date"), (0x3B06, "Identifications"), (0x3B03, "Content Storage"))),
    0x32: ("B.4", ((0x4001, "URL String"),)),
    0x33: ("B.5", ((0x4101, "Locator Name"),)),
    KIND_DM_SOURCE_CLIP: ("B.33", ((0x0201, "Data Definition"), (0x1101, "SourcePackageID"), (0x1102, "SourceTrackID"))),
    KIND_DM_SEGMENT: ("B.32", ((0x0201, "Data Definition"),)),
}
# Local Tag of a strong reference -> (clause, Item, kinds it can point to)
TARGETS = {
    0x3B06: ("A.2", "Preface Identifications", {0x30}),
    0x3B03: ("A.2", "Preface Content Storage", {0x18}),
    0x1902: ("A.4", "Content Storage Essence Container Data", {0x23}),
    0x2F01: ("B.2", "Descriptor Locators", {KIND_NETWORK_LOCATOR, KIND_TEXT_LOCATOR}),
}
RESOLVED_ELSEWHERE = {0x1901, 0x4403, 0x4803, 0x1001, 0x3F01, 0x3B03}  # mxf_structure.py says when their target is missing

PICTURE, SOUND, DATA, TIMECODE, DESCRIPTIVE = "picture", "sound", "data", "timecode", "descriptive metadata"


def definition_class(label):
    """The kind of Track of a Data Definition label (RP 224, 01.03.02), or None for another label."""
    if label[:4] != b"\x06\x0e\x2b\x34":
        return None
    if label[8:12] == b"\x01\x03\x02\x01":
        return TIMECODE if label[12] in (1, 2, 3) else DESCRIPTIVE if label[12] == 0x10 else None
    if label[8:12] == b"\x01\x03\x02\x02":
        return {1: PICTURE, 2: SOUND, 3: DATA}.get(label[12])
    return None


COMPONENTS = {  # B.9: Structural Components of a Sequence
    TIMECODE: {KIND_TIMECODE},
    DESCRIPTIVE: {KIND_DM_SEGMENT, KIND_DM_SOURCE_CLIP, KIND_FILLER},
    PICTURE: {KIND_SOURCE_CLIP, KIND_FILLER},
    SOUND: {KIND_SOURCE_CLIP, KIND_FILLER},
    DATA: {KIND_SOURCE_CLIP, KIND_FILLER},
}


class Header:
    """The Header Metadata that the checks below share."""

    def __init__(self, sets, header_hm, data, ul_tags, partitions, minor):
        self.sets = sets
        self.model = Model(sets)
        self.by_uid = self.model.by_uid
        self.ul_tags = ul_tags
        self.uls = {}
        for _, key, vpos, length in header_hm:
            if key == PRIMER_KEY:
                try:
                    self.uls = dict(parse_primer(data[vpos : vpos + length])[1])
                except ValueError:
                    pass  # reported by check_primer
        self.partitions = partitions
        self.minor = minor
        self.op = partitions[0]["op"]
        self.preface = next((items for kind, items in sets if kind == 0x2F), {})
        self.keys = {}  # Instance UID -> set key
        for _, key, vpos, length in header_hm:
            if key[:5] == LOCAL_SET_PREFIX and key[5] in (0x13, 0x53):
                try:
                    uid = dict(parse_set_items(key, data[vpos : vpos + length])).get(0x3C0A)
                except ValueError:
                    continue  # reported by check_header_metadata
                self.keys.setdefault(uid, bytes(key))

    def item(self, items, ul):
        return _Items(items, self.ul_tags).get(ul)

    def strong(self, items):
        """[(Local Tag, Instance UID)] of the strong references of a set."""
        return [(tag, ref) for tag, value in items.items() if is_strong(self.uls.get(tag)) for ref in references(value)]

    def name(self, kind, items):
        if kind in SET_NAMES:
            return SET_NAMES[kind]
        key = self.keys.get(items.get(0x3C0A))
        return "set %s" % (key.hex() if key else "of kind %02xh" % kind)

    def below(self, items):
        """The sets that a set references, directly or not."""
        found, waiting = {}, [ref for _, ref in self.strong(items)]
        while waiting:
            ref = waiting.pop()
            if ref in self.by_uid and ref not in found:
                found[ref] = self.by_uid[ref]
                waiting += [r for _, r in self.strong(self.by_uid[ref][1])]
        return found


def check_sets(rep, sets, header_hm, data, ul_tags, partitions, has_rip):
    header = Header(sets, header_hm, data, ul_tags, partitions, partitions[0]["minor"])
    _check_keys(rep, header_hm, data)
    for kind, items in sets:
        if kind in SET_NAMES or 0x3004 in items:
            _check_types(rep, header, kind, items)
        if kind in REQUIRED:
            clause, required = REQUIRED[kind]
            for tag, name in required:
                if tag not in items:
                    rep.error(clause, "%s lacks required %s (%04Xh)" % (SET_NAMES[kind], name, tag))
        for clause, table in best_effort_items(kind, items):
            for tag, (name, _) in table.items():
                if tag not in items:
                    rep.error(clause, "%s lacks Best Effort %s (%04Xh), which shall always be encoded" % (header.name(kind, items), name, tag))
    _check_references(rep, header)
    _check_preface(rep, header, has_rip)
    for package_kind, package in sets:
        if package_kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            _check_package(rep, header, package_kind, package)
    _check_container_data(rep, header)
    _check_descriptive(rep, header)
    _check_application(rep, header)


def _check_keys(rep, header_hm, data):
    """9.1, 9.3, 9.5.1, 9.6: the Preface is the first set; the keys and the length fields of the sets."""
    first = None
    long_form = 0
    for pos, key, vpos, length in header_hm:
        if key[:5] != LOCAL_SET_PREFIX or key[5] not in (0x13, 0x53):
            continue
        if first is None:
            first = key
            if key != PREFACE_KEY:
                rep.error("9.5.1", "the first Header Metadata Set is %s, shall be the Preface" % key.hex())
        long_form += vpos - pos != 20
        if key[5] == 0x13:
            try:
                longest = max((len(v) for _, v in parse_set_items(key, data[vpos : vpos + length])), default=0)
            except ValueError:
                continue  # reported by check_header_metadata
            if longest <= 65535:
                rep.error("9.3", "set %s uses BER local lengths, shall use 2-byte lengths when no Item is longer than 65535 bytes" % key.hex())
        if key[8:14] != b"\x0d\x01\x01\x01\x01\x01":
            continue
        if key[14] in ABSTRACT_KINDS:
            rep.error("9.6.2", "set %s has the label of an abstract group of Table 19" % key.hex())
        elif key[14] in SET_NAMES:
            if key[5] == 0x13 and key[14] not in BER_LENGTH_KINDS:
                rep.error("9.6.1", "%s: byte 6 of the key is 13h, shall be 53h" % SET_NAMES[key[14]])
            if key[6] != 0x01 or key[15] != 0x00:
                rep.error("9.6.1", "%s: key %s is not the one of Table 16" % (SET_NAMES[key[14]], key.hex()))
    if long_form:
        rep.warn("9.3", "%d Header Metadata Sets do not have a 4-byte BER length, should have" % long_form)


def _check_types(rep, header, kind, items):
    """4.2, 4.3: the values of the Items by their type."""
    name = header.name(kind, items)
    counters = []  # UUIDs and UMIDs that are small numbers

    def bad(clause, tag, text):
        rep.error(clause, "%s: Local Tag %04Xh %s" % (name, tag, text))

    for tag, value in items.items():
        if tag in FIXED_LENGTHS and len(value) != FIXED_LENGTHS[tag]:
            bad(LENGTH_CLAUSES[tag >> 8], tag, "is %d bytes, shall be %d" % (len(value), FIXED_LENGTHS[tag]))
        elif tag in TIMESTAMPS and len(value) == 8 and any(value) and not _is_timestamp(value):
            bad("4.3", tag, "is not a date and time: %s" % value.hex())
        elif tag in PRODUCT_VERSIONS and len(value) == 10 and struct.unpack(">5H", value)[4] > 5:
            bad("4.3", tag, "has release number %d, shall be 0 to 5" % struct.unpack(">5H", value)[4])
        elif tag in STRINGS and (len(value) % 2 or _utf16(value) is None):
            bad("4.3", tag, "is not a UTF-16 string")
        elif tag in LABELS and len(value) == 16 and value[0] & 0x80:
            bad("4.2.1", tag, "is not a Universal Label: %s" % value.hex())
        elif tag in UUIDS and len(value) == 16 and not any(value[:12]):
            counters.append(name)
        elif tag in UUIDS and len(value) == 16 and not value[8] & 0x80:
            bad("4.2.1", tag, "is not a UUID: %s" % value.hex())
        elif tag in BOOLEANS and len(value) == 1 and value[0] > 1:
            bad(BOOLEANS[tag], tag, "is %d, a Boolean is 0 or 1" % value[0])
        elif tag in BATCHES:
            size = 16 if tag < 0x6000 else 4
            elements = batch_items(value, size)
            if elements is None:
                bad(BATCHES[tag], tag, "is not a Batch of %d-byte elements" % size)
            elif len(set(elements)) != len(elements):
                bad("4.3", tag, "has an element twice, a Batch shall not")
    if kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
        uid = items.get(0x4401, b"")
        if len(uid) == 32 and not any(uid[:8]):
            counters.append(name)
        elif len(uid) == 32 and not (uid[:6] == b"\x06\x0a\x2b\x34\x01\x01" and uid[12] == 0x13):
            bad("4.2", 0x4401, "is not a basic UMID: %s" % uid.hex())
    if counters:
        rep.not_read("ST 377-1", "the identifiers, which are the counters of the test mode of the writer")


def batch_items(value, size):
    """The elements of a Batch or Array of elements of that size, None when it is malformed."""
    if len(value) < 8:
        return None
    count, length = struct.unpack(">II", value[:8])
    if (count and length != size) or len(value) != 8 + count * length:
        return None
    return [bytes(value[8 + size * i : 8 + size * (i + 1)]) for i in range(count)]


def _is_timestamp(value):
    _, month, day, hour, minute, second, fraction = struct.unpack(">hBBBBBB", value)
    return 1 <= month <= 12 and 1 <= day <= 31 and hour < 24 and minute < 60 and second < 61 and fraction < 250


def _check_references(rep, header):
    """9.3.2, 9.5.1: each strong reference has its set, each set one owner, and the Preface reaches them all."""
    owners = collections.Counter()
    dark = set()
    for kind, items in header.sets:
        what = header.name(kind, items)
        for tag, ref in header.strong(items):
            owners[ref] += 1
            target = header.by_uid.get(ref)
            if target is None:
                if tag not in RESOLVED_ELSEWHERE:
                    rep.error("9.3.2", "%s: strong reference %04Xh to %s, no such Set in the header" % (what, tag, ref.hex()))
            elif tag in TARGETS and target[0] not in TARGETS[tag][2]:
                clause, item, _ = TARGETS[tag]
                rep.error(clause, "%s references a %s" % (item, header.name(*target)))
        # a private Item may reference a private set: its type is not known, so its set is not taken as lost
        for tag, value in items.items():
            if header.uls.get(tag, b"")[8:12] != b"\x06\x01\x01\x04" and tag != 0x3C0A and (len(value) == 16 or len(value) % 16 == 8):
                dark.update(ref for ref in references(value) if ref in header.by_uid)
    for ref, count in owners.items():
        if count > 1 and ref in header.by_uid:
            rep.error("9.3.2", "%s %s has %d strong references, shall have one owner" % (header.name(*header.by_uid[ref]), ref.hex(), count))
    if not header.preface:
        return
    reached = set(header.below(header.preface)) | {header.preface.get(0x3C0A)} | dark
    for uid, (kind, items) in header.by_uid.items():
        if uid not in reached:
            rep.error("9.5.1", "%s %s is not reached from the Preface by strong references" % (header.name(kind, items), uid.hex()))


def _descriptors(header, package):
    """[File or Physical Descriptor sets of a Source Package], the Multiple Descriptor first."""
    top = header.by_uid.get(package.get(0x4701))
    if top is None:
        return []
    nested = batch_refs(top[1].get(0x3F01, b"")) or [] if top[0] == KIND_MULTIPLE_DESCRIPTOR else []
    return [top] + [header.by_uid[r] for r in nested if r in header.by_uid]


def _top_level(header):
    """{Package UID: Source Package} that the Material Packages reference."""
    found = {}
    for kind, package in header.sets:
        if kind != KIND_MATERIAL_PACKAGE:
            continue
        for view in header.model.tracks_of(package):
            for _, clip in view.comps:
                target = header.model.packages.get(clip.get(0x1101))
                if target is not None and target[0] == KIND_SOURCE_PACKAGE:
                    found[clip[0x1101]] = target[1]
    return found


def _container_data(header):
    """[(Linked Package UID, BodySID, IndexSID)] of the Essence Container Data sets. Both zero is as if it were absent (9.5.8)."""
    out = [(items.get(0x2701), _int_item(items, 0x3F07, ">I", 4) or 0, _int_item(items, 0x3F06, ">I", 4) or 0)
           for kind, items in header.sets if kind == 0x23]
    return [e for e in out if e[1] or e[2]]


def _check_preface(rep, header, has_rip):
    """A.2, 7.1, 7.5.2: Identifications, and the EssenceContainers batches against the File Descriptors."""
    if 0x3B06 in header.preface and not batch_refs(header.preface[0x3B06]):
        rep.error("7.5.2", "Preface Identifications is empty, shall have the Identification of the creation of the file")
    linked = {uid for uid, body, _ in _container_data(header) if body}
    every, internal = set(), set()
    for uid, package in _top_level(header).items():
        labels = {bytes(items[0x3004]) for _, items in _descriptors(header, package) if len(items.get(0x3004, b"")) == 16}
        every |= labels
        internal |= labels if uid in linked else set()
    # ST 429-6 6: the label of an encrypted container replaces the one that its Cryptographic Context keeps
    replaced = {bytes(header.item(items, UL_SOURCE_CONTAINER) or b"") for kind, items in header.sets if kind == KIND_CRYPTO_CONTEXT}

    def lacking(labels, listed):
        return labels - set(listed) - (replaced if any(is_encrypted_label(e) for e in listed) else set())

    batch = batch_items(header.preface.get(0x3B0A, b""), 16)
    for label in sorted(lacking(every, batch)) if batch is not None else []:
        rep.error("A.2", "Preface EssenceContainers lacks %s, the Essence Container of a File Descriptor" % label.hex())
    missing = {}
    for p in header.partitions:
        if p["status"] in (2, 4):
            for label in lacking(internal, [bytes(e) for e in p["ecs"]]):
                missing.setdefault(label, p)
        if len({bytes(e) for e in p["ecs"]}) != len(p["ecs"]):
            rep.error("4.3", "%s partition at %d: EssenceContainers has a label twice, a Batch shall not" % (KIND_NAMES[p["kind"]], p["offset"]))
    for label, p in sorted(missing.items()):
        rep.error("7.1", "%s partition at %d: EssenceContainers lacks %s, the Essence Container of a File Descriptor" % (
            KIND_NAMES[p["kind"]], p["offset"], label.hex()))
    flag = header.item(header.preface, UL_RIP_PRESENT)
    if flag is not None and bool(flag[0]) != has_rip:
        rep.error("A.2", "Preface Is RIP Present is %s, the file has %s Random Index Pack" % (bool(flag[0]), "a" if has_rip else "no"))


def _check_package(rep, header, kind, package):
    """9.5.4 to 9.5.6, B.1, B.6, B.15, E: a Package, its Descriptors and its Tracks."""
    what = "Material Package" if kind == KIND_MATERIAL_PACKAGE else "Source Package"
    views = header.model.tracks_of(package)
    track_ids = {_int_item(v.items, 0x4801, ">I", 4) for v in views}
    timecodes = []
    for view in views:
        role = _check_track(rep, header, what, view)
        if role == TIMECODE:
            timecodes.append(_int_item(view.items, 0x4804, ">I", 4))
        elif kind == KIND_MATERIAL_PACKAGE and _int_item(view.items, 0x4804, ">I", 4):
            rep.warn("B.6", "%s: Track Number %08xh of a Track, should be 0" % (what, _int_item(view.items, 0x4804, ">I", 4)))
    if len(timecodes) > 1 and sorted(timecodes) != [0] * (len(timecodes) - 1) + [1]:
        # new in this revision: a 377M-2004 file did not have to name the default one
        finding = rep.warn if header.minor == 2 else rep.error
        finding("B.15", "%s: the Track Numbers of its %d Timecode Tracks are %s, one shall be 1 and the others 0" % (
            what, len(timecodes), ", ".join(str(n) for n in timecodes)))
    marker = header.by_uid.get(header.item(package, UL_PACKAGE_MARKER))
    if marker is not None:
        _check_marker(rep, header, marker, views)
    if kind == KIND_SOURCE_PACKAGE:
        _check_descriptors(rep, header, package, views, track_ids)


def _check_marker(rep, header, marker, views):
    """B.34: the Timebase Reference Track ID is the one of an Essence Track of the Material Package."""
    if marker[0] != KIND_PACKAGE_MARKER:
        rep.error("E.1", "Material Package: the Package Marker reference leads to a %s" % header.name(*marker))
        return
    value = header.item(marker[1], UL_TIMEBASE_TRACK)
    if value is None:
        rep.error("B.34", "Package Marker lacks required Timebase Reference Track ID")
    elif value not in [v.items.get(0x4801) for v in views if v.role == "essence"]:
        rep.error("B.34", "Package Marker: Timebase Reference Track ID %s is not an Essence Track of the Material Package" % value.hex())


def _check_descriptors(rep, header, package, views, track_ids):
    """9.5.4 to 9.5.6, 10.5.3, 10.5.4, F.2, F.3: Descriptors, their Linked Track ID, Locators and SubDescriptors."""
    descriptors = _descriptors(header, package)
    if not descriptors:
        if 0x4701 not in package:
            rep.error("9.5.4", "Source Package has no Descriptor")
        return
    if descriptors[0][0] in NOT_DESCRIPTORS:
        rep.error("E.2", "Source Package Descriptor references a %s" % header.name(*descriptors[0]))
        return
    multiple = descriptors[0][0] == KIND_MULTIPLE_DESCRIPTOR
    links = []
    for n, (kind, items) in enumerate(descriptors):
        what = header.name(kind, items)
        link = _int_item(items, 0x3006, ">I", 4)
        links.append(link)
        if n and (kind == KIND_MULTIPLE_DESCRIPTOR or 0x3004 not in items):
            rep.error("F.3", "Multiple Descriptor references a %s, shall reference File Descriptors" % what)
        if n and link is None:
            rep.error("F.2", "%s: no Linked Track ID in a File Descriptor of a Multiple Descriptor" % what)
        elif link is not None and link not in track_ids:
            rep.error("F.2", "%s: Linked Track ID %d is not a Track of the Package" % (what, link))
        if n and 0x2F01 in items:
            rep.error("10.5.3", "%s: Locators in a File Descriptor of a Multiple Descriptor" % what)
        value = header.item(items, UL_SUB_DESCRIPTORS)
        refs = batch_refs(value) if value is not None else None
        if value is not None and not refs:
            rep.error("10.5.4", "%s: the SubDescriptors Property references no SubDescriptor" % what)
        for ref in refs or []:
            if ref in header.by_uid and (header.by_uid[ref][0] in SET_NAMES or 0x3004 in header.by_uid[ref][1]):
                rep.error("10.5.4", "%s: SubDescriptors references a %s" % (what, header.name(*header.by_uid[ref])))
    if multiple:
        for view in views:
            if view.role == "essence" and _int_item(view.items, 0x4801, ">I", 4) not in links[1:]:
                rep.error("9.5.5", "Source Package: no File Descriptor for the Essence Track with Track ID %s" % _int_item(view.items, 0x4801, ">I", 4))


def _check_track(rep, header, what, view):
    """B.6 to B.33: a Track, its Sequence and its components. Returns the kind of Track of the Data Definition."""
    track_kind = next((k for k, items in header.sets if items is view.items), KIND_TIMELINE_TRACK)
    track_id = _int_item(view.items, 0x4801, ">I", 4)
    where = "%s Track %s" % (what, track_id)
    if not track_id:
        finding = rep.warn if header.minor == 2 else rep.error
        finding("B.7", "%s: %s, shall be present and not 0" % (where, "Track ID 0" if track_id == 0 else "no Track ID"))
    if view.rate is None and track_kind == KIND_TIMELINE_TRACK and 0x4B01 in view.items:
        rep.error("B.12", "%s: Edit Rate is not a positive number" % where)
    sequence = header.by_uid.get(view.items.get(0x4803), (None, {}))[1]
    role = definition_class(sequence.get(0x0201, b""))
    if view.origin is not None and view.origin < 0 and role in (PICTURE, SOUND, DATA) and what == "Source Package":
        rep.error("9.4.2", "%s: Origin %d of an Essence Track, shall not be negative" % (where, view.origin))
    parts = [(None, sequence)] + view.comps
    for kind, items in view.comps:
        name = header.name(kind, items)
        if role is not None and kind in SET_NAMES and kind not in COMPONENTS[role]:
            rep.error("B.11" if kind == KIND_FILLER else "B.9", "%s: the Sequence of a %s Track references a %s" % (where, role, name))
        if kind == KIND_FILLER and track_kind != KIND_TIMELINE_TRACK:
            rep.error("B.11", "%s: a Filler outside a Timeline Track" % where)
        if definition_class(items.get(0x0201, b"")) not in (None, role) and role is not None:
            rep.error("B.8", "%s: the Data Definition of its %s is for %s, the one of the Sequence for %s" % (
                where, name, definition_class(items[0x0201]), role))
        if kind == KIND_FILLER and (_int_item(items, 0x0202, ">q", 8) or 0) <= 0:
            rep.error("B.11", "%s: a Filler without a Duration greater than 0" % where)
        if kind in (KIND_SOURCE_CLIP, KIND_DM_SOURCE_CLIP):
            _check_clip(rep, header, where, items, view.rate)
        if kind == KIND_TIMECODE:
            _check_timecode(rep, where, items, view.rate)
    durations = [_int_item(items, 0x0202, ">q", 8) for _, items in parts]
    for (kind, items), duration in zip(parts, durations):
        name = SET_NAMES.get(kind, "Sequence")
        if track_kind == KIND_STATIC_TRACK:
            if 0x0202 in items:
                rep.error("B.8", "%s: %s of a Static Track has a Duration" % (where, name))
        elif duration is not None and duration < (-1 if track_kind == KIND_TIMELINE_TRACK else 0):
            rep.error("4.2", "%s: Duration %d of a %s" % (where, duration, name))
        elif track_kind == KIND_TIMELINE_TRACK and 0x0202 not in items and items:
            rep.error("B.8", "%s: %s lacks the Duration, a Best Effort Item of a Timeline Track" % (where, name))
        if kind == KIND_DM_SEGMENT and (0x0601 in items) != (track_kind == KIND_EVENT_TRACK):
            rep.error("B.30", "%s: Event Start Position %s" % (where, "of a DM Segment that is not in an Event Track" if 0x0601 in items
                                                               else "missing in a DM Segment of an Event Track"))
    if track_kind == KIND_TIMELINE_TRACK and view.comps and all(d is not None and d >= 0 for d in durations):
        if durations[0] != sum(durations[1:]):
            rep.error("B.9", "%s: Sequence Duration %d, its components last %d" % (where, durations[0], sum(durations[1:])))
    elif track_kind == KIND_EVENT_TRACK:
        _check_events(rep, where, view.comps, durations)
    return role


def _check_events(rep, where, comps, durations):
    """B.9: the Duration of the Sequence of an Event Track goes from its first event to the end of the last one. The text takes
    the end of the events for both limits; both readings are accepted."""
    starts = [_int_item(items, 0x0601, ">q", 8) for _, items in comps]
    if durations[0] is None or not starts or None in starts or None in durations[1:]:
        return
    ends = [s + d for s, d in zip(starts, durations[1:])]
    if durations[0] not in (max(ends) - min(starts), max(ends) - min(ends)):
        rep.error("B.9", "%s: Sequence Duration %d, its events go from %d to %d" % (where, durations[0], min(starts), max(ends)))


def _check_clip(rep, header, where, clip, rate):
    """9.5.7, B.7, B.10, B.23: the end of a reference chain, and the part of the referenced Track that the clip uses."""
    package, track_id = clip.get(0x1101), _int_item(clip, 0x1102, ">I", 4)
    if 0x1103 in clip and 0x1104 in clip:
        rep.error("B.23", "%s: a Source Clip with both Channel IDs and Mono Source Track IDs" % where)
    if package is None or track_id is None:
        return
    if package == bytes(32):
        if track_id:
            rep.error("B.10", "%s: SourceTrackID %d with a zero SourcePackageID, shall be 0" % (where, track_id))
        return
    if track_id == 0 and 0x1104 not in clip:
        rep.error("B.7", "%s: SourceTrackID 0 with a SourcePackageID that is not zero" % where)
    target = header.model.packages.get(package)
    source = next((v for v in header.model.tracks_of(target[1]) if _int_item(v.items, 0x4801, ">I", 4) == track_id), None) if target else None
    start, duration = _int_item(clip, 0x1201, ">q", 8), _int_item(clip, 0x0202, ">q", 8)
    if source is None or source.duration is None or source.duration < 0 or None in (start, duration, rate, source.rate) or duration < 0:
        return
    if _seconds(start, rate) < -_seconds(source.origin or 0, source.rate) or _seconds(start + duration, rate) > _seconds(source.duration, source.rate):
        rep.error("9.5.7", "%s: the Source Clip goes from %d to %d, outside the Track %d it references" % (where, start, start + duration, track_id))


def _check_timecode(rep, where, items, rate):
    """B.17: the Rounded Timecode Base is the nearest integer to the Edit Rate."""
    base, start = _int_item(items, 0x1502, ">H", 2), _int_item(items, 0x1501, ">q", 8)
    if base == 0 or (base is not None and rate is not None and base != int(rate + rate.__class__(1, 2))):
        rep.error("B.17", "%s: Rounded Timecode Base %d, the nearest integer to the Edit Rate is %s" % (
            where, base, int(rate + rate.__class__(1, 2)) if rate is not None else "not 0"))
    if start is not None and start < 0:
        rep.error("B.17", "%s: Start Timecode %d, shall not be negative" % (where, start))


def _check_container_data(rep, header):
    """9.4.3, 9.5.8, 11.5: Essence Container Data against the partitions."""
    entries = _container_data(header)
    for name, at in (("Package", 0), ("BodySID", 1), ("IndexSID", 2)):
        counts = collections.Counter(e[at] for e in entries if e[at])
        for value, count in counts.items():
            if count > 1:
                rep.error("9.4.3", "%s %s is in %d Essence Container Data sets" % (name, value.hex() if at == 0 else value, count))
    own = [p for p in header.partitions if p["status"] != GENERIC_STREAM_STATUS]
    bodies = {p["body_sid"] for p in own if p.get("has_essence")} - {0}
    indexes = {p["index_sid"] for p in own} - {0}
    linked_bodies, linked_indexes = {e[1] for e in entries}, {e[2] for e in entries}
    for sid in sorted(bodies - linked_bodies):
        rep.error("9.4.3", "BodySID %d has essence and no Essence Container Data set" % sid)
    for sid in sorted(indexes - linked_indexes):
        rep.error("11.5.3", "IndexSID %d has an Index Table and no Essence Container Data set" % sid)
    lengths = {uid: max([v.duration or 0 for v in header.model.tracks_of(header.model.packages[uid][1]) if v.role == "essence"], default=0)
               for uid, _, _ in entries if uid in header.model.packages}
    for uid, body, index in entries:
        if body and body not in bodies and lengths.get(uid):
            rep.error("9.4.3", "Essence Container Data: BodySID %d has no essence in the file" % body)
        if index and index not in indexes and lengths.get(uid):
            rep.error("11.5.1", "Essence Container Data: IndexSID %d has no Index Table in the file" % index)
    if is_generalized(header.op):
        for uid, package in _top_level(header).items():
            external = any(0x2F01 in items for _, items in _descriptors(header, package))
            if uid not in {e[0] for e in entries} and not external:
                rep.error("9.4.3", "Top-Level File Package %s has no Essence Container Data and no Locators" % uid.hex())


def _check_descriptive(rep, header):
    """9.8, B.32, D: Descriptive Metadata Frameworks, their schemes and the optional identifiers of the plug-ins."""
    schemes = batch_items(header.preface.get(0x3B0B, b""), 16) or []
    plug_ins = collections.Counter()
    placed = {}  # Instance UID of a DM Segment or DM Source Clip -> Track IDs of its Package
    for kind, package in header.sets:
        if kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            views = header.model.tracks_of(package)
            for view in views:
                for _, items in view.comps:
                    placed[items.get(0x3C0A)] = {v.items.get(0x4801) for v in views}
    for kind, items in header.sets:
        if kind not in (KIND_DM_SEGMENT, KIND_DM_SOURCE_CLIP):
            continue
        for track in batch_items(items.get(0x6102 if kind == KIND_DM_SEGMENT else 0x6103, b""), 4) or []:
            if items.get(0x3C0A) in placed and track not in placed[items[0x3C0A]]:
                rep.error("B.32" if kind == KIND_DM_SEGMENT else "B.33", "%s: Track ID %d is not a Track of its Package" % (
                    SET_NAMES[kind], int.from_bytes(track, "big")))
        framework = header.by_uid.get(items.get(0x6101)) if kind == KIND_DM_SEGMENT else None
        if framework is None:
            continue
        if framework[0] in SET_NAMES:
            rep.error("9.8.5", "DM Segment: DM Framework references a %s" % header.name(*framework))
            continue
        key = header.keys.get(items[0x6101], b"")
        if not schemes:
            rep.error("A.2", "the file has Descriptive Metadata and Preface DM Schemes is empty")
        elif key[8:12] == b"\x0d\x01\x04\x01" and not any(s[8:13] == key[8:13] for s in schemes):
            # 9.8.2 and 9.8.3: byte 13 is the scheme, in the label and in the keys of its sets
            rep.error("A.2", "Preface DM Schemes lacks the label of the scheme of set %s" % key.hex())
        plug_in, scheme = header.item(items, UL_DM_PLUG_IN), header.item(items, UL_DM_SCHEME)
        if scheme is not None and scheme not in schemes:
            rep.error("9.8.6", "DM Segment: Descriptive Metadata Scheme %s is not in Preface DM Schemes" % scheme.hex())
        if plug_in is None:
            continue
        plug_ins[plug_in] += 1
        if scheme is None:
            rep.error("9.8.6", "DM Segment with a Descriptive Metadata Plug-In ID and no Descriptive Metadata Scheme")
        if header.item(framework[1], UL_LINKED_FRAMEWORK) != plug_in:
            rep.error("9.8.6", "DM Framework: Linked Descriptive Framework Plug-In ID is not the Descriptive Metadata Plug-In ID of its DM Segment")
        if any(header.item(child, UL_LINKED_OBJECT) != plug_in for _, child in header.below(framework[1]).values()):
            rep.error("9.8.6", "DM Object: Linked Descriptive Object Plug-In ID is not the Descriptive Metadata Plug-In ID of its DM Segment")
    for plug_in, count in plug_ins.items():
        if count > 1:
            rep.error("9.8.6", "Descriptive Metadata Plug-In ID %s is in %d DM Segments" % (plug_in.hex(), count))


def _check_application(rep, header):
    """9.7.4, A.1, C: Application Plug-In Objects and Application Referenced Objects."""
    schemes = batch_items(header.item(header.preface, UL_APPLICATION_SCHEMES) or b"", 16) or []
    for kind, items in header.sets:
        plug_ins = header.item(items, UL_APPLICATION_PLUG_INS)
        if plug_ins is not None and not batch_refs(plug_ins):
            rep.error("A.1", "%s: the Application Plug-In Batch is empty, shall not be encoded" % header.name(kind, items))
        for ref in batch_refs(plug_ins or b"") or []:
            if ref in header.by_uid and header.by_uid[ref][0] != KIND_APPLICATION_PLUG_IN:
                rep.error("A.1", "%s: the Application Plug-In Batch references a %s" % (header.name(kind, items), header.name(*header.by_uid[ref])))
        if kind == KIND_APPLICATION_REFERENCED:
            if header.item(items, UL_LINKED_APPLICATION) is None:
                rep.error("C.3", "Application Referenced Object lacks required Linked Application Plug-In Instance ID")
            if 0x0101 not in items:
                rep.error("9.7.4", "Application Referenced Object lacks the Object Class")
        if kind != KIND_APPLICATION_PLUG_IN:
            continue
        instance, scheme = header.item(items, UL_APPLICATION_INSTANCE), header.item(items, UL_APPLICATION_SCHEME)
        if instance is None or scheme is None:
            rep.error("C.2", "Application Plug-In lacks its required Instance ID or Application Scheme")
        if scheme is not None and scheme not in schemes:
            rep.error("9.7.4", "Preface Application Schemes lacks %s, the scheme of an Application Plug-In" % scheme.hex())
        for child_kind, child in header.below(items).values():
            if child_kind != KIND_APPLICATION_REFERENCED:
                rep.error("9.7.4", "Application Plug-In references a %s, shall be an Application Referenced Object" % header.name(child_kind, child))
            elif header.item(child, UL_LINKED_APPLICATION) not in (None, instance):
                rep.error("9.7.4", "Application Referenced Object: its Linked Application Plug-In Instance ID is not the one of the Plug-In that references it")
