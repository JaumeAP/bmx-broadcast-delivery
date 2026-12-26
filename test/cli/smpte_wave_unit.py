# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_wave.py, mxf_wave_chunks.py and mxf_st337.py: AES3 and Broadcast Wave sound in the Generic
Container (ST 382), with KLV Packets and Header Metadata sets built by hand. The valid variant of each case must not raise the
clause.
Usage: smpte_wave_unit.py CHECKER_DIR
"""

import struct
import sys
from types import SimpleNamespace

sys.path.insert(0, sys.argv[1])
import mxf_wave as w  # noqa: E402
from mxf_container import essence_containers  # noqa: E402
from mxf_essence import track_descriptors  # noqa: E402
from mxf_klv import Report, iter_klv  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402
from mxf_packages import content_packages  # noqa: E402

failures = []
count = 0
LINKED_TIMECODE, STREAM_NUMBER = 0x8001, 0x8002
UL_TAGS = {_ul_key(w.UL_LINKED_TIMECODE): LINKED_TIMECODE, _ul_key(w.UL_STREAM_NUMBER): STREAM_NUMBER}
PICTURE = bytes.fromhex("060e2b34010201010d01030115010500")
FILE_UMID, MATERIAL_UMID, PHYSICAL_UMID = bytes([1] * 32), bytes([2] * 32), bytes([3] * 32)
AES3, WAVE = 0x47, 0x48


def u16(n):
    return struct.pack(">H", n)


def u32(n):
    return struct.pack(">I", n)


def u64(n):
    return struct.pack(">Q", n)


def rational(num, den=1):
    return struct.pack(">ii", num, den)


def uid(n):
    return bytes([n] * 16)


def batch(*refs, size=16):
    return struct.pack(">II", len(refs), size) + b"".join(refs)


def label(content, byte16=0):
    return bytes.fromhex("060e2b34040101010d010301 0206") + bytes([content, byte16])


def klv(key, value, field=4):
    return key + bytes([0x7F + field]) + len(value).to_bytes(field - 1, "big") + value


def sound_key(content, count=1, number=0):
    return bytes.fromhex("060e2b34010201010d01030116") + bytes([count, content, number])


class File:
    """A frame-wrapped file: five elements of 1920 samples, 48 kHz, 24 bits, one channel, Edit Rate 25. The cases change it."""

    def __init__(self, kind=WAVE, content=None):
        content = content or (1 if kind == WAVE else 3)
        self.content, self.field = content, 4
        self.elements = [bytes(5760)] * 5
        self.labels = [label(content)]
        self.before = b""  # another element in each Content Package
        self.sound = {0x3C0A: uid(10), 0x3004: label(content), 0x3001: rational(48000), 0x3D03: rational(48000), 0x3D07: u32(1),
                      0x3D01: u32(24), 0x3D0A: u16(3), 0x3D09: u32(144000), 0x3D02: b"\x01"}
        self.kind = kind
        self.track = {0x3C0A: uid(20), 0x4801: u32(2), 0x4804: sound_key(content)[12:], 0x4803: uid(21), 0x4B01: rational(25), 0x4B02: struct.pack(">q", 0)}
        self.duration = 5
        self.timecodes = []
        self.channel_ids = None
        self.extra = []
        self.more = []  # other descriptors of the File Package
        self.length_field = 20

    def bits(self, bits, channels=1):
        size = (bits + 7) // 8 * channels
        self.sound.update({0x3D01: u32(bits), 0x3D07: u32(channels), 0x3D0A: u16(size), 0x3D09: u32(48000 * size)})

    def sets(self):
        tracks = [self.track[0x3C0A]] + [uid(30 + 3 * n) for n in range(len(self.timecodes))]
        top = self.sound[0x3C0A]
        out = [(self.kind, self.sound)] + self.more
        if self.more:
            top = uid(9)
            out.append((0x44, {0x3C0A: top, 0x3F01: batch(*(items[0x3C0A] for _, items in [(0, self.sound)] + self.more))}))
        out += [(0x23, {0x3F07: u32(1), 0x2701: FILE_UMID, 0x3C0A: uid(1)}),
                (0x37, {0x4401: FILE_UMID, 0x3C0A: uid(2), 0x4701: top, 0x4403: batch(*tracks)}),
                (0x3B, self.track), (0x0F, {0x3C0A: uid(21), 0x0202: struct.pack(">q", self.duration), 0x1001: batch(uid(22))}),
                (0x11, {0x3C0A: uid(22)})]
        for n, track_id in enumerate(self.timecodes):
            out += [(0x3B, {0x3C0A: uid(30 + 3 * n), 0x4801: u32(track_id), 0x4803: uid(31 + 3 * n), 0x4B01: rational(25)}),
                    (0x0F, {0x3C0A: uid(31 + 3 * n), 0x1001: batch(uid(32 + 3 * n))}), (0x14, {0x3C0A: uid(32 + 3 * n)})]
        clip = {0x3C0A: uid(52), 0x1101: FILE_UMID, 0x1102: u32(2)}
        if self.channel_ids is not None:
            clip[0x1103] = self.channel_ids
        out += [(0x36, {0x4401: MATERIAL_UMID, 0x3C0A: uid(3), 0x4403: batch(uid(50))}), (0x3B, {0x3C0A: uid(50), 0x4801: u32(9), 0x4803: uid(51)}),
                (0x0F, {0x3C0A: uid(51), 0x1001: batch(uid(52))}), (0x11, clip)]
        return out + self.extra

    def physical(self, items=(), chunks=(), file_package=False):
        """A Source Package with a Wave Audio Physical Descriptor and Unknown Chunk Sets."""
        descriptor = {0x3C0A: uid(60), **dict(items)}
        if chunks:
            descriptor.setdefault(0x3D33, batch(*(uid(70 + n) for n in range(len(chunks)))))
        self.extra = [(0x37, {0x4401: PHYSICAL_UMID, 0x3C0A: uid(4), 0x4701: uid(60)}), (0x50, descriptor)]
        if file_package:
            self.extra.append((0x23, {0x3F07: u32(2), 0x2701: PHYSICAL_UMID, 0x3C0A: uid(5)}))
        self.extra += [(0x4F, {0x3C0A: uid(70 + n), **chunk}) for n, chunk in enumerate(chunks)]

    def check(self, rep):
        essence = b"".join(self.before + klv(sound_key(self.content), e, self.field) for e in self.elements)
        klvs = [(0, bytes(16), 0, 0)] + list(iter_klv(essence, 0, len(essence)))
        containers = content_packages(klvs, [{"body_sid": 1, "status": 4, "klv_index": 0, "body_offset": 0}])
        sets = self.sets()
        key = bytes.fromhex("060e2b34025301010d01010101010100")
        header = [(0, key[:14] + bytes([kind]) + key[15:], self.length_field, 0) for kind, _ in sets]
        w.check_wave(rep, sets, UL_TAGS, self.labels, containers, essence_containers(sets, UL_TAGS), track_descriptors(sets), header, essence)


def run(mutate, make=File):
    rep = Report()
    f = make()
    mutate(f)
    f.check(rep)
    return rep.items


def case(name, bad, good, clause, text, level="ERROR", make=File):
    """bad, good: functions that change a File."""
    global count
    for mutate, wanted in ((good, False), (bad, True)):
        count += 1
        items = run(mutate, make)
        hit = any(i[0] == level and i[1] == clause and text in i[2] for i in items)
        if hit != wanted:
            failures.append("%s, %s: %s" % (name, "wrong" if wanted else "valid", items))


def clean(name, mutate, make=File):
    global count
    count += 1
    items = [i for i in run(mutate, make) if i[0] != "INFO"]
    if items:
        failures.append("%s: %s" % (name, items))


def put(tag, value):
    return lambda f: f.sound.__setitem__(tag, value)


def same(f):
    """The File as it is."""


def both(*changes):
    def change(f):
        for c in changes:
            c(f)
    return change


def setting(**values):
    return lambda f: f.__dict__.update(values)


def aes3():
    return File(AES3)


def clip():
    f = File(WAVE, 2)
    f.field, f.elements = 8, [bytes(28800)]
    return f


def custom():
    f = File(WAVE, 0x0B)
    f.labels, f.sound[0x3004] = [label(8)], label(8)
    return f


def constant():
    f = custom()
    f.labels, f.sound[0x3004] = [label(0x0A)], label(0x0A)
    return f


for name, make in (("Wave", File), ("AES3", aes3), ("clip", clip), ("custom", custom), ("constant duration", constant)):
    clean(name, same, make)

# 10, 6.5: label, key and length field
case("Content Kind not in Table 6", setting(labels=[label(1), label(5)]), same, "382:10", "Content Kind 05h and byte 16 00h are not in Table 6")
case("byte 16 of the label", setting(labels=[label(1, 1)]), same, "382:10", "byte 16 01h are not in Table 6")
case("label of another wrapping", setting(labels=[label(2)]), same, "382:10", "no Essence Container label with Content Kind 01h")
case("custom label", setting(labels=[label(9)]), same, "382:10", "with Content Kind 08h or 0ah", make=custom)
case("label of the Descriptor", put(0x3004, label(2)), same, "382:10", "Content Kind 02h in the label of its Descriptor, shall be 01h")
case("length field of a frame", setting(field=5), same, "382:6.5.5", "KLV length field of 5 bytes, shall be 4")
case("length field of a clip", setting(field=9), same, "382:6.5.5", "KLV length field of 9 bytes, shall be 8", make=clip)
clean("length field of a custom element", setting(field=5), custom)

# 6.2 to 6.4: elements
case("clip in two elements", setting(elements=[bytes(14400)] * 2), same, "382:6.3", "clip wrapping with 2 elements", make=clip)
case("clip too short", setting(elements=[bytes(28797)]), same, "382:6.5.6", "the clip has 9599 samples, its Track 9600", make=clip)
clean("clip of a Track with no Duration", setting(elements=[bytes(3)], duration=-1), clip)
case("part of a sample", setting(elements=[bytes(5760)] * 4 + [bytes(5761)]), same, "382:6.2", "not a whole number of samples of 3 bytes")
case("element sizes", setting(elements=[bytes(5760)] * 4 + [bytes(5760 - 33)]), both(put(0x3D02, b"\0"), setting(elements=[bytes(5760)] * 4 + [bytes(5760 - 30)])),
     "382:6.2", "element sizes differ by 11 samples")
case("locked", setting(elements=[bytes(5760)] * 4 + [bytes(5757)]), both(put(0x3D02, b"\0"), setting(elements=[bytes(5760)] * 4 + [bytes(5757)])),
     "382:6.2", "Locked and sample rate is a multiple")
ntsc = both(lambda f: f.track.__setitem__(0x4B01, rational(30000, 1001)))
case("aggregate rate", both(ntsc, setting(elements=[bytes(4806)] * 100)), both(ntsc, setting(elements=[bytes(3 * n) for n in (1602, 1601, 1602, 1601, 1602)] * 20)),
     "382:6.2", "160200 samples in 100 elements, the sample rate and the Edit Rate give 160160")
double = setting(elements=[bytes(11520)] * 5)
case("two frames in an element", double, both(double, setting(before=klv(PICTURE, b"\1"))), "382:6.2", "19200 samples in 5 elements")
case("constant duration", setting(elements=[bytes(3 * n) for n in (5, 9, 8, 9, 7)]), setting(elements=[bytes(3 * n) for n in (5, 9, 9, 9, 7)]),
     "382:6.4", "elements of 8 to 9 samples", make=constant)
clean("custom elements of any size", setting(elements=[bytes(3 * n) for n in (5, 90, 8, 9, 7)]), custom)

# 6: samples
twenty = lambda f: f.bits(20)  # noqa: E731
case("20-bit samples", both(twenty, setting(elements=[bytes(5760)] * 4 + [bytes(5757) + b"\x08\0\0"])),
     both(twenty, setting(elements=[bytes(5760)] * 4 + [bytes(5757) + b"\xf0\xff\xff"])), "382:6", "a sample of element 4 has a bit set below its 20 bits")
clean("24-bit samples", setting(elements=[b"\xff" * 5760] * 5))
case("Channel Assignment", put(0x3D32, bytes.fromhex("060e2b34010101010402020101000000")), put(0x3D32, bytes.fromhex("060e2b34040101010402020101000000")),
     "382:6", "Channel Assignment")

# 7.2, A.1: the descriptor
for tag, text in ((0x3D0A, "lacks required Block Align"), (0x3D09, "lacks required Average Bytes Per Second")):
    case(text, lambda f, tag=tag: f.sound.pop(tag), same, "382:A.1", text)
    case(text + ", AES3", lambda f, tag=tag: f.sound.pop(tag), same, "382:A.2", text, make=aes3)
case("Item length", put(0x3D0B, b"\0\0\0"), put(0x3D0B, b"\0"), "382:A.1", "Local Tag 3D0Bh is 3 bytes, shall be 1")
case("Sequence Offset", put(0x3D0B, b"\5"), put(0x3D0B, b"\4"), "382:6.2", "Sequence Offset 5")
case("Block Align", put(0x3D0A, u16(6)), same, "382:7.2", "Block Align 6, but 1 channels of 24 bits need 3")
case("Average Bytes Per Second", put(0x3D09, u32(144001)), same, "382:7.2", "Average Bytes Per Second 144001")
PCM, COMPRESSED = bytes.fromhex("060e2b340401010104020201 01000000"), bytes.fromhex("060e2b340401010104020203 01000000")
DOLBY_E = bytes.fromhex("060e2b3404010101040202020302 1c00")
case("PCM label", put(0x3D06, PCM), same, "382:7.2.1", "should be absent", "INFO")
case("coding that is no label", put(0x3D06, bytes(16)), put(0x3D06, COMPRESSED), "382:7.2.1", "is not a SMPTE label")
clean("compressed sound", both(put(0x3D06, COMPRESSED), put(0x3D0A, u16(7)), put(0x3D01, u32(0))))
case("subframes", both(put(0x3D06, DOLBY_E), put(0x3D0A, u16(4))), put(0x3D06, DOLBY_E), "382:7.2", "Block Align 4 is not a number of AES3 subframes of 24 bits")
case("Sample Rate of a clip", put(0x3001, rational(25)), same, "382:7.2", "the Sample Rate should be the Audio Sampling Rate", "WARN", clip)
case("Sample Rate of frames", put(0x3001, rational(25)), both(put(0x3001, rational(25)), setting(before=klv(PICTURE, b"\1"))),
     "382:7.2", "the Sample Rate should be the Audio Sampling Rate", "INFO")
case("length of the sets", setting(length_field=25), same, "382:A", "with a length field of 9 bytes", "WARN")

# 9, A.2: channel status and user data
STATUS = bytes([0x81, 0, 0x20]) + bytes(21)


def status(b0=0x81, b1=0, b2=0x20, **items):
    def change(f):
        f.sound.update({0x3D10: batch(b"\3", size=1), 0x3D11: batch(bytes([b0, b1, b2]) + bytes(21), size=24)})
        f.sound.update({int(tag[1:], 16): value for tag, value in items.items()})
    return change


full = dict(x3D0D=b"\1", x3D08=b"\4", x3D05=b"\2", x3D12=batch(b"\3", size=1), x3D13=batch(bytes(24), size=24), x3D0F=u16(191))
clean("all the AES3 Items", status(0x85, 0x32, 0x24, **full), aes3)
for name, bad, clause, text in (
        ("array of modes", status(x3D10=batch(b"\3", b"\3", size=1)), "382:A.2", "Channel Status Mode (3D10h) has 2 entries of 1 bytes, shall be 1 of 1"),
        ("array of status", status(x3D11=batch(bytes(23), size=23)), "382:A.2", "Fixed Channel Status Data (3D11h) has 1 entries of 23 bytes"),
        ("array of user modes", status(x3D12=b"\0"), "382:A.2", "User Data Mode (3D12h) has 0 entries"),
        ("array of user data", status(x3D13=batch(size=24)), "382:A.2", "Fixed User Data (3D13h) has 0 entries"),
        ("Block Start Offset", status(x3D0F=u16(192)), "382:9.2", "Block Start Offset 192"),
        ("Emphasis", status(x3D0D=b"\x08"), "382:9.3.5", "Emphasis 08h does not fit"),
        ("Auxiliary Bits Mode", status(x3D08=b"\x08"), "382:9.3.5", "Auxiliary Bits Mode 08h does not fit"),
        ("User Data Mode", status(x3D12=batch(b"\x10", size=1)), "382:9.4", "User Data Mode over 0Fh"),
        ("mode STREAM", status(x3D10=batch(b"\4", size=1)), "382:9.3.5", "Channel Status Mode [4], not a value of Table 4"),
        ("mode 6", status(x3D10=batch(b"\6", size=1)), "382:9.3.5", "Channel Status Mode [6]"),
        ("FIXED without data", both(status(), lambda f: f.sound.pop(0x3D11)), "382:9.3.5", "FIXED without Fixed Channel Status Data"),
        ("professional use", status(0x80), "382:9.3.5", "of channel 1: byte 0 bit 0 is 0"),
        ("non-audio", status(0x83, x3D06=PCM), "382:9.3.5", "byte 0 bit 1 is 1, the Sound Essence Coding says PCM"),
        ("audio", status(0x81, x3D06=DOLBY_E), "382:9.3.5", "byte 0 bit 1 is 0, the Sound Essence Coding says data"),
        ("emphasis bits", status(0x81, x3D0D=b"\1"), "382:9.3.5", "the emphasis bits are 0, Emphasis is 1"),
        ("emphasis bits of data", status(0x87), "382:9.3.5", "the emphasis bits are 1, shall be 0 for data"),
        ("locked", status(0xA1), "382:9.3.5", "byte 0 bit 5 is 1, Locked is True"),
        ("frequency", status(0x41), "382:9.3.5", "the frame frequency bits say 44100 Hz, the Audio Sampling Rate is 48000"),
        ("channel mode", status(0x81, 1, x3D05=b"\2"), "382:9.3.5", "the channel mode bits are 1, shall be 2"),
        ("channel mode of data", status(0x83, 1, x3D06=DOLBY_E), "382:9.3.5", "the channel mode bits are 1, shall be 0"),
        ("user bits", status(0x81, 0x10, x3D12=batch(b"\0", size=1)), "382:9.3.5", "the user bits mode is 1, User Data Mode is 0"),
        ("auxiliary bits", status(0x81, 0, 0x24, x3D08=b"\0"), "382:9.3.5", "the auxiliary bits are 4, Auxiliary Bits Mode is 0"),
        ("alignment level", status(0x81, 0, 0x60), "382:9.3.5", "byte 2 bits 6 and 7 are 1")):
    case(name, bad, status(), clause, text, make=aes3)
clean("status of data", status(0x83, x3D06=DOLBY_E), aes3)
clean("unlocked, pulled-down rate, frequency not indicated", both(status(0x21), put(0x3D02, b"\0")), aes3)
stereo_data = both(put(0x3D06, DOLBY_E), put(0x3D07, u32(8)), put(0x3D0A, u16(6)), put(0x3D09, u32(288000)), setting(elements=[bytes(11520)] * 5))
clean("an entry for each subframe", both(stereo_data, put(0x3D10, batch(b"\1", b"\2", size=1))), aes3)

# Annex E: Channel IDs


def ids(*values):
    return setting(channel_ids=batch(*(u32(v) for v in values), size=4))


clean("Channel ID 1", ids(1))
case("Channel ID 0", ids(0), ids(1), "382:E", "Channel ID 00000000h, the essence has the channels 1 to 1")
case("Channel ID past the last", ids(1, 2), ids(1), "382:E", "Channel ID 00000002h")
case("Channel IDs of another size", setting(channel_ids=batch(u16(1), size=2)), ids(1), "382:E", "not an array of 4-byte values")
case("stream of PCM", ids(0x00810001), ids(1), "382:E", "selects an ST 337 stream of PCM sound")
case("stream without its flag", both(stereo_data, ids(0x00010002)), both(stereo_data, ids(0x03810002)), "382:E", "without the Stream Flag", make=aes3)
clean("Source Clip to another package", both(ids(9), lambda f: f.__dict__.update(sets=lambda s=f.sets: [(k, {**i, 0x1101: PHYSICAL_UMID} if 0x1101 in i else i) for k, i in s()])))

# 7.4.1, Annex G: peak envelope. 9600 samples in blocks of 256: 38 peak frames
LOUD = bytes(5760 * 2) + bytes(300) + b"\0\0\x40" + b"\0\0\xc0" + bytes(5760 - 306)
PEAKS = {0x3D29: u32(0), 0x3D2A: u32(1), 0x3D2B: u32(2), 0x3D2C: u32(256), 0x3D2D: u32(1), 0x3D2E: u32(38), 0x3D2F: u64(3940),
         0x3D30: bytes.fromhex("07d00818 0d3728f1"), 0x3D31: bytes(76)}


def peaks(**items):
    def change(f):
        f.elements = [LOUD[n : n + 5760] for n in range(0, len(LOUD), 5760)] + [bytes(5760)] * 2
        f.sound.update(PEAKS)
        f.sound.update({int(tag[1:], 16): value for tag, value in items.items()})
    return change


clean("peak envelope", peaks())
clean("peak envelope, 16 bits, one point, position not known, no time", peaks(x3D2A=u32(2), x3D2B=u32(1), x3D2F=u64(0xFFFFFFFF), x3D30=bytes(8)))
for name, bad, clause, text in (
        ("peak Item missing", both(peaks(), lambda f: f.sound.pop(0x3D2E)), "382:7.4.1", "Peak Frames (3D2Eh) missing"),
        ("peak Item length", peaks(x3D2F=u32(3940)), "382:A.1", "Peak Of Peaks Position (3D2Fh) is 4 bytes, shall be 8"),
        ("format", peaks(x3D2A=u32(3)), "382:G.2", "Peak Envelope Format 3, shall be 1 or 2"),
        ("points", peaks(x3D2B=u32(0)), "382:G.2", "Points Per Peak Value 0, shall be 1 or 2"),
        ("block size", peaks(x3D2C=u32(0)), "382:G.2", "Peak Envelope Block Size 0"),
        ("data size", peaks(x3D31=bytes(75)), "382:G.2", "Peak Envelope Data of 75 bytes"),
        ("frames", peaks(x3D2E=u32(37), x3D31=bytes(74)), "382:G.2", "37 Peak Frames, 9600 samples in blocks of 256 need 38"),
        ("position past the end", peaks(x3D2F=u64(9600)), "382:G.2", "the essence has 9600 samples"),
        ("position of the second peak", peaks(x3D2F=u64(3941)), "382:G.2", "Peak Of Peaks Position 3941, the first sample with the largest value is 3940"),
        ("time stamp", peaks(x3D30=bytes.fromhex("07d00d180d3728f1")), "382:G.2", "is not a date and time")):
    case(name, bad, peaks(), clause, text)


def two_channels(position):
    def change(f):
        f.bits(16, 2)
        f.elements = [bytes(7680)] * 4 + [bytes(40) + b"\0\0\0\x80" + bytes(7680 - 44)]
        f.sound.update({**PEAKS, 0x3D2D: u32(2), 0x3D31: bytes(152), 0x3D2F: u64(position)})
    return change


case("position in the second channel", two_channels(7689), two_channels(7690), "382:G.2", "with the largest value is 7690")

# 7.4, A.3, A.4, Annex H: physical descriptor and unknown chunks


def text(*rows):
    return "".join(r + "\r\n" for r in rows).encode("utf-16-be")


# The example of H.3, with values in the rows that show a format there
QUALITY = {
    0x3D15: u32(1), 0x3D16: u32(1 << 31), 0x3D21: text("A=PCM,F=48000"),
    0x3D22: text("B=CS=QUADRIGA2.0; SN10012, OP=name_of_operator", "B=AN=archive_number, TT=title_of_sound", "B=DD= 2000:08:24, TD=00:39:10:0"),
    0x3D23: text("SM=00:00:04:5, T=tape noise changing to ambience, SC=34BC0H"),
    0x3D24: text("Q=A001, PRI=2, TS=00:01:04:0, E=Click, S=unclear, SC=2EE000H", "Q=M004, PRI=1, TS=00:18:23:1, E=PrintThrough, S=checked, SC=327EF40H",
                 "Q=A006, PRI=5, TS=00:21:20:3, E=QP:Azimuth:L=-20.9smp, S=unclear, SC= 3A9B840H", "Q=A008, TS=00:22:11:7, E=ClickOff, SC=3BB9740H"),
    0x3D25: text("EM=00:39:01:5, T=fade-out of applause, SC=6B2F740H"),
    0x3D26: text("P=QP:MaxPeak:-2.1dBFSL;-2.8dBFSR", "P=QP:MeanLevel:-11.5dBFSL;-8.3dBFSR", "P=QP:Correlation:+0.8", "P=QP:Dynamic:51.4dBL;49.6dBR",
                 "P=QP:ClippedSamples:0smpL;0smpR", "P=QP:SNR:32.3dBL;35.1dBR", "P=QP:Bandwidth:8687HzL;7943HzR", "P=QP:Azimuth:L-6.2smp",
                 "P=QP:Balance L:+2.1dB", "P=QP:DC-Offset:0.0%L;0.0%R", "P=QP:Speech:64.2%", "P=QP:Stereo:89.3%", "P=QF=2", "P=IN=name_of_inspector", "P=FS=N"),
    0x3D27: text("T=first, second"),
    0x3D28: text("C=N001, TS=00:17:02:5, T=beginning of speech, SC=2ECE6C0 H", "C=N002, TS=00:33:19:2, T=start of aria, SC=5B84200H")}


def quality(**items):
    return lambda f: f.physical({**QUALITY, **{int(tag[1:], 16): value for tag, value in items.items()}})


clean("the example of H.3", quality())
for name, bad, clause, words, level in (
        ("file security", quality(x3D15=b"\1"), "382:H.2", "file security code 3D15h 01", "ERROR"),
        ("file security value", quality(x3D16=u32((1 << 31) + 1)), "382:H.2", "file security code 3D16h 80000001", "ERROR"),
        ("coding history", quality(x3D21=b"A=P"), "382:A.3", "Bext Coding History", "ERROR"),
        ("not UTF-16", quality(x3D22=b"\xd8\0"), "382:A.3", "Qlty Basic Data (3D22h) is not a UTF-16 string", "ERROR"),
        ("not ASCII", quality(x3D27=text("T=can\u00e7\u00f3")), "382:H.1", "characters that are not ASCII", "ERROR"),
        ("last row", quality(x3D27="T=x".encode("utf-16-be")), "382:H.1", "should end with CR LF", "WARN"),
        ("long row", quality(x3D27=text("T=" + "x" * 255)), "382:H.1", "row of 257 characters", "ERROR"),
        ("letters of a row", quality(x3D23=text("EM=00:00:04:5")), "382:H.2", "does not start with SM=", "ERROR"),
        ("time", quality(x3D23=text("SM=24:00:04:5")), "382:H.2", "value of the row 'SM=24:00:04:5'", "ERROR"),
        ("event number", quality(x3D24=text("Q=A000, PRI=1")), "382:H.2", "value of the row 'Q=A000, PRI=1'", "ERROR"),
        ("cue number", quality(x3D28=text("C=M001")), "382:H.2", "value of the row 'C=M001'", "ERROR"),
        ("priority", quality(x3D24=text("Q=A001, PRI=6")), "382:H.2", "PRI with the value '6'", "ERROR"),
        ("event type", quality(x3D24=text("Q=A001, E=" + "x" * 17)), "382:H.2", "E with the value", "ERROR"),
        ("date", quality(x3D22=text("B=DD=2000:13:24")), "382:H.2", "DD with the value '2000:13:24'", "ERROR"),
        ("sample count", quality(x3D25=text("EM=00:39:01:5, SC=123456789H")), "382:H.2", "SC with the value", "ERROR"),
        ("quality factor", quality(x3D26=text("P=QF=6")), "382:H.2", "QF with the value '6'", "ERROR"),
        ("quality parameter", quality(x3D26=text("P=QP:Hiss:1")), "382:H.2", "unknown quality parameter 'Hiss'", "ERROR"),
        ("quality parameter alone", quality(x3D26=text("P=QP:Hiss")), "382:H.2", "unknown quality parameter 'Hiss'", "ERROR"),
        ("quality parameter value", quality(x3D26=text("P=QP:Correlation:+1.1")), "382:H.2", "Correlation with the value '+1.1'", "ERROR")):
    case(name, bad, quality(), clause, words, level)

CHUNK = {0x4F01: b"cart", 0x4F02: u32(5), 0x4F03: b"12345"}


def chunks(*found, **items):
    return lambda f: f.physical({int(tag[1:], 16): value for tag, value in items.items()}, found)


clean("unknown chunks", chunks(CHUNK, CHUNK))
case("physical descriptor of a File Package", lambda f: f.physical(file_package=True), lambda f: f.physical(), "382:7.4.2", "lower-level Source Package")
case("reference to no chunk", chunks(x3D33=batch(uid(70))), chunks(CHUNK), "382:7.4.4", "does not reference Unknown Chunk Sets")
case("chunk not referenced", chunks(CHUNK, CHUNK, x3D33=batch(uid(70))), chunks(CHUNK), "382:7.4.4", "that no Wave Audio Physical Descriptor references")
case("Chunk ID missing", chunks({k: v for k, v in CHUNK.items() if k != 0x4F01}), chunks(CHUNK), "382:A.4", "Chunk ID (4F01h) missing or not of 4 bytes")
case("Chunk Data missing", chunks({k: v for k, v in CHUNK.items() if k != 0x4F03}), chunks(CHUNK), "382:A.4", "Chunk Data (4F03h) missing")
case("Chunk Length", chunks({**CHUNK, 0x4F02: u32(6)}), chunks(CHUNK), "382:A.4", "Chunk Length 6, the Chunk Data has 5 bytes")

# 8, Annex F: ST 339 bursts in 16-bit data, two channels in one element


def burst(kind, stream, payload=(), dependent=0):
    return (0xF872, 0x4E1F, kind | dependent << 8 | stream << 13, len(payload) * 16) + tuple(payload)


def words(*found, frames=1920, width=2, lone=False):
    """Elements bytes with the words of (frame, burst) in the samples of two channels, or of one."""
    out = bytearray(frames * width * (1 if lone else 2))
    for at, values in found:
        start = at * (1 if lone else 2)
        for n, value in enumerate(values):
            out[(start + n) * width + width - 2 : (start + n) * width + width] = struct.pack("<H", value)
    return bytes(out)


VSYNC, AUDIO = burst(26, 0), burst(28, 0, [0] * 20)


def stamp(sample=0, delay=None, flags=0):
    return burst(2, 7, [0, 0, 0, 0, sample, flags] + ([] if delay is None else [0, 0, delay & 0xFFFF]))


def data(*found, **options):
    """Five elements with these bursts, in a File with a non-PCM label."""
    def change(f):
        width, lone = options.get("width", 2), options.get("lone", False)
        f.bits(8 * width, 1 if lone else 2)
        f.sound[0x3D06] = DOLBY_E
        f.elements = [words(*found, **options)] * 5
        f.timecodes = [1]
    return change


def origin(n):
    return lambda f: f.track.__setitem__(0x4B02, struct.pack(">q", n))


for options in ({}, {"width": 3}, {"lone": True}):
    good = data((0, VSYNC), (4, stamp()), (20, AUDIO), **options)
    clean("ST 339 bursts, %s" % options, good, aes3)
    case("V-sync burst inside the element, %s" % options, data((40, VSYNC), **options), good, "382:8", "5 elements do not start at their V-sync burst, the first one is element 0", make=aes3)
    case("time stamps without a Timecode Track, %s" % options, both(good, setting(timecodes=[])), good, "382:8", "should have a Timecode Track", "WARN", aes3)
clean("a second V-sync burst in the frame", data((0, VSYNC), (960, VSYNC)), aes3)
clean("a utility burst that is no V-sync", data((40, burst(26, 0, dependent=16))), aes3)
clean("time stamp without timecode", both(data((4, stamp(5000, flags=64))), setting(timecodes=[])), aes3)
clean("Pa without Pb", data((4, (0xF872, 0, 26))), aes3)
clean("Pa in the last frame", data((1919, (0xF872, 0x4E1F))), aes3)
stamped = data((0, stamp(1000, 2840)))
case("offset of the time stamp", stamped, both(stamped, origin(2)), "382:8", "gives 2.0 Edit Units (sample number and delay, 3840 samples)", make=aes3)
case("delay not known", data((0, stamp(1920, -0x8000))), both(data((0, stamp(1920, -0x8000))), origin(1)), "382:8", "gives 1.0 Edit Units", make=aes3)
marked = both(data((40, VSYNC)), lambda f: f.sound.pop(0x3D06))
case("data marked by the channel status", both(marked, put(0x3D11, batch(STATUS.replace(b"\x81", b"\x83", 1), STATUS, size=24))), marked, "382:8", "V-sync", make=aes3)
case("Linked Timecode Track ID missing", both(good, setting(timecodes=[1, 3])), both(good, setting(timecodes=[1, 3]), put(LINKED_TIMECODE, u32(3))),
     "382:F.1", "2 Timecode Tracks, the descriptor shall have the Linked Timecode Track ID", make=aes3)
case("Linked Timecode Track ID", both(good, put(LINKED_TIMECODE, u32(2))), both(good, put(LINKED_TIMECODE, u32(1))), "382:F.1", "00000002 is not a Timecode Track", make=aes3)
case("Data Stream Number", put(STREAM_NUMBER, b"\7"), put(STREAM_NUMBER, b"\6"), "382:F.1", "ST 337 Data Stream Number 07, shall be one byte", make=aes3)
case("Data Stream Number not in the data", both(good, put(STREAM_NUMBER, b"\1")), both(good, put(STREAM_NUMBER, b"\0")),
     "382:F.1", "ST 337 Data Stream Number 1, the data streams found are [0, 7]", make=aes3)


def descriptors(**numbers):
    """A second descriptor of the same Track."""
    def change(f):
        f.sound[0x3006] = u32(2)
        f.sound[STREAM_NUMBER] = b"\0"
        f.more = [(AES3, {**f.sound, 0x3C0A: uid(11), STREAM_NUMBER: b"\1"})]
        if numbers:
            del f.more[0][1][STREAM_NUMBER]
    return change


case("streams without their numbers", descriptors(missing=True), descriptors(), "382:F.1", "several descriptors of the data streams of one Track", make=aes3)



count += 1
rep = Report()
f = File()
f.track[0x4804] = u32(5)
f.check(rep)
if set(rep.unread) != {"ST 382"}:
    failures.append("element without a Descriptor: %s" % rep.unread)


def two_elements(position):
    """The two subframes of an AES3 pair in two Sound Elements, each one with its Track."""
    f = aes3()
    data((position, VSYNC), lone=True)(f)
    sound = f.elements[0]
    pair = [struct.pack("<H", v) for v in VSYNC]
    f.elements = [bytes(position * 2) + b"".join(pair[n::2]) + bytes(len(sound) - position * 2 - 4) for n in (0, 1)]
    return [w.Sound(1, sound_key(3, 2, n), [SimpleNamespace(vpos=n * 3840, length=3840)], AES3, f.sound, None, "element %d" % n) for n in (0, 1)], b"".join(f.elements)


for position, wanted in ((0, False), (40, True)):
    count += 1
    rep = Report()
    sounds, essence = two_elements(position)
    w.check_st339(rep, UL_TAGS, {}, sounds, essence)
    if any(i[1] == "382:8" for i in rep.items) != wanted:
        failures.append("AES3 pair in two elements, frame %d: %s" % (position, rep.items))

for failure in failures:
    print("FAIL " + failure)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
