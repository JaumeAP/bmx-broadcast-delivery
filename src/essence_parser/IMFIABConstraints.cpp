/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#define __STDC_FORMAT_MACROS

#include <bmx/essence_parser/IMFIABConstraints.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>
#include <bmx/Utils.h>

using namespace std;
using namespace bmx;

// UseCase value "Always Use" (SMPTE ST 2098-2 Table 1)
#define USE_CASE_ALWAYS 0xff

// ObjectSpreadMode values (SMPTE ST 2098-2)
#define OBJECT_SPREAD_LOWREZ 0
#define OBJECT_SPREAD_1D 2
#define OBJECT_SPREAD_3D 3

// NumPanSubBlocks (SMPTE ST 2098-2 Table 23)
static uint32_t get_num_pan_sub_blocks(Rational frame_rate)
{
    if (frame_rate.numerator <= 30 * frame_rate.denominator)
        return 8;
    else if (frame_rate.numerator <= 60 * frame_rate.denominator)
        return 4;
    else
        return 2;
}

// A 2-bit prefix; a value above 1 is followed by a coefficient of coef_bits
static void skip_prefixed_coef(GetBitBuffer *buffer, uint8_t coef_bits)
{
    if (read_iab_bits(buffer, 2) > 1)
        read_iab_bits(buffer, coef_bits);
}

bool IMFIABConstraints::ElementConfig::operator==(const ElementConfig &right) const
{
    return conditional == right.conditional && use_case == right.use_case && channel_ids == right.channel_ids &&
           audio_description == right.audio_description && audio_description_text == right.audio_description_text;
}

IMFIABConstraints::IMFIABConstraints()
{
    mHaveFirstFrame = false;
}

void IMFIABConstraints::CheckFrame(const unsigned char *data, const IABEssenceParser &parser, int64_t position)
{
    if (parser.GetBitDepth() != 24) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has BitDepth %u, an IMF IAB Track File requires 24 "
                       "(SMPTE ST 2067-201 5.6.2)",
                       position, parser.GetBitDepth()));
    }

    if (parser.GetTrailingSize() > 0) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has %u bytes after the last sub-element", position,
                       parser.GetTrailingSize()));
    }

    ElementConfigMap beds;
    ElementConfigMap objects;
    const vector<IABSubElement> &sub_elements = parser.GetSubElements();
    size_t i;
    for (i = 0; i < sub_elements.size(); i++) {
        const IABSubElement &sub_element = sub_elements[i];

        if (sub_element.element_id == IAB_ELEMENT_AUDIO_DATA_DLC) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has an AudioDataDLC element, an IMF IAB Track File "
                           "allows AudioDataPCM only (SMPTE ST 2067-201 5.6.2)",
                           position));
        }
        if (sub_element.element_id == IAB_ELEMENT_BED_REMAP) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has a BedRemap element, an IMF IAB Track File allows "
                           "none (SMPTE ST 2067-201 5.6.3.3)",
                           position));
        }
        if (sub_element.element_id != IAB_ELEMENT_BED_DEFINITION &&
            sub_element.element_id != IAB_ELEMENT_OBJECT_DEFINITION) {
            continue;
        }

        bool is_bed = (sub_element.element_id == IAB_ELEMENT_BED_DEFINITION);
        const char *name = (is_bed ? "BedDefinition" : "ObjectDefinition");
        uint32_t meta_id = 0;
        ElementConfig config;
        GetBitBuffer buffer(&data[sub_element.offset], sub_element.size);
        uint32_t child_count;
        try {
            if (is_bed)
                ParseBed(&buffer, &meta_id, &config);
            else
                ParseObject(&buffer, get_num_pan_sub_blocks(parser.GetFrameRate()), &meta_id, &config);
            ParseAudioDescription(&buffer, &config);
            child_count = read_iab_plex(&buffer, 8);
        } catch (const BMXException &ex) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has an unreadable %s: %s", position, name, ex.what()));
        }

        if (child_count > 0) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has child elements in the %s with MetaID %u, an IMF IAB "
                           "Track File allows none, BedRemap included (SMPTE ST 2067-201 5.6.3.2 and 5.6.3.3)",
                           position, name, meta_id));
        }
        if (buffer.GetRemBitSize() >= 8) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has %u bytes after the end of the %s with MetaID %u",
                           position, (uint32_t)(buffer.GetRemBitSize() / 8), name, meta_id));
        }

        if (config.conditional && config.use_case != USE_CASE_ALWAYS) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has a conditional %s with UseCase 0x%02x, an IMF IAB "
                           "Track File requires 0xff (SMPTE ST 2067-201 5.6.3.4)",
                           position, name, config.use_case));
        }
        if (!(is_bed ? beds : objects).insert(make_pair(meta_id, config)).second) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " has two %s elements with MetaID %u "
                           "(SMPTE ST 2098-2 10.3.1)",
                           position, name, meta_id));
        }
    }

    if (!mHaveFirstFrame) {
        mBeds = beds;
        mHaveFirstFrame = true;
    } else if (!(beds == mBeds)) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has other BedDefinition elements than the first frame: their "
                       "number, MetaID, ConditionalBed, BedUseCase, ChannelID and AudioDescription shall not change "
                       "(SMPTE ST 2067-201 5.6.3.2)",
                       position));
    }

    ElementConfigMap::const_iterator iter;
    for (iter = objects.begin(); iter != objects.end(); iter++) {
        if (!(mObjects.insert(*iter).first->second == iter->second)) {
            BMX_EXCEPTION(("IAB frame at position %" PRId64 " changes the ConditionalObject, ObjectUseCase or "
                           "AudioDescription of the ObjectDefinition with MetaID %u (SMPTE ST 2067-201 5.6.3.5)",
                           position, iter->first));
        }
    }
}

