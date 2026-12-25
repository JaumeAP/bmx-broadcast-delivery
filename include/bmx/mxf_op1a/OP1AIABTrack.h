/*
 * Copyright (C) 2023, Dolby Laboratories
 * All Rights Reserved.
 *
 * Author: Markus Pfundstein
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 *     * Redistributions of source code must retain the above copyright notice,
 *       this list of conditions and the following disclaimer.
 *     * Redistributions in binary form must reproduce the above copyright
 *       notice, this list of conditions and the following disclaimer in the
 *       documentation and/or other materials provided with the distribution.
 *     * Neither the name of the British Broadcasting Corporation nor the names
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

#ifndef BMX_OP1A_IAB_TRACK_H_
#define BMX_OP1A_IAB_TRACK_H_

#include <bmx/essence_parser/IABEssenceParser.h>
#include <bmx/essence_parser/IMFIABConstraints.h>
#include <bmx/mxf_helper/IABMXFDescriptorHelper.h>
#include <bmx/mxf_op1a/OP1ATrack.h>

namespace bmx
{

// MCA Label Dictionary ID of the IAB Soundfield label (SMPTE ST 2067-201 Table 9)
static const UL IAB_SOUNDFIELD_DICT_ID = {0x06, 0x0e, 0x2b, 0x34, 0x04, 0x01, 0x01, 0x0d,
                                          0x03, 0x02, 0x02, 0x21, 0x00, 0x00, 0x00, 0x00};

// Immersive Audio Bitstream track with one IAFrame per edit unit. Frame wrapped (SMPTE RDD 60): each IAFrame in a
// variable size IAB Sound Element. Clip wrapped, in an IMF Track File only (SMPTE ST 2067-201): all IAFrames in a
// single IAB Sound Element.
class OP1AIABTrack : public OP1ATrack
{
public:
    OP1AIABTrack(OP1AFile *file, uint32_t track_index, uint32_t track_id, uint8_t track_type_number,
                 mxfRational frame_rate, EssenceType essence_type);
    virtual ~OP1AIABTrack();

public:
    void SetSamplingRate(Rational sampling_rate);
    void SetQuantizationBits(uint32_t bits);
    void SetChannelCount(uint32_t count); // default 0, not known

    // The label required by SMPTE ST 2067-201 5.10.2, for adding optional properties such as the spoken language.
    // Null when frame wrapped and before the file's header metadata is prepared.
    mxfpp::IABSoundfieldLabelSubDescriptor *GetIABSoundfieldLabel() const { return mIABSoundfieldLabel; }

protected:
    virtual void AddHeaderMetadata(mxfpp::HeaderMetadata *header_metadata, mxfpp::MaterialPackage *material_package,
                                   mxfpp::SourcePackage *file_source_package);
    virtual void PrepareWrite(uint8_t track_count);
    // Writes one frame. Throws a BMXException when the data is not exactly one well-formed frame (SMPTE RDD 60
    // 4.5.3), or when its FrameRate differs from the edit rate or its SampleRate or BitDepth from the descriptor's.
    // All frames written therefore share the three values (4.6). Clip-wrapped frames also follow IMFIABConstraints.
    virtual void WriteSamplesInt(const unsigned char *data, uint32_t size, uint32_t num_samples);

private:
    void CheckFrame(const unsigned char *data, uint32_t size);

private:
    IABMXFDescriptorHelper *mIABDescriptorHelper;
    IABEssenceParser mParser;
    IMFIABConstraints mIMFConstraints;
    mxfpp::IABSoundfieldLabelSubDescriptor *mIABSoundfieldLabel;
    int64_t mPosition;
};

}; // namespace bmx

#endif
