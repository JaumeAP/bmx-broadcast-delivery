# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The rules of SMPTE ST 381-3:2025 that need the AVC stream, for mxf_smpte_check.py: the pictures of each Picture Element, the
coding label, the AVC Sub Descriptor values and the Index Entries. The labels and keys are in mxf_mpeg.py."""

from collections import namedtuple
from fractions import Fraction

from mxf_avc import B, I, P, PPS, RECOVERY_POINT, SEI, SLICES, SPS, Decoder, coded_frame_size, has_sei_message, nal_units
from mxf_essence import track_descriptors
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_mpeg import AVC_ITEMS, KIND_AVC_SUB_DESCRIPTOR, _mapping, _sub_descriptors
from mxf_packages import index_entries
from mxf_sdticp import Faults

NAL_STREAM, BYTE_STREAM = 0x0F, 0x10  # label byte 14
FRAME, CLIP, FIELD = 0x01, 0x02, 0x09  # label byte 16
PICTURE_KINDS = (0x28, 0x29, 0x51)  # CDCI, RGBA, and the MPEG Video Descriptor, which extends the first one
SLICE_START = 40  # bytes that hold a slice header as far as it is read
AVERAGE_TOLERANCE = 0.01
# Picture Essence Coding: bytes 14 and 15 of the leaves of Table 4 -> (profile_idc, a constraint_set flag that shall be set)
PROFILES = {(0x31, 0x10): (66, 0), (0x31, 0x11): (66, 0x40), (0x31, 0x20): (77, 0), (0x31, 0x30): (88, 0), (0x31, 0x40): (100, 0),
            (0x31, 0x50): (110, 0), (0x31, 0x60): (122, 0), (0x31, 0x70): (244, 0),
            (0x32, 0x20): (110, 0x10), (0x32, 0x30): (122, 0x10), (0x32, 0x40): (244, 0x10), (0x32, 0x50): (44, 0)}
RP2027 = {0x21: 0x20, 0x31: 0x30, 0x32: 0x30}  # byte 15 of the labels of SMPTE RP 2027 (byte 14 32h) -> its generic one

# One frame, or field with field wrapping. pictures: [Picture]. sps, pps: [(id, NAL unit)]. recovery: it has a recovery point
Unit = namedtuple("Unit", "pictures sps pps recovery")
# units: [Unit]. sps: the different SequenceParameters. size: bytes of the elements. slices: bytes of the slices and filler in them
Stream = namedtuple("Stream", "units sps size slices wrapping")


def unit_type(unit):
    return unit.pictures[0].type


def random_access(unit):
    return unit_type(unit) == I and (unit.pictures[0].idr or unit.recovery)


def read_element(data, start, end, decoder):
    """([Unit] with one Picture each, faults) of the byte stream in data[start:end]."""
    units, faults = [], []
    first = data.find(b"\0\0\x01", start, end)
    if first < 0 or data[start:first].strip(b"\0"):
        faults.append("does not start with a start code")
    before, picture = Unit([], [], [], False), None
    for kind, at, size in nal_units(data, start, end):
        body, stop = data.find(b"\x01", at) + 1, at + size
        if kind in (SPS, PPS):
            nal = bytes(data[body:stop]).rstrip(b"\0")
            {SPS: before.sps, PPS: before.pps}[kind].append((decoder.parameter_set(kind, nal), nal))
            picture = None
        elif kind == SEI:
            before = before._replace(recovery=before.recovery or has_sei_message(bytes(data[body:stop]).rstrip(b"\0"), RECOVERY_POINT))
        elif kind in SLICES[:2] or kind == 5:
            found = decoder.picture(bytes(data[body : min(body + SLICE_START, stop)]), picture)
            if found is None:
                return units, faults + ["a slice without its parameter sets"]
            if picture is not None and found.key == picture.key:
                units[-1].pictures[0] = found
            else:
                units.append(before._replace(pictures=[found]))
                before = Unit([], [], [], False)
            picture = found
    return units, faults


def pair_fields(units):
    """The two fields of a frame in one Unit (7.4.1.2.4: a second field has the frame_num of the first one)."""
    out = []
    for unit in units:
        last = out[-1].pictures if out else []
        new = unit.pictures[0]
        if new.field is not None and len(last) == 1 and last[0].field == 1 - new.field and last[0].key[0] == new.key[0]:
            out[-1] = Unit(last + [new], out[-1].sps + unit.sps, out[-1].pps + unit.pps, out[-1].recovery)
        else:
            out.append(unit)
    return out


def read_stream(rep, where, elements, data, label):
    """7.3: the Stream of the Picture Elements of a Track, None when it is not read."""
    faults = Faults("%s: Picture Element" % where)
    wrapping, decoder = label[15], Decoder()
    units, parameters, size, slices = [], {}, 0, 0
    for n, element in enumerate(elements):
        end = min(element.vpos + element.length, len(data))
        starts = bytes(data[element.vpos : element.vpos + 4])
        if label[13] == NAL_STREAM:
            if starts[:3] == b"\0\0\1" or starts == b"\0\0\0\1" and element.length > 5:
                faults.add("error", "381-3:8.1", n, "a byte stream, byte 14 of the label is 0Fh (NAL unit stream)")
            continue
        found, bad = read_element(data, element.vpos, end, decoder)
        for text in bad:
            faults.add("error", "381-3:7.3", n, text)
        if wrapping != FIELD:
            found = pair_fields(found)
        if wrapping in (FRAME, FIELD) and not bad and len(found) != 1:
            faults.add("error", "381-3:7.3", n, "%d pictures, shall be one %s" % (len(found), "field" if wrapping == FIELD else "frame"))
        for unit in found:
            fields = [p.field for p in unit.pictures]
            if wrapping == FIELD and fields == [None]:
                faults.add("error", "381-3:7.3", n, "a frame picture, the label says field wrapping")
            elif wrapping != FIELD and len(fields) == 1 and fields[0] is not None:
                faults.add("error", "381-3:7.3", n, "one field picture, shall have the two of the frame")
        units += found[:1] if wrapping in (FRAME, FIELD) else found
        parameters.update({nal: decoder.sps[i] for unit in found for i, nal in unit.sps if i is not None and decoder.sps[i].raw == nal})
        size += element.length
        slices += coded_frame_size(data, element.vpos, end) or 0
    faults.finish(rep)
    if label[13] == NAL_STREAM:
        rep.not_read("ST 381-3", "the pictures of a NAL unit stream, its label is 0Fh in byte 14")
        return None
    if not units or not parameters:
        rep.not_read("ST 381-3", "the pictures of a stream without its parameter sets")
        return None
    return Stream(units, list(parameters.values()), size, slices, wrapping)


def display_positions(units):
    """For each Unit, in coded order, its place in display order, or None when the picture order counts do not give it."""
    places, start = [None] * len(units), 0
    starts = [n for n, u in enumerate(units) if u.pictures[0].idr and n] + [len(units)]
    for stop in starts:
        orders = {min(p.order for p in units[n].pictures): n for n in range(start, stop) if None not in [p.order for p in units[n].pictures]}
        if len(orders) == stop - start:
            for place, order in enumerate(sorted(orders)):
                places[orders[order]] = start + place
        start = stop
    return places


def gops(units):
    """[(first Unit, Unit after the last)]: each I picture starts one."""
    starts = [n for n, u in enumerate(units) if unit_type(u) == I]
    return list(zip(starts, starts[1:] + [len(units)]))


def b_runs(units):
    """Lengths of the runs of B pictures (frames or fields) in coded order, without the last one if the stream ends in it."""
    runs, length = [], 0
    for picture in (p for u in units for p in u.pictures):
        if picture.type == B:
            length += 1
        elif length:
            runs.append(length)
            length = 0
    return runs, length


def check_coding_label(rep, where, coding, stream):
    """8.2, Tables 3 and 4: a leaf of the table, or a label of SMPTE RP 2027, and the profile of the stream."""
    name = "%s: Picture Essence Coding %s" % (where, coding.hex())
    generic = coding[14]
    if coding[13] == 0x32 and coding[14] in RP2027:
        generic = RP2027[coding[14]]
    elif (coding[13], coding[14]) not in PROFILES:
        if coding[14] & 0x0F and (coding[13], coding[14] & 0xF0) in PROFILES:
            rep.not_read("ST 381-3", "the coding constraints of the label %s" % coding.hex())
            generic = coding[14] & 0xF0
        else:
            rep.error("381-3:8.2", "%s: bytes 14 and 15 are not a profile of Table 4" % name)
            return
    elif coding[15] != 0x01:
        rep.error("381-3:8.2", "%s: byte 16 is %02xh, shall be 01h for a generic application" % (name, coding[15]))
    if stream is None:
        return
    profile, constraint = PROFILES[(coding[13], generic)]
    for sps in stream.sps:
        if sps.profile != profile or constraint and not sps.constraints & constraint:
            rep.error("381-3:8.2", "%s is for profile_idc %d%s, the stream has %d with the constraint_set flags %02xh" % (
                name, profile, " with constraint_set%d_flag" % (8 - constraint.bit_length()) if constraint else "", sps.profile, sps.constraints))
    if coding[13] == 0x32 and any(p.type != I for u in stream.units for p in u.pictures):
        rep.error("381-3:8.2", "%s is for an Intra profile, the stream has P or B pictures" % name)


def check_edit_rate(rep, where, rate, stream):
    """7.3: the Edit Rate is the frame rate, or the field rate with field wrapping."""
    for sps in stream.sps:
        if sps.frame_rate and rate and stream.wrapping in (FRAME, FIELD):
            wanted = sps.frame_rate * (2 if stream.wrapping == FIELD else 1)
            if wanted != rate:
                rep.warn("381-3:7.3", "%s: the Edit Rate is %s, the timing in the stream gives %s" % (where, rate, wanted))


def check_sub_descriptor(rep, where, values, stream, rate):
    """9.1, Tables 5 to 8: the Items against the whole stream. values: name in AVC_ITEMS -> integer."""
    faults = []
    units, pictures = stream.units, [p for u in stream.units for p in u.pictures]
    separate = any(p.field is not None for p in pictures)

    def differs(name, expected, form="%d"):
        if name in values and values[name] != expected:
            faults.append("%s is %s, the stream has %s" % (name, form % values[name], form % expected))

    runs, unfinished = b_runs(units)
    if "Decoding Delay" in values and values["Decoding Delay"] != 0xFF:
        places = display_positions(units)
        delays = [n - place for n, place in enumerate(places) if place is not None]
        if not runs and not unfinished:
            differs("Decoding Delay", 0)
        elif len(delays) == len(units):
            differs("Decoding Delay", max(delays) * (2 if separate and stream.wrapping != FIELD else 1))
    if values.get("Constant B Picture Flag") and len(set(runs)) > 1:
        faults.append("Constant B Picture Flag is TRUE, the stream has runs of %s B pictures" % sorted(set(runs)))
    kind = values.get("Coded Content Kind")
    if kind in (1, 3) and separate:
        faults.append("Coded Content Kind is %d (frame pictures), the stream has field pictures" % kind)
    if kind == 2 and any(p.field is None for p in pictures):
        faults.append("Coded Content Kind is 2 (field pictures), the stream has frame pictures")
    if stream.wrapping == FIELD and kind not in (None, 0, 2):
        faults.append("Coded Content Kind is %d with field wrapping, NOTE 3 gives 2" % kind)
    parts = gops(units)
    if values.get("Closed GOP Indicator") and any(not units[a].pictures[0].idr for a, _ in parts):
        faults.append("Closed GOP Indicator is TRUE, a GOP does not start with an IDR picture")
    shapes = [[p.type for u in units[a:b] for p in u.pictures] for a, b in parts]
    # the stream can end inside its last GOP
    if values.get("Identical GOP Indicator") and shapes and (
            any(s != shapes[0] for s in shapes[:-1]) or shapes[-1] != shapes[0][: len(shapes[-1])]):
        faults.append("Identical GOP Indicator is TRUE, the GOPs differ")
    spacing = max((b[0] - a[0] for a, b in zip(parts, parts[1:])), default=0)
    if values.get("Maximum GOP Size") and spacing > values["Maximum GOP Size"]:
        faults.append("Maximum GOP Size is %d, the stream has I pictures %d frames apart" % (values["Maximum GOP Size"], spacing))
    longest = max(runs + [unfinished])
    if values.get("Maximum B-Picture Count", longest) < longest:
        faults.append("Maximum B-Picture Count is %d, the stream has %d B pictures in a row" % (values["Maximum B-Picture Count"], longest))
    bit_rates = [r for sps in stream.sps for r in sps.bit_rates]
    if bit_rates:
        differs("Maximum Bitrate", max(bit_rates))
    average = values.get("Average Bitrate")
    if average is not None and rate:
        # with or without the parameter sets and the zero bytes between NAL units
        low, high = (Fraction(size * 8) * rate / len(units) for size in (stream.slices, stream.size))
        if not low * (1 - AVERAGE_TOLERANCE) <= average <= high * (1 + AVERAGE_TOLERANCE):
            faults.append("Average Bitrate is %d, the stream has %d" % (average, int(high)))
    for sps in stream.sps:
        differs("Profile", sps.profile)
        differs("Profile Constraint", sps.constraints & 0xFC, "%02xh")
        differs("Level", sps.level)
    differs("Maximum Ref Frames", max(sps.max_ref_frames for sps in stream.sps))
    for name, sets in (("Sequence", [u.sps for u in units]), ("Picture", [u.pps for u in units])):
        flag = values.get(name + " Parameter Set Flag")
        if flag is not None:
            faults += ["%s Parameter Set Flag is %02xh, %s" % (name, flag, text) for text in _parameter_set_faults(flag, sets, parts)]
    for text in dict.fromkeys(faults):
        rep.error("381-3:9.1", "%s: AVC %s" % (where, text))


def _parameter_set_faults(flag, sets, parts):
    """Tables 7 and 8. sets: [(id, NAL unit)] of each Unit. parts: gops()."""
    if flag & 0x80:
        contents = {}
        for number, nal in (s for unit in sets for s in unit):
            contents.setdefault(number, set()).add(nal)
        if any(len(c) > 1 for c in contents.values()):
            yield "the parameter sets are not identical through the stream"
    place = flag >> 4 & 7
    if place == 1 and (not sets[0] or any(sets[1:])):
        yield "they are not only in the first access unit"
    if place == 2 and not all(sets):
        yield "they are not in every access unit"
    if place == 3 and not all(sets[a] for a, _ in parts):
        yield "they are not in the first access unit of every GOP"


def with_parameter_sets(units):
    """For each Unit: decoding can start at it with its own parameter sets, or with those of the first Unit, still in force."""
    first, current, out = {}, {}, []
    for n, unit in enumerate(units):
        for kind, sets in ((SPS, unit.sps), (PPS, unit.pps)):
            for number, nal in sets:
                current[(kind, number)] = nal
        first = first or dict(current)
        out.append(all(sets or all(first.get(k) == nal for k, nal in current.items() if k[0] == kind) for kind, sets in ((SPS, unit.sps), (PPS, unit.pps))))
    return out


def expected_offsets(units):
    """For each Unit, in coded order: (Temporal Offset or None when not known, allowed Key Frame Offsets)."""
    places = display_positions(units)
    coded = {place: n for n, place in enumerate(places)}
    out, last, previous = [], None, None
    for n, unit in enumerate(units):
        temporal = coded[n] - n if None not in coded and n in coded else None
        if unit_type(unit) == I:
            previous, last = None if unit.pictures[0].idr else last, n
            keys = (0,)
        else:
            leading = last is not None and None not in (places[n], places[last]) and places[n] < places[last]
            keys = tuple(m - n for m in ((previous,) if leading and previous is not None else (last,)) if m is not None)
        out.append((temporal, keys))
    return out


def check_index(rep, sid, stream, index_segments):
    """10, Tables 10 and 11: each Index Entry against the picture it indexes."""
    names, types = {I: "I", P: "P", B: "B"}, {I: 0, P: 2, B: 3}
    offsets, startable = expected_offsets(stream.units), with_parameter_sets(stream.units)
    for _, seg in index_segments:
        if seg["body_sid"] != sid or seg["eubc"]:
            continue
        faults = Faults("%s: Edit Unit" % seg["tag"])
        for n, temporal, key_frame, flags, _, _ in index_entries(seg):
            if not 0 <= n < len(stream.units):
                continue
            unit = stream.units[n]
            picture, kind = unit.pictures[0], unit_type(unit)
            name = names[kind]
            wanted, keys = offsets[n]

            def fault(text):
                faults.add("error", "381-3:10", n, text)

            if flags & 3 != types[kind]:
                fault("picture type bits %d for a %s picture" % (flags & 3, name))
            if kind == I and bool(flags & 4) != picture.idr:
                fault("bit 2 is %d for %s picture" % (flags >> 2 & 1, "an IDR" if picture.idr else "a non-IDR I"))
            if kind == B and bool(flags & 4) != picture.reference:
                fault("bit 2 is %d for a %sreferenced B picture" % (flags >> 2 & 1, "" if picture.reference else "non-"))
            if kind == P and picture.reference and not flags & 4:
                faults.add("warn", "381-3:10", n, "bit 2 is 0 for a referenced P picture, 1 is recommended")
            if bool(flags & 0x40) != bool(unit.sps):
                fault("Sequence Parameter Set bit is %d, the picture has %s" % (flags >> 6 & 1, "one" if unit.sps else "none"))
            if flags & 0x80 and not random_access(unit):
                fault("Random Access bit is set, the picture is not a random access point")
            elif flags & 0x80 and not startable[n]:
                fault("Random Access bit is set, the parameter sets of the picture are not in it")
            if not flags & 0x80 and picture.idr and startable[n]:
                fault("Random Access bit is not set for an IDR picture")
            if kind == I and flags & 0x30 or kind == P and flags & 0x10:
                fault("prediction bits %d for a %s picture" % (flags >> 4 & 3, name))
            out_of_range = wanted is not None and not -128 <= wanted <= 127 or bool(keys) and min(keys) < -128
            if out_of_range and not flags & 8:
                fault("an offset is out of range and bit 3 is 0")
            if not flags & 8 and not out_of_range:
                if wanted is not None and temporal != wanted:
                    fault("Temporal Offset does not lead to the picture displayed at this position")
                if keys and key_frame not in keys:
                    fault("Key Frame Offset does not lead to the Key Picture")
            if flags & 8 and -128 < temporal < 127 and key_frame > -128:
                fault("bit 3 is 1, no offset is clipped")
        faults.finish(rep)


def check_avc(rep, sets, ul_tags, all_ecs, containers, index_segments, data):
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    described = False
    for (sid, number), (kind, items, rate) in sorted(track_descriptors(sets).items(), key=lambda d: (d[0][0], d[0][1] or 0)):
        label = items.get(0x3004, b"")
        if _mapping(label) != "avc" or not number or number >> 24 != 0x15:
            continue
        described = True
        where = "BodySID %d Track Number %08x" % (sid, number)
        elements = [e for package in containers.get(sid, ()) for e in package.elements if e.key[12:16] == number.to_bytes(4, "big")]
        if elements and elements[0].key[4] == 0x02:
            continue  # encrypted
        if kind not in PICTURE_KINDS:
            rep.error("381-3:9.1", "%s: its descriptor is set kind %02xh, not a CDCI or RGBA Descriptor" % (where, kind))
        if number >> 8 & 0xFF not in (5, 6, 7):
            rep.error("381-3:7.1", "%s: element type %02xh, shall be the MPEG Picture Element (05h, 06h or 07h)" % (where, number >> 8 & 0xFF))
        if not elements:
            rep.not_read("ST 381-3", "the pictures, the file has no elements of an AVC Track")
            continue
        stream = read_stream(rep, where, elements, data, label)
        coding = items.get(0x3201, b"")
        if len(coding) == 16 and coding[8:13] == bytes.fromhex("0401020201") and coding[13] in (0x31, 0x32):
            check_coding_label(rep, where, coding, stream)
        else:
            rep.error("381-3:8.2", "%s: Picture Essence Coding %s is not a label of AVC" % (where, coding.hex() or "missing"))
        if stream is None:
            continue
        check_edit_rate(rep, where, rate, stream)
        for sub_kind, sub in _sub_descriptors(items, by_uid, ul_tags):
            if sub_kind == KIND_AVC_SUB_DESCRIPTOR:
                view = _Items(sub, ul_tags)
                found = {name: view.get(ul) for name, (ul, _) in AVC_ITEMS.items()}
                check_sub_descriptor(rep, where, {name: int.from_bytes(v, "big") for name, v in found.items() if v is not None}, stream, rate)
        check_index(rep, sid, stream, index_segments)
    if not described and any(_mapping(ec) == "avc" for ec in all_ecs):
        rep.not_read("ST 381-3", "the pictures, no Track has a descriptor with an AVC label")
