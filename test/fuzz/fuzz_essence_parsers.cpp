/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// libFuzzer target: the essence parsers and the RDD 6 metadata reader. The first byte of the input selects the parser.

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <unistd.h>
#include <vector>

#include <bmx/ByteArray.h>
#include <bmx/Logging.h>
#include <bmx/essence_parser/AVCEssenceParser.h>
#include <bmx/essence_parser/DVEssenceParser.h>
#include <bmx/essence_parser/IABEssenceParser.h>
#include <bmx/essence_parser/IMFIABConstraints.h>
#include <bmx/essence_parser/J2CEssenceParser.h>
#include <bmx/essence_parser/JXSEssenceParser.h>
#include <bmx/essence_parser/MJPEGEssenceParser.h>
#include <bmx/essence_parser/MPEG2EssenceParser.h>
#include <bmx/essence_parser/RDD36EssenceParser.h>
#include <bmx/essence_parser/VC2EssenceParser.h>
#include <bmx/essence_parser/VC3EssenceParser.h>
#include <bmx/st436/RDD6Metadata.h>

using namespace std;
using namespace bmx;

static string temp_path(const char *suffix)
{
    return "/tmp/fuzz_essence_parsers." + to_string(getpid()) + suffix;
}

// A copy with the exact size, so that AddressSanitizer reports a read past the end
static vector<unsigned char> exact_copy(const unsigned char *data, size_t size)
{
    return vector<unsigned char>(data, data + size);
}

static void parse_iab(const vector<unsigned char> &data)
{
    IABEssenceParser parser;
    IMFIABConstraints constraints;
    size_t offset = 0;
    for (int64_t position = 0; offset < data.size() && position < 20; position++) {
        vector<unsigned char> rest = exact_copy(&data[offset], data.size() - offset);
        uint32_t frame_size = parser.ParseFrameSize(&rest[0], (uint32_t)rest.size());
        if (frame_size == ESSENCE_PARSER_NULL_OFFSET || frame_size == 0)
            break;
        vector<unsigned char> frame = exact_copy(&rest[0], frame_size);
        parser.ParseFrameInfo(&frame[0], frame_size);
        constraints.CheckFrame(&frame[0], parser, position);
        offset += frame_size;
    }
}

static void parse_avc_picture_order(const vector<unsigned char> &data)
{
    AVCEssenceParser parser;
    POCState poc_state;
    for (int i = 0; i < 2; i++) {
        int32_t pic_order_cnt;
        parser.ParseFrameInfo(&data[0], (uint32_t)data.size());
        parser.DecodePOC(&poc_state, &pic_order_cnt);
    }
}

static void parse_rdd6_binary(const vector<unsigned char> &data)
{
    uint32_t size = (uint32_t)data.size();
    uint32_t half = size / 2;
    RDD6MetadataFrame frame;
    frame.Parse8Bit(&data[0], half, &data[0] + half, size - half);
    frame.UnparseXML(temp_path(".out.xml"));
}

static void parse_rdd6_xml(const vector<unsigned char> &data)
{
    string path = temp_path(".in.xml");
    FILE *file = fopen(path.c_str(), "wb");
    if (!file || fwrite(&data[0], 1, data.size(), file) != data.size() || fclose(file) != 0)
        abort();

    RDD6MetadataFrame frame;
    if (frame.ParseXML(path)) {
        ByteArray output;
        uint32_t first_end;
        frame.Construct8Bit(&output, &first_end);
    }
}

static void parse_frame(EssenceParser *parser, const vector<unsigned char> &data)
{
    uint32_t size = (uint32_t)data.size();
    uint32_t start = parser->ParseFrameStart(&data[0], size);
    if (start == ESSENCE_PARSER_NULL_OFFSET || start >= size) {
        parser->ParseFrameInfo(&data[0], size);
        return;
    }

    // in two steps, as the raw essence reader gets more data
    vector<unsigned char> rest = exact_copy(&data[start], size - start);
    uint32_t rest_size = (uint32_t)rest.size();
    parser->ResetParseFrameSize();
    ParsedFrameSize frame_size = parser->ParseFrameSize2(&rest[0], rest_size / 2 + 1);
    if (frame_size.IsUnknown())
        frame_size = parser->ParseFrameSize2(&rest[0], rest_size);

    if (frame_size.IsComplete() && frame_size.GetSize() > 0 && frame_size.GetSize() <= rest_size) {
        vector<unsigned char> frame = exact_copy(&rest[0], frame_size.GetSize());
        parser->ParseFrameInfo2(&frame[0], frame_size);
    } else if (frame_size.IsUnknown()) {
        parser->ParseFrameInfo(&rest[0], rest_size);
    }
}

extern "C" int LLVMFuzzerInitialize(int *, char ***)
{
    LOG_LEVEL = ERROR_LOG;
    return 0;
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *input, size_t size)
{
    if (size < 2)
        return 0;
    vector<unsigned char> data = exact_copy(input + 1, size - 1);

    // malformed data gives an exception or an error result; only crashes and sanitizer reports are findings
    try {
        unique_ptr<EssenceParser> parser;
        switch (input[0] % 13) {
            case 0:
                parse_iab(data);
                break;
            case 1:
                parser.reset(new AVCEssenceParser());
                break;
            case 2:
                parser.reset(new MPEG2EssenceParser());
                break;
            case 3:
                parser.reset(new J2CEssenceParser());
                break;
            case 4:
                parser.reset(new JXSEssenceParser());
                break;
            case 5:
                parser.reset(new VC2EssenceParser());
                break;
            case 6:
                parser.reset(new VC3EssenceParser());
                break;
            case 7:
                parser.reset(new RDD36EssenceParser());
                break;
            case 8:
                parser.reset(new DVEssenceParser());
                break;
            case 9:
                parser.reset(new MJPEGEssenceParser(false));
                break;
            case 10:
                parse_avc_picture_order(data);
                break;
            case 11:
                parse_rdd6_binary(data);
                break;
            default:
                parse_rdd6_xml(data);
                break;
        }
        if (parser)
            parse_frame(parser.get(), data);
    } catch (...) {
    }

    return 0;
}
