#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_imf.py (ST 2067-5 and ST 2067-2 clause 5, IMF Track Files).

What the checker reads from a valid Audio Track File and a valid Image Track File is copied, broken in memory one rule at a
time and checked again. The unbroken input must not raise the clause. Usage: smpte_imf_unit.py CHECKER_DIR AUDIO_SAMPLE IMAGE_SAMPLE
"""

import copy
import struct
import sys

checker_dir, audio_sample, image_sample = sys.argv[1:4]
sys.path.insert(0, checker_dir)
import mxf_imf as m  # noqa: E402
import mxf_klv as k  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
from mxf_mca import _ul, _ul_key  # noqa: E402

failures = []
count = 0
NAMES = ("partitions", "sets", "tags", "klvs", "containers", "headers", "segments", "triplets", "run_in", "rip", "adm")


def capture(path):
    seen = []
    original = c.check_imf
    c.check_imf = lambda rep, *args: seen.append(args)
    c.check(path, imf=True)
    c.check_imf = original
    return seen[0]


AUDIO, IMAGE = capture(audio_sample), capture(image_sample)


class State:
    """The arguments of check_imf, and short ways to its parts."""

    def __init__(self, args):
        self.__dict__.update(zip(NAMES, copy.deepcopy(args)))

    def of(self, kind, n=0):
        return [items for key, items in self.sets if key == kind][n]

    def by_uid(self, uid):
        return next(items for _, items in self.sets if items.get(0x3C0A) == uid)

    @property
    def header(self):
        return self.headers[min(self.headers)]

    @property
    def packages(self):
        return self.containers[min(self.headers)]

    @property
    def descriptor(self):
        return self.header.descriptor[1]

    def tag(self, ul):
        return self.tags.setdefault(_ul_key(ul), 0x9000 + len(self.tags))

    def put(self, items, ul, value):
        items[self.tag(ul)] = value

    def become(self, kind):
        """The Essence Descriptor is of another kind."""
        items = self.descriptor
        self.header.descriptor = (kind, items)
        self.sets[:] = [(kind if i is items else key, i) for key, i in self.sets]

    def add_copy(self, kind):
        new = {**self.of(kind), 0x3C0A: bytes([0xD0, len(self.sets) & 0xFF]) * 8}
        self.sets.append((kind, new))
        return new

    def spacing(self, seconds):
        """Frame-wrapped essence at 1 frame per second, in partitions of these durations with an index partition after each."""
        self.header.tracks[:] = [view._replace(rate=1) for view in self.header.tracks]
        self.packages[:] = [self.packages[0]._replace(start=n) for n in range(sum(seconds))]
        body, index = [p for p in self.partitions if p["kind"] == 3][:2]
        segment = self.segments[0][1]
        header, footer = self.partitions[0], self.partitions[-1]
        self.partitions, self.segments = [header], []
        for n, length in enumerate(seconds):
            self.partitions += [dict(body, body_offset=sum(seconds[:n])), dict(index)]
            self.segments.append((2 * n + 2, dict(segment, start=sum(seconds[:n]), duration=length)))
        self.partitions.append(footer)

    def run(self):
        rep = k.Report()
        m.check_imf(rep, *(getattr(self, name) for name in NAMES))
        return rep


def expect(rep, name, clause, text, present):
    global count
    count += 1
    if any(i[1] == clause and text in i[2] for i in rep.items) != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(args, name, change, clause, text, before=None):
    """before: a valid change of the sample. change: what breaks it."""
    st = State(args)
    if before is not None:
        before(st)
    expect(st.run(), name + " (valid)", clause, text, False)
    st = State(args)
    if before is not None:
        before(st)
    change(st)
    expect(st.run(), name, clause, text, True)


def clean(args, name, change=None):
    global count
    count += 1
    st = State(args)
    if change is not None:
        change(st)
    raised = [i[1:] for i in st.run().items if i[0] == "ERROR"]
    if raised:
        failures.append("%s: errors on valid input: %s" % (name, raised[:4]))


def attr(name, value):
    return lambda st: setattr(st, name, value)


def descriptor(tag, value):
    return lambda st: st.descriptor.update({tag: value})


def put(ul, value):
    return lambda st: st.put(st.descriptor, ul, value)


def u32(value):
    return struct.pack(">I", value)


def rational(num, den=1):
    return struct.pack(">ii", num, den)


def utf16(text):
    return text.encode("utf-16-be")


def batch(uids):
    return struct.pack(">II", len(uids), 16) + b"".join(uids)


def refs(raw):
    return [raw[i : i + 16] for i in range(8, len(raw), 16)]


clean(AUDIO, "audio sample")
clean(IMAGE, "image sample")

# --- ST 2067-5 5.1.2 to 5.1.8, 5.2.2, 5.2.3: the Essence Container and its wrapping
D10_LABEL = _ul("060e2b34.04010101.0d010301.02010101")
VBI_LABEL = _ul("060e2b34.04010109.0d010301.020d0000")


def labels(*ecs):
    def f(st):
        for p in st.partitions:
            p["ecs"] = list(ecs)
    return f


def elements(change):
    def f(st):
        st.packages[:] = [p._replace(elements=change(list(p.elements))) for p in st.packages]
    return f


def keyed(element, at, value):
    """The element with one byte of its key changed."""
    return element._replace(key=element.key[:at] + bytes([value]) + element.key[at + 1 :])


def wrapped(*kinds):
    return lambda st: setattr(st.header, "wrappings", set(kinds))


case(IMAGE, "two container labels", labels(D10_LABEL, D10_LABEL[:14] + b"\x02\x01"), "2067-5:5.2.2", "2 Essence Container labels")
case(IMAGE, "container label", labels(D10_LABEL[:8] + b"\x0e" + D10_LABEL[9:]), "2067-5:5.1.2", "is not of the MXF Generic Container")
case(IMAGE, "two containers", lambda st: st.headers.update({99: st.header}), "2067-5:5.1.4", "2 Essence Containers")
case(IMAGE, "picture and sound", elements(lambda e: e + [keyed(e[0], 12, 0x16)]), "2067-5:5.1.3", "elements of 2 essence types")
case(IMAGE, "System Item", elements(lambda e: [keyed(e[0], 12, 0x14)] + e), "2067-5:5.2.3", "has System Items")
case(IMAGE, "clip-wrapped picture", wrapped(m.CLIP), "2067-5:5.1.7", "clip-wrapped, shall be frame-wrapped")
case(AUDIO, "frame-wrapped sound", wrapped(m.FRAME), "2067-5:5.1.8", "frame-wrapped, shall be clip-wrapped")
st = State(IMAGE)
wrapped(m.FRAME, m.CLIP)(st)
count += 1
if "the wrapping" not in st.run().unread.get("ST 2067-5", ""):
    failures.append("an unknown wrapping is not said to be unread")


# --- 5.1.1, 5.1.5, 5.2.1, 5.2.5, 5.3: partitions
def one_body(st):
    n = st.segments[0][0]
    st.partitions[n] = dict(st.partitions[n], kind=4)


def pattern(at, value):
    def f(st):
        op = bytearray(st.partitions[0]["op"])
        op[at] = value
        st.partitions[0]["op"] = bytes(op)
    return f


case(IMAGE, "metadata and index in a partition", lambda st: st.segments.append((0, st.segments[0][1])), "2067-5:5.1.5",
     "has Header Metadata and index tables")
case(AUDIO, "one body partition", one_body, "2067-5:5.1.5", "clip-wrapped file with 1 body partitions, 1 with essence and 0 with an index table")
case(IMAGE, "Run-In", attr("run_in", 8), "2067-5:5.3", "Run-In of 8 bytes")
case(IMAGE, "open header", lambda st: st.partitions[0].update(status=1), "2067-5:5.1.1", "neither the header nor the footer")
case(IMAGE, "no footer", lambda st: st.partitions.pop(), "2067-5:5.3", "no footer partition")
case(IMAGE, "open footer", lambda st: st.partitions[-1].update(hm=st.partitions[0]["hm"], status=2), "2067-5:5.3",
     "the footer partition has Header Metadata")
case(IMAGE, "no RIP", attr("rip", False), "2067-5:5.1.5", "no Random Index Pack")
case(IMAGE, "KAG", lambda st: st.partitions[1].update(kag=512), "2067-5:5.2.5", "KAG size 512")
case(IMAGE, "OP2a", pattern(12, 2), "2067-5:5.2.1", "is not OP1a")
case(IMAGE, "several tracks", pattern(14, 9), "2067-5:5.2.1", "qualifiers 09h")
case(IMAGE, "no space in the header", lambda st: setattr(st, "klvs", [(q[0], bytes(16), *q[2:]) if k.is_fill(q[1]) else q for q in st.klvs]),
     "2067-5:5.1.1", "the largest KLV Fill")


# --- 5.1.1, 5.1.8 and ST 2067-2 5.1.4: index tables
def index_first(st):
    st.partitions[1], st.partitions[2] = st.partitions[2], st.partitions[1]
    st.segments[:] = [(1, s) for _, s in st.segments]


def calculated(st):
    st.segments[0][1]["eubc"] = 100


case(IMAGE, "no index", lambda st: st.segments.clear(), "2067-5:5.1.1", "no Index Table Segment")
case(AUDIO, "short index", lambda st: st.segments[0][1].update(duration=1), "2067-5:5.1.1", "do not index all the")
case(AUDIO, "index entries of PCM", lambda st: st.segments[0][1].update(eubc=0), "2067-5:5.1.8", "shall be a calculated one")
case(IMAGE, "index before the essence", index_first, "2067-2:5.1.4", "the first one at")
case(IMAGE, "calculated index before the essence", index_first, "2067-2:5.1.4", "comes before the essence", before=calculated)
st = State(IMAGE)
st.containers.clear()
expect(st.run(), "no essence", "2067-5:5.1.1", "no Index Table Segment", False)
st = State(AUDIO)
st.become(m.KIND_IAB_DESCRIPTOR)
st.segments.clear()
expect(st.run(), "the IAB rules have the index tables", "2067-5:5.1.1", "no Index Table Segment", False)


# --- ST 2067-2 5.1.3 and ST 2067-5 5.1.5: 60 s partitions
def spacing(*seconds):
    return lambda st: st.spacing(seconds)


for seconds in ((60, 60, 12), (54, 54, 1), (66, 66, 66), (66,)):
    st = State(IMAGE)
    st.spacing(seconds)
    rep = st.run()
    expect(rep, "partitions of %s s" % (seconds,), "2067-2:5.1.3", "", False)
    expect(rep, "partitions of %s s" % (seconds,), "2067-5:5.1.5", "", False)
VALID = spacing(60, 60, 60)
case(IMAGE, "one long partition", spacing(67), "2067-2:5.1.3", "67.0 s of essence in one partition", before=VALID)
case(IMAGE, "short partition", spacing(60, 53, 60), "2067-2:5.1.3", "has 53.00 s of essence", before=VALID)
case(IMAGE, "long partition", spacing(67, 60), "2067-2:5.1.3", "has 67.00 s of essence", before=VALID)
case(IMAGE, "long last partition", spacing(60, 67), "2067-2:5.1.3", "the last essence partition has 67.00 s", before=VALID)
case(IMAGE, "variation", spacing(60, 61, 60), "2067-5:5.1.5", "goes from 60.00 to 61.00 s", before=VALID)

# --- 5.1.1, 5.1.3, 5.3: Header Metadata
MATERIAL, SOURCE, CONTAINER_DATA = k.KIND_MATERIAL_PACKAGE, k.KIND_SOURCE_PACKAGE, m.KIND_ESSENCE_CONTAINER_DATA


def second_file_package(st):
    """The Material Package has a second Source Clip, of another File Package of the file."""
    sequence = st.by_uid(st.by_uid(refs(st.of(MATERIAL)[0x4403])[0])[0x4803])
    clip = st.by_uid(refs(sequence[0x1001])[0])
    st.sets.append((k.KIND_SOURCE_CLIP, {**clip, 0x3C0A: b"\xE0" * 16, 0x1101: b"\xE1" * 32}))
    sequence[0x1001] = batch([clip[0x3C0A], b"\xE0" * 16])
    st.add_copy(SOURCE)[0x4401] = b"\xE1" * 32


def crypto_track(st):
    uid = [bytes([0xE8 + n]) * 16 for n in range(4)]
    st.sets += [(k.KIND_STATIC_TRACK, {0x3C0A: uid[0], 0x4803: uid[1]}), (k.KIND_SEQUENCE, {0x3C0A: uid[1], 0x1001: batch([uid[2]])}),
                (0x41, {0x3C0A: uid[2], 0x6101: uid[3]}), (k.KIND_CRYPTO_FRAMEWORK, {0x3C0A: uid[3]})]


case(IMAGE, "two Material Packages", lambda st: st.add_copy(MATERIAL), "2067-5:5.3", "2 Material Packages")
case(IMAGE, "two Essence Container Data", lambda st: st.add_copy(CONTAINER_DATA), "2067-5:5.3", "2 Essence Container Data sets")
case(IMAGE, "no IndexSID", lambda st: st.of(CONTAINER_DATA).pop(0x3F06), "2067-5:5.3", "and IndexSID None")
case(IMAGE, "Material Package tracks", lambda st: st.of(MATERIAL).update({0x4403: batch(refs(st.of(MATERIAL)[0x4403]) * 2)}),
     "2067-5:5.3", "the Material Package has 2 essence tracks")
case(IMAGE, "no Primary Package", lambda st: st.of(0x2F).pop(0x3B08), "2067-5:5.1.1", "the Primary Package of the Preface is absent")
case(IMAGE, "Primary Package", lambda st: st.of(0x2F).update({0x3B08: st.of(MATERIAL)[0x3C0A]}), "2067-5:5.1.1", "is another package")
case(IMAGE, "two File Packages", second_file_package, "2067-5:5.3", "the Material Package refers to 2 File Packages")
case(IMAGE, "two tracks", lambda st: st.header.tracks.append(st.header.tracks[0]), "2067-5:5.1.3", "has 2 essence tracks")
case(IMAGE, "Static Track", lambda st: st.sets.append((k.KIND_STATIC_TRACK, {0x3C0A: b"\xEE" * 16})), "2067-5:5.3", "1 Static Tracks", before=crypto_track)

case(IMAGE, "Text Locator", lambda st: st.sets.append((m.KIND_TEXT_LOCATOR, {})), "2067-5:5.3", "a Text Locator is present")


def generations(st):
    for _, items in st.sets:
        items[0x0102] = bytes(16)


case(IMAGE, "Generation UID", lambda st: st.of(MATERIAL).pop(0x0102), "2067-5:5.3.1", "1 sets have no Generation UID", before=generations)


# --- 5.3 Table 9: Essence Descriptors
def mpeg(st):
    st.become(m.KIND_MPEG_VIDEO)
    st.descriptor[0x3201] = _ul("060e2b34.04010103.04010202.01030300")
    for tag in m.MPEG_STATIC_ITEMS:
        st.descriptor.setdefault(tag, bytes(4))
    for ul in m.MPEG_DYNAMIC_ITEMS:
        st.put(st.descriptor, ul, b"\1")


def vbi(st):
    st.become(m.KIND_VBI)
    st.descriptor[0x3004] = VBI_LABEL


case(IMAGE, "Multiple Descriptor", lambda st: st.become(m.KIND_MULTIPLE), "2067-5:5.3", "has a Multiple Descriptor")
case(IMAGE, "MPEG Items", lambda st: st.descriptor.pop(0x320E), "2067-5:5.3", "MPEG Video Descriptor without Aspect Ratio", before=mpeg)
case(IMAGE, "MPEG Bit Rate", lambda st: st.descriptor.pop(st.tag(_ul("060e2b34.01010105.04010602.010b0000"))), "2067-5:5.3",
     "MPEG Video Descriptor without Bit Rate", before=mpeg)
st = State(IMAGE)
st.become(m.KIND_MPEG_VIDEO)
st.descriptor[0x3201] = _ul("060e2b34.0401010a.04010202.01323004")
expect(st.run(), "AVC with an MPEG Video Descriptor", "2067-5:5.3", "MPEG Video Descriptor without", False)
case(AUDIO, "PCM with a Generic Sound Descriptor", lambda st: st.become(m.KIND_GENERIC_SOUND), "2067-5:5.3", "PCM audio with a Generic Sound")
case(IMAGE, "VBI essence", lambda st: st.become(m.KIND_MPEG_VIDEO), "2067-5:5.3", "VBI essence without a VBI Data Descriptor", before=vbi)
case(IMAGE, "ANC essence", descriptor(0x3004, VBI_LABEL[:13] + b"\x0e" + VBI_LABEL[14:]), "2067-5:5.3", "ANC essence without an ANC Data Descriptor", before=vbi)
st = State(IMAGE)
st.become(m.KIND_MULTIPLE)
st.sets += [(m.KIND_VBI, {0x3C0A: b"\xD1" * 16}), (m.KIND_ANC, {0x3C0A: b"\xD2" * 16})]
expect(st.run(), "Multiple Descriptor for VBI and ANC", "2067-5:5.3", "has a Multiple Descriptor", False)
case(IMAGE, "Sample Rate of the picture", descriptor(0x3001, rational(24)), "2067-5:5.3", "the content packages have the rate 24")
case(AUDIO, "Track Edit Rate of the sound", lambda st: st.header.tracks.__setitem__(0, st.header.tracks[0]._replace(rate=25)), "2067-5:5.3",
     "Track Edit Rate 25 of clip-wrapped audio")


# --- ST 2067-2 5.1.5, 5.1.7, 5.1.8: the Package UID, the Origin and Fillers
def file_track(st):
    uid = st.of(CONTAINER_DATA)[0x2701]
    package = next(i for key, i in st.sets if key == SOURCE and i[0x4401] == uid)
    return st.by_uid(refs(package[0x4403])[0])


def filler(st):
    clip = refs(st.by_uid(file_track(st)[0x4803])[0x1001])[0]
    st.sets[:] = [(k.KIND_FILLER if i.get(0x3C0A) == clip else key, i) for key, i in st.sets]


def package_uid(value):
    return lambda st: st.of(CONTAINER_DATA).update({0x2701: value})


case(IMAGE, "Package UID", package_uid(b"\6" + bytes(31)), "2067-2:5.1.5", "Package UID starts with 06")
st = State(IMAGE)
package_uid(bytes(31) + b"\1")(st)
expect(st.run(), "Package UID of the test mode", "2067-2:5.1.5", "Package UID starts with", False)
case(IMAGE, "Origin", lambda st: file_track(st).update({0x4B02: struct.pack(">q", 5)}), "2067-2:5.1.7", "has Origin 5")
case(IMAGE, "Filler", filler, "2067-2:5.1.8", "has a Filler")

# --- ST 2067-2 Annexes F and G
AREA = m.ACTIVE_AREA
clean(IMAGE, "Alternative Center Cuts", put(m.UL_CENTER_CUTS, batch([bytes(16)])))
case(IMAGE, "Alternative Center Cuts", put(m.UL_CENTER_CUTS, b"\0"), "2067-2:F", "is not a Batch of ULs")
case(IMAGE, "Active Width length", put(AREA["Width"], b"\0"), "2067-2:G", "does not have 4 bytes")
case(IMAGE, "Active Width", put(AREA["Width"], u32(100000)), "2067-2:G", "Active Width 100000 with Active X Offset 0", before=put(AREA["Width"], u32(1)))
case(IMAGE, "Active Y Offset", put(AREA["Y Offset"], u32(1)), "2067-2:G", "with Active Y Offset 1", before=put(AREA["Y Offset"], u32(0)))


# --- ST 2067-2 5.2.4: integrity check
def integrity(st, **changes):
    items = {0x3C0A: b"\xEF" * 16}
    for name, value in {"cipher": bytes(16), "mic": m.MIC_HMAC_SHA1, "key_id": m.INTEGRITY_KEY_ID, **changes}.items():
        st.put(items, m.CONTEXT_ITEM_ULS[name], value)
    st.sets.append((k.KIND_CRYPTO_CONTEXT, items))
    st.triplets = [(1, {"mic": b"\1", "plaintext_offset": 10, "source_length": 10})]


clean(IMAGE, "integrity check", integrity)
for field, name in (("cipher", "Cipher Algorithm"), ("mic", "MIC Algorithm"), ("key_id", "Cryptographic Key ID")):
    case(IMAGE, name, lambda st, field=field: integrity(st, **{field: b"\7" * 16}), "2067-2:5.2.4", "%s 0707" % name)
case(IMAGE, "Triplet without MIC", lambda st: st.triplets[0][1].update(mic=None), "2067-2:5.2.4", "1 Triplets have no MIC", before=integrity)
case(IMAGE, "Plaintext Offset", lambda st: st.triplets[0][1].update(plaintext_offset=0), "2067-2:5.2.4", "is not its Source Length", before=integrity)


# --- ST 2067-2 5.4 and Annex H: timed text
def timed_text(st):
    st.become(m.KIND_TIMED_TEXT)
    st.put(st.descriptor, m.UL_LANGUAGE_TAG_LIST, utf16("en,ca-ES"))


case(IMAGE, "Data Essence Coding", descriptor(0x3E01, bytes(16)), "2067-2:5.4.1", "Data Essence Coding", before=timed_text)
case(IMAGE, "Language Tag List", put(m.UL_LANGUAGE_TAG_LIST, utf16("en, *")), "2067-2:H", "is not a list of language tags", before=timed_text)


# --- ST 2067-2 5.3: audio
def references(st):
    st.put(st.descriptor, m.UL_REFERENCE_AUDIO_LEVEL, b"\0")
    st.put(st.descriptor, m.UL_REFERENCE_IMAGE_EDIT_RATE, rational(25))


case(AUDIO, "sampling rate", descriptor(0x3D03, rational(44100)), "2067-2:5.3.2.2", "audio sampling rate 44100")
case(AUDIO, "bits", descriptor(0x3D01, u32(16)), "2067-2:5.3.2.3", "16 bits per sample")
case(AUDIO, "compressed sound", descriptor(0x3D06, _ul("060e2b34.04010101.04020202.03010100")), "2067-2:5.3.2.1", "is not of uncompressed audio")
case(AUDIO, "AES3 descriptor", lambda st: st.become(m.KIND_AES3), "2067-2:5.3.3", "is not a Wave Clip-Wrapped Element")
case(AUDIO, "Wave Frame-Wrapped Element", elements(lambda e: [keyed(e[0], 14, 1)]), "2067-2:5.3.3", "is not a Wave Clip-Wrapped Element")
case(AUDIO, "Block Align", descriptor(0x3D0A, struct.pack(">H", 24)), "2067-2:5.3.3", "Block Align 24 for 6 channels")
case(AUDIO, "Sample Rate", descriptor(0x3001, rational(25)), "2067-2:5.3.4.1", "Sample Rate 25")
case(AUDIO, "Reference Image Edit Rate", lambda st: st.descriptor.pop(st.tag(m.UL_REFERENCE_IMAGE_EDIT_RATE)), "2067-2:5.3.5",
     "no Reference Image Edit Rate", before=references)
case(AUDIO, "Reference Audio Alignment Level", lambda st: st.descriptor.pop(st.tag(m.UL_REFERENCE_AUDIO_LEVEL)), "2067-2:5.3.5",
     "no Reference Audio Alignment Level", before=references)
case(AUDIO, "Reference Audio Alignment Level length", put(m.UL_REFERENCE_AUDIO_LEVEL, b"\0\0"), "2067-2:E", "Level has 2 bytes, shall have 1", before=references)
case(AUDIO, "Channel Assignment", lambda st: st.descriptor.pop(0x3D32), "2067-2:5.3.4.2", "Channel Assignment absent")
case(AUDIO, "Channel Assignment value", descriptor(0x3D32, _ul("060e2b34.0401010d.04020210.03010100")), "2067-2:5.3.4.2", "Channel Assignment 060e")

# --- ST 2067-2 5.3.6: labels
CHANNEL, GROUP, GROUPS = m.KIND_AUDIO_CHANNEL, m.KIND_SOUNDFIELD_GROUP, m.KIND_GROUP_OF_SOUNDFIELD_GROUPS
LABEL = "060e2b34.0401010d.0302%02x20.%02x%02x0000"


def drop(ul, kind):
    return lambda st: st.of(kind).pop(st.tag(ul))


def channel_id(value):
    return lambda st: st.put(st.of(CHANNEL, 2), m.UL_CHANNEL_ID, u32(value))


def group_of_groups(st):
    st.sets.append((GROUPS, {**st.of(GROUP), 0x3C0A: b"\xEC" * 16}))


def label(kind, number, last, symbol, name, source=0):
    def f(st):
        for ul, value in ((m.UL_DICTIONARY_ID, _ul(LABEL % (number, last, source))), (m.UL_TAG_SYMBOL, utf16(symbol)), (m.UL_TAG_NAME, utf16(name))):
            st.put(st.of(kind), ul, value)
    return f


case(AUDIO, "two labels of a channel", channel_id(1), "2067-2:5.3.6.2", "channel 1 has 2 AudioChannelLabel")
case(AUDIO, "a broken channel count", descriptor(0x3D07, u32(0xFFFFFFFF)), "2067-2:5.3.6.2", "channel 7 has 0 AudioChannelLabelSubDescriptors")
case(AUDIO, "label of channel 9", channel_id(9), "2067-2:5.3.6.2", "is for channel 9, the file has 6")
case(AUDIO, "no Soundfield Group", lambda st: st.sets.remove((GROUP, st.of(GROUP))), "2067-2:5.3.6.3", "0 SoundfieldGroupLabelSubDescriptors")
case(AUDIO, "Soundfield Group link", drop(m.UL_SOUNDFIELD_GROUP_LINK, CHANNEL), "2067-2:5.3.6.3", "does not refer to the SoundfieldGroup")
case(AUDIO, "two groups of groups", group_of_groups, "2067-2:5.3.6.4", "2 GroupOfSoundfieldGroups", before=group_of_groups)
case(AUDIO, "channel label without a name", drop(m.UL_TAG_NAME, CHANNEL), "2067-2:5.3.6.5", "MCA Tag Name shall be present")
case(AUDIO, "group label without a title", drop(m.UL_TITLE, GROUP), "2067-2:5.3.6.5", "MCA Title shall be present")
for kind, number, last, symbol, name, source in (
        (CHANNEL, 1, 0x01, "chM1", "Mono One", 0), (CHANNEL, 1, 0x08, "chNSC005", "Numbered Source Channel 005", 5),
        (GROUP, 2, 0x01, "sgST", "Standard Stereo", 0)):
    right = label(kind, number, last, symbol, name, source)
    clean(AUDIO, "label " + symbol, right)
    case(AUDIO, "symbol of " + symbol, label(kind, number, last, "x", name, source), "2067-2:5.3.6.6", "MCA Tag Symbol 'x'", before=right)
    case(AUDIO, "name of " + symbol, label(kind, number, last, symbol, "x", source), "2067-2:5.3.6.6", "MCA Tag Name 'x'", before=right)
    case(AUDIO, "unknown label", label(kind, number, 0x7E, symbol, name), "2067-2:5.3.6.6", "is not a label of ST 2067-8", before=right)
st = State(AUDIO)
st.adm = True
st.sets = [(key, items) for key, items in st.sets if key not in (CHANNEL, GROUP)]
expect(st.run(), "ADM Audio Track File", "2067-2:5.3.6.2", "", False)

if failures:
    print("\n".join(failures))
    print("%d of %d IMF cases failed" % (len(failures), count))
    sys.exit(1)
print("%d IMF cases passed" % count)