// AlignBits, AudioDescription and AudioDescriptionText, the same in a BedDefinition and an ObjectDefinition
void IMFIABConstraints::ParseAudioDescription(GetBitBuffer *buffer, ElementConfig *config)
{
    buffer->SetBitPos((buffer->GetBitPos() + 7) / 8 * 8);

    config->audio_description = read_iab_bits(buffer, 8);
    if (config->audio_description & 0x80) {
        char c;
        while ((c = (char)read_iab_bits(buffer, 8)) != 0)
            config->audio_description_text.push_back(c);
    }
}

// SMPTE ST 2098-2 Table 6, up to AlignBits
void IMFIABConstraints::ParseBed(GetBitBuffer *buffer, uint32_t *meta_id, ElementConfig *config)
{
    *meta_id = read_iab_plex(buffer, 8);
    config->conditional = (read_iab_bits(buffer, 1) != 0);
    config->use_case = (config->conditional ? read_iab_bits(buffer, 8) : 0);

    uint32_t channel_count = read_iab_plex(buffer, 4);
    uint32_t i;
    for (i = 0; i < channel_count; i++) {
        config->channel_ids.push_back(read_iab_plex(buffer, 4));
        read_iab_plex(buffer, 8);          // AudioDataID
        skip_prefixed_coef(buffer, 10);    // ChannelGain
        if (read_iab_bits(buffer, 1)) {    // ChannelDecorInfoExists
            read_iab_bits(buffer, 4);      // reserved
            skip_prefixed_coef(buffer, 8); // ChannelDecorCoef
        }
    }
    read_iab_bits(buffer, 10); // reserved
}

// SMPTE ST 2098-2 Table 8, up to AlignBits
void IMFIABConstraints::ParseObject(GetBitBuffer *buffer, uint32_t num_sub_blocks, uint32_t *meta_id,
                                    ElementConfig *config)
{
    *meta_id = read_iab_plex(buffer, 8);
    read_iab_plex(buffer, 8); // AudioDataID
    config->conditional = (read_iab_bits(buffer, 1) != 0);
    config->use_case = 0;
    if (config->conditional) {
        read_iab_bits(buffer, 1); // reserved
        config->use_case = read_iab_bits(buffer, 8);
    }
    read_iab_bits(buffer, 1); // reserved

    uint32_t i;
    for (i = 0; i < num_sub_blocks; i++) {
        if (i > 0 && !read_iab_bits(buffer, 1)) // PanInfoExists
            continue;

        skip_prefixed_coef(buffer, 10); // ObjectGain
        read_iab_bits(buffer, 3);       // reserved
        read_iab_bits(buffer, 16);      // ObjectPosX
        read_iab_bits(buffer, 16);      // ObjectPosY
        read_iab_bits(buffer, 16);      // ObjectPosZ
        if (read_iab_bits(buffer, 1)) { // ObjectSnap
            if (read_iab_bits(buffer, 1))
                read_iab_bits(buffer, 12); // ObjectSnapTolerance
            read_iab_bits(buffer, 1);      // reserved
        }
        if (read_iab_bits(buffer, 1)) { // ObjectZoneControl
            uint32_t zone;
            for (zone = 0; zone < 9; zone++)
                skip_prefixed_coef(buffer, 10); // ZoneGain
        }

        uint32_t spread_mode = read_iab_bits(buffer, 2);
        if (spread_mode == OBJECT_SPREAD_LOWREZ) {
            read_iab_bits(buffer, 8); // ObjectSpread
        } else if (spread_mode == OBJECT_SPREAD_1D) {
            read_iab_bits(buffer, 12); // ObjectSpread
        } else if (spread_mode == OBJECT_SPREAD_3D) {
            read_iab_bits(buffer, 12); // ObjectSpreadX
            read_iab_bits(buffer, 12); // ObjectSpreadY
            read_iab_bits(buffer, 12); // ObjectSpreadZ
        }
        read_iab_bits(buffer, 4);      // reserved
        skip_prefixed_coef(buffer, 8); // ObjectDecorCoef
    }
}
