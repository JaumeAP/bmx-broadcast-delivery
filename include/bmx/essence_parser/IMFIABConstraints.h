/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

#ifndef BMX_IMF_IAB_CONSTRAINTS_H_
#define BMX_IMF_IAB_CONSTRAINTS_H_

#include <map>
#include <string>
#include <vector>

#include <bmx/essence_parser/IABEssenceParser.h>

namespace bmx
{

// The bitstream constraints of an IMF IAB Track File (SMPTE ST 2067-201 5.6.2 and 5.6.3) on the frames of one
// Immersive Audio Bitstream. The constant BitDepth, FrameRate and SampleRate (5.6.1) are not checked here.
class IMFIABConstraints
{
public:
    IMFIABConstraints();

    // Checks the next frame of the bitstream. parser holds the information of the frame that starts at data.
    // Throws a BMXException that names the rule when the frame breaks one; position is only used in the message.
    void CheckFrame(const unsigned char *data, const IABEssenceParser &parser, int64_t position);

private:
    // The fields of a BedDefinition or ObjectDefinition that are constant for a MetaID
    struct ElementConfig
    {
        bool conditional;
        uint32_t use_case;
        std::vector<uint32_t> channel_ids; // BedDefinition only
        uint32_t audio_description;
        std::string audio_description_text;

        bool operator==(const ElementConfig &right) const;
    };
    typedef std::map<uint32_t, ElementConfig> ElementConfigMap; // by MetaID

private:
    static void ParseBed(GetBitBuffer *buffer, uint32_t *meta_id, ElementConfig *config);
    static void ParseObject(GetBitBuffer *buffer, uint32_t num_sub_blocks, uint32_t *meta_id, ElementConfig *config);
    static void ParseAudioDescription(GetBitBuffer *buffer, ElementConfig *config);

private:
    bool mHaveFirstFrame;
    ElementConfigMap mBeds;    // the same in every frame
    ElementConfigMap mObjects; // every ObjectDefinition seen so far
};

}; // namespace bmx

#endif
