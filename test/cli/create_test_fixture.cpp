/*
 * Copyright (C) 2026, bmx-broadcast-delivery contributors
 * All Rights Reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 *     * Redistributions of source code must retain the above copyright notice,
 *       this list of conditions and the following disclaimer.
 *     * Redistributions in binary form must reproduce the above copyright
 *       notice, this list of conditions and the following disclaimer in the
 *       documentation and/or other materials provided with the distribution.
 *     * Neither the name of the copyright holder nor the names
 *       of its contributors may be used to endorse or promote products derived
 *       from this software without specific prior written permission.
 *
 * THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
 * AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
 * IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
 * ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
 * LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
 * CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

// Writes the small binary inputs of the command line tests: essence frames with only the headers
// that the parsers read, and short files for the dump tools. The files are written in binary mode
// so that they are identical on every platform.
//
// Usage: create_test_fixture <type> <output filename> [<parameter>...]
// The numeric parameters are decimal, or hexadecimal with a 0x prefix.

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <string>
#include <vector>

using namespace std;


typedef vector<unsigned char> Bytes;


// Packs values most significant bit first; the last byte is padded with zero bits
class BitWriter
{
public:
    void Put(unsigned int num_bits, unsigned long value)
    {
        unsigned int bit;
        for (bit = num_bits; bit > 0; bit--)
            mBits.push_back((unsigned char)((value >> (bit - 1)) & 1));
    }

    void AppendTo(Bytes *bytes) const
    {
        size_t i;
        for (i = 0; i < mBits.size(); i += 8) {
            unsigned char byte = 0;
            size_t j;
            for (j = 0; j < 8; j++) {
                byte = (unsigned char)(byte << 1);
                if (i + j < mBits.size())
                    byte = (unsigned char)(byte | mBits[i + j]);
            }
            bytes->push_back(byte);
        }
    }

private:
    vector<unsigned char> mBits;
};


static void append(Bytes *bytes, const unsigned char *data, size_t size)
{
    bytes->insert(bytes->end(), data, data + size);
}

static void append_bits(Bytes *bytes, const BitWriter &writer)
{
    writer.AppendTo(bytes);
}

// Writes value at offset, most significant byte first, growing the data with zero bytes if needed
static void put_be(Bytes *bytes, size_t offset, size_t size, unsigned long value)
{
    if (bytes->size() < offset + size)
        bytes->resize(offset + size, 0);
    size_t i;
    for (i = 0; i < size; i++)
        (*bytes)[offset + i] = (unsigned char)((value >> (8 * (size - 1 - i))) & 0xff);
}

static bool parse_number(const char *str, unsigned long max_value, unsigned long *value)
{
    char *end = 0;
    errno = 0;
    unsigned long result = strtoul(str, &end, 0);
    if (errno != 0 || end == str || *end != '\0' || str[0] == '-' || result > max_value)
        return false;
    *value = result;
    return true;
}

static bool write_file(const string &filename, const Bytes &bytes)
{
    FILE *file = fopen(filename.c_str(), "wb");
    if (!file) {
        fprintf(stderr, "Failed to open '%s' for writing: %s\n", filename.c_str(), strerror(errno));
        return false;
    }
    bool ok = bytes.empty() || fwrite(&bytes[0], 1, bytes.size(), file) == bytes.size();
    if (fclose(file) != 0)
        ok = false;
    if (!ok)
        fprintf(stderr, "Failed to write '%s'\n", filename.c_str());
    return ok;
}

static bool read_file(const string &filename, Bytes *bytes)
{
    FILE *file = fopen(filename.c_str(), "rb");
    if (!file) {
        fprintf(stderr, "Failed to open '%s' for reading: %s\n", filename.c_str(), strerror(errno));
        return false;
    }
    unsigned char buffer[4096];
    size_t num_read;
    do {
        num_read = fread(buffer, 1, sizeof(buffer), file);
        bytes->insert(bytes->end(), buffer, buffer + num_read);
    } while (num_read == sizeof(buffer));
    bool ok = ferror(file) == 0;
    fclose(file);
    if (!ok)
        fprintf(stderr, "Failed to read '%s'\n", filename.c_str());
    return ok;
}


// DV: the section ids, the first channel flag, the APT, the VS pack STYPE and 50 Hz flag, and the
// VSC pack display mode in the first DIF sequence of each of 3 frames
static void create_dv(Bytes *bytes, unsigned long frame_size, unsigned long apt, unsigned long stype,
                      unsigned long display)
{
    int frame;
    for (frame = 0; frame < 3; frame++) {
        size_t start = (size_t)frame * frame_size;
        bytes->resize(start + frame_size, 0);
        // header section id 0, first channel, APT
        const unsigned char header[4] = {0x1f, 0x07, 0xff, 0xff};
        memcpy(&(*bytes)[start], header, sizeof(header));
        (*bytes)[start + 4] = (unsigned char)apt;
        (*bytes)[start + 80] = 0x3f;    // subcode section
        (*bytes)[start + 240] = 0x5f;   // VAUX section
        // VS pack byte 3 (STYPE and 50 Hz), VSC pack byte 2 (display mode)
        (*bytes)[start + 451] = (unsigned char)stype;
        (*bytes)[start + 452] = 0xff;
        (*bytes)[start + 453] = 0xff;
        (*bytes)[start + 454] = 0xff;
        (*bytes)[start + 455] = (unsigned char)display;
        (*bytes)[start + 480] = 0x7f;   // audio section
        (*bytes)[start + 1200] = 0x9f;  // video section
    }
}

// VC-3: the header prefix, the frame width, the sample bit depth and the compression id in each of 2
// frames
static void create_vc3(Bytes *bytes, unsigned long compression_id, unsigned long frame_size, unsigned long width,
                       unsigned long depth_bits)
{
    int frame;
    for (frame = 0; frame < 2; frame++) {
        size_t start = (size_t)frame * frame_size;
        bytes->resize(start + frame_size, 0);
        const unsigned char prefix[5] = {0x00, 0x00, 0x02, 0x80, 0x01};
        memcpy(&(*bytes)[start], prefix, sizeof(prefix));
        put_be(bytes, start + 26, 2, width);
        (*bytes)[start + 33] = (unsigned char)((depth_bits & 0x07) << 5);
        put_be(bytes, start + 40, 4, compression_id);
    }
}

// MPEG-2: 3 frames with the headers the parsers read: a sequence header, sequence extension, sequence
// display extension with a colour description, GOP header, I picture header and a slice start code.
// The slices have no valid picture data.
static void create_mpeg2(Bytes *bytes, unsigned long width, unsigned long height, unsigned long frame_rate_code,
                         unsigned long bit_rate, unsigned long profile_level, unsigned long progressive)
{
    BitWriter seq;
    seq.Put(12, width);
    seq.Put(12, height);
    seq.Put(4, 3);                  // aspect ratio 16:9
    seq.Put(4, frame_rate_code);
    seq.Put(18, bit_rate);
    seq.Put(1, 1);                  // marker bit
    seq.Put(10, 112);               // VBV buffer size
    seq.Put(1, 0);                  // constrained parameters flag
    seq.Put(1, 0);                  // load intra quantiser matrix
    seq.Put(1, 0);                  // load non-intra quantiser matrix

    BitWriter seq_ext;
    seq_ext.Put(4, 1);              // sequence extension id
    seq_ext.Put(8, profile_level);
    seq_ext.Put(1, progressive);
    seq_ext.Put(2, 2);              // chroma format 4:2:2
    seq_ext.Put(2, 0);              // horizontal size extension
    seq_ext.Put(2, 0);              // vertical size extension
    seq_ext.Put(12, 0);             // bit rate extension
    seq_ext.Put(1, 1);              // marker bit
    seq_ext.Put(8, 0);              // VBV buffer size extension
    seq_ext.Put(1, 0);              // low delay
    seq_ext.Put(2, 0);              // frame rate extension n
    seq_ext.Put(5, 0);              // frame rate extension d

    BitWriter seq_disp;
    seq_disp.Put(4, 2);             // sequence display extension id
    seq_disp.Put(3, 5);             // video format
    seq_disp.Put(1, 1);             // colour description
    seq_disp.Put(8, 1);             // colour primaries
    seq_disp.Put(8, 1);             // transfer characteristics
    seq_disp.Put(8, 1);             // matrix coefficients
    seq_disp.Put(14, width);        // display horizontal size
    seq_disp.Put(1, 1);             // marker bit
    seq_disp.Put(14, height);       // display vertical size

    BitWriter gop;
    gop.Put(25, 4096);              // time code
    gop.Put(1, 1);                  // closed GOP
    gop.Put(1, 0);                  // broken link

    BitWriter picture;
    picture.Put(10, 0);             // temporal reference
    picture.Put(3, 1);              // picture coding type I
    picture.Put(16, 65535);         // VBV delay

    const unsigned char seq_code[4]     = {0x00, 0x00, 0x01, 0xb3};
    const unsigned char ext_code[4]     = {0x00, 0x00, 0x01, 0xb5};
    const unsigned char gop_code[4]     = {0x00, 0x00, 0x01, 0xb8};
    const unsigned char picture_code[4] = {0x00, 0x00, 0x01, 0x00};
    const unsigned char slice[8]        = {0x00, 0x00, 0x01, 0x01, 0xff, 0xff, 0xff, 0xff};
    int frame;
    for (frame = 0; frame < 3; frame++) {
        append(bytes, seq_code, sizeof(seq_code));
        append_bits(bytes, seq);
        append(bytes, ext_code, sizeof(ext_code));
        append_bits(bytes, seq_ext);
        append(bytes, ext_code, sizeof(ext_code));
        append_bits(bytes, seq_disp);
        append(bytes, gop_code, sizeof(gop_code));
        append_bits(bytes, gop);
        append(bytes, picture_code, sizeof(picture_code));
        append_bits(bytes, picture);
        append(bytes, slice, sizeof(slice));
    }
}

// JP2: the signature box, a file type box and a contiguous codestream box with the codestream
static bool create_jp2(Bytes *bytes, const string &codestream_filename)
{
    Bytes codestream;
    if (!read_file(codestream_filename, &codestream))
        return false;
    if (codestream.size() > 0xffffffffUL - 8) {
        fprintf(stderr, "Codestream '%s' is too large\n", codestream_filename.c_str());
        return false;
    }

    const unsigned char signature_and_ftyp[] = {
        0x00, 0x00, 0x00, 0x0c, 0x6a, 0x50, 0x20, 0x20, 0x0d, 0x0a, 0x87, 0x0a,
        0x00, 0x00, 0x00, 0x14, 0x66, 0x74, 0x79, 0x70, 0x6a, 0x70, 0x32, 0x20,
        0x00, 0x00, 0x00, 0x00, 0x6a, 0x70, 0x32, 0x20,
    };
    append(bytes, signature_and_ftyp, sizeof(signature_and_ftyp));
    put_be(bytes, bytes->size(), 4, (unsigned long)codestream.size() + 8);
    const unsigned char jp2c[4] = {0x6a, 0x70, 0x32, 0x63};
    append(bytes, jp2c, sizeof(jp2c));
    bytes->insert(bytes->end(), codestream.begin(), codestream.end());
    return true;
}

// A codestream with a TLM marker segment and a comment with bytes >= 0x80 that are printed over more
// than one line
static void create_j2c_tlm_com(Bytes *bytes)
{
    const unsigned char data[] = {
        0xff, 0x4f,
        0xff, 0x55, 0x00, 0x09, 0x00, 0x50, 0x00, 0x00, 0x00, 0x00, 0x20,
        0xff, 0x64, 0x00, 0x17, 0x01, 0xc8, 0xff, 0x41, 0x42, 0x80, 0x90, 0xa0, 0xb0, 0xc0, 0xd0, 0xe0, 0xf0,
              0x7f, 0x20, 0x7e, 0x30, 0x31, 0x32, 0x33, 0x34,
        0xff, 0xd9,
    };
    append(bytes, data, sizeof(data));
}

// An RDD-36 frame header with a frame identifier that has bytes >= 0x80
static void create_rdd36_high_bytes(Bytes *bytes)
{
    const unsigned char data[] = {0x00, 0x00, 0x00, 0x20, 0xc8, 0xff, 0x80, 0x41, 0x00, 0x08, 0x00, 0x00};
    append(bytes, data, sizeof(data));
}

// ftyp, free with bytes >= 0x80, and moov with a version 0 mvhd and a trak with a sample size table
static void create_mov(Bytes *bytes)
{
    const unsigned char data[] = {
        0x00, 0x00, 0x00, 0x14, 0x66, 0x74, 0x79, 0x70, 0x71, 0x74, 0x20, 0x20, 0x00, 0x00, 0x02, 0x00,
        0x71, 0x74, 0x20, 0x20,
        0x00, 0x00, 0x00, 0x0c, 0x66, 0x72, 0x65, 0x65, 0xc8, 0xff, 0x01, 0x02,
        0x00, 0x00, 0x00, 0xb0, 0x6d, 0x6f, 0x6f, 0x76,
            0x00, 0x00, 0x00, 0x6c, 0x6d, 0x76, 0x68, 0x64, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x02, 0x00, 0x00, 0x02, 0x58, 0x00, 0x00, 0x04, 0xb0,
                0x00, 0x01, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x19, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x19, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02,
            0x00, 0x00, 0x00, 0x3c, 0x74, 0x72, 0x61, 0x6b,
                0x00, 0x00, 0x00, 0x34, 0x6d, 0x64, 0x69, 0x61,
                    0x00, 0x00, 0x00, 0x2c, 0x6d, 0x69, 0x6e, 0x66,
                        0x00, 0x00, 0x00, 0x24, 0x73, 0x74, 0x62, 0x6c,
                            0x00, 0x00, 0x00, 0x1c, 0x73, 0x74, 0x73, 0x7a, 0x00, 0x00, 0x00, 0x00,
                            0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02,
                                0x00, 0x00, 0x10, 0x00, 0x00, 0x00, 0x20, 0x00,
    };
    append(bytes, data, sizeof(data));
}

// "<a/>" in a 32-bit encoding with an unusual octet order: the byte order is unknown
static void create_xml_utf32_unknown(Bytes *bytes)
{
    const unsigned char data[] = {0x00, 0x00, 0x3c, 0x00, 0x00, 0x00, 0x61, 0x00,
                                  0x00, 0x00, 0x2f, 0x00, 0x00, 0x00, 0x3e, 0x00};
    append(bytes, data, sizeof(data));
}

// "<a/>" in a 32-bit little endian encoding
static void create_xml_utf32_le(Bytes *bytes)
{
    const unsigned char data[] = {0x3c, 0x00, 0x00, 0x00, 0x61, 0x00, 0x00, 0x00,
                                  0x2f, 0x00, 0x00, 0x00, 0x3e, 0x00, 0x00, 0x00};
    append(bytes, data, sizeof(data));
}


static void print_usage(const char *cmd)
{
    fprintf(stderr, "Usage: %s <type> <output filename> [<parameter>...]\n", cmd);
    fprintf(stderr, "Types and parameters:\n");
    fprintf(stderr, "  dv <frame size> <apt> <stype byte> <display byte>\n");
    fprintf(stderr, "  vc3 <compression id> <frame size> <width> <bit depth bits>\n");
    fprintf(stderr, "  mpeg2 <width> <height> <frame rate code> <bit rate> <profile and level> <progressive>\n");
    fprintf(stderr, "  jp2 <codestream filename>\n");
    fprintf(stderr, "  j2c_tlm_com\n");
    fprintf(stderr, "  rdd36_high_bytes\n");
    fprintf(stderr, "  mov\n");
    fprintf(stderr, "  xml_utf32_unknown\n");
    fprintf(stderr, "  xml_utf32_le\n");
}

int main(int argc, const char **argv)
{
    if (argc < 3) {
        print_usage(argv[0]);
        return 1;
    }
    string type = argv[1];
    string filename = argv[2];
    int num_params = argc - 3;
    const char **params = &argv[3];

    // the maximum value of each numeric parameter, by type
    vector<unsigned long> max_values;
    if (type == "dv") {
        max_values.push_back(10000000);
        max_values.push_back(0xff);
        max_values.push_back(0xff);
        max_values.push_back(0xff);
    } else if (type == "vc3") {
        max_values.push_back(0xffffffffUL);
        max_values.push_back(10000000);
        max_values.push_back(0xffff);
        max_values.push_back(0x07);
    } else if (type == "mpeg2") {
        max_values.push_back(0xfff);
        max_values.push_back(0xfff);
        max_values.push_back(0x0f);
        max_values.push_back(0x3ffff);
        max_values.push_back(0xff);
        max_values.push_back(1);
    }

    vector<unsigned long> values;
    if (type == "dv" || type == "vc3" || type == "mpeg2") {
        if ((size_t)num_params != max_values.size()) {
            print_usage(argv[0]);
            return 1;
        }
        int i;
        for (i = 0; i < num_params; i++) {
            unsigned long value;
            if (!parse_number(params[i], max_values[(size_t)i], &value)) {
                fprintf(stderr, "Invalid parameter '%s'\n", params[i]);
                return 1;
            }
            values.push_back(value);
        }
    } else if (type == "jp2") {
        if (num_params != 1) {
            print_usage(argv[0]);
            return 1;
        }
    } else if (num_params != 0) {
        print_usage(argv[0]);
        return 1;
    }

    Bytes bytes;
    if (type == "dv") {
        if (values[0] < 1201) {
            fprintf(stderr, "DV frame size %lu is too small\n", values[0]);
            return 1;
        }
        create_dv(&bytes, values[0], values[1], values[2], values[3]);
    } else if (type == "vc3") {
        if (values[1] < 44) {
            fprintf(stderr, "VC-3 frame size %lu is too small\n", values[1]);
            return 1;
        }
        create_vc3(&bytes, values[0], values[1], values[2], values[3]);
    } else if (type == "mpeg2") {
        create_mpeg2(&bytes, values[0], values[1], values[2], values[3], values[4], values[5]);
    } else if (type == "jp2") {
        if (!create_jp2(&bytes, params[0]))
            return 1;
    } else if (type == "j2c_tlm_com") {
        create_j2c_tlm_com(&bytes);
    } else if (type == "rdd36_high_bytes") {
        create_rdd36_high_bytes(&bytes);
    } else if (type == "mov") {
        create_mov(&bytes);
    } else if (type == "xml_utf32_unknown") {
        create_xml_utf32_unknown(&bytes);
    } else if (type == "xml_utf32_le") {
        create_xml_utf32_le(&bytes);
    } else {
        fprintf(stderr, "Unknown type '%s'\n", type.c_str());
        print_usage(argv[0]);
        return 1;
    }

    return write_file(filename, bytes) ? 0 : 1;
}
