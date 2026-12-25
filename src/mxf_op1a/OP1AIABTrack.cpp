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

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <bmx/mxf_op1a/OP1AIABTrack.h>
#include <bmx/mxf_op1a/OP1AFile.h>
#include <bmx/MXFUtils.h>
#include <bmx/Utils.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace bmx;
using namespace mxfpp;

static const uint8_t IAB_ELEMENT_CW_LLEN = 8;

// The ConformsToSpecifications value of an IMF IAB Track File (SMPTE ST 2067-201 5.2)
static const mxfUL IMF_IAB_TRACK_FILE_LEVEL_0_LABEL = {0x06, 0x0e, 0x2b, 0x34, 0x04, 0x01, 0x01, 0x0d,
                                                       0x01, 0x01, 0x02, 0x01, 0x02, 0x00, 0x00, 0x00};

OP1AIABTrack::OP1AIABTrack(OP1AFile *file, uint32_t track_index, uint32_t track_id, uint8_t track_type_number,
                           mxfRational frame_rate, EssenceType essence_type)
    : OP1ATrack(file, track_index, track_id, track_type_number, frame_rate, essence_type)
{
    BMX_ASSERT(essence_type == IAB);

    // IAB Sound Element key, SMPTE RDD 60 Table 1 or SMPTE ST 2067-201 Table 2; the element count and number are
    // completed in PrepareWrite
    uint8_t element_type = (file->IsFrameWrapped() ? MXF_IAB_FRAME_WRAPPED_EE_TYPE : MXF_IAB_CLIP_WRAPPED_EE_TYPE);
    mEssenceElementKey = MXF_IAB_EE_K(0x01, element_type, 0x00);
    mTrackNumber = MXF_IAB_TRACK_NUM(0x01, element_type, 0x00);

    mIABDescriptorHelper = dynamic_cast<IABMXFDescriptorHelper *>(mDescriptorHelper);
    BMX_ASSERT(mIABDescriptorHelper);

    mIABSoundfieldLabel = 0;
    mPosition = 0;
}

OP1AIABTrack::~OP1AIABTrack() {}

void OP1AIABTrack::SetSamplingRate(Rational sampling_rate)
{
    mIABDescriptorHelper->SetSamplingRate(sampling_rate);
}

void OP1AIABTrack::SetQuantizationBits(uint32_t bits)
{
    mIABDescriptorHelper->SetQuantizationBits(bits);
}

void OP1AIABTrack::SetChannelCount(uint32_t count)
{
    mIABDescriptorHelper->SetChannelCount(count);
}

void OP1AIABTrack::AddHeaderMetadata(HeaderMetadata *header_metadata, MaterialPackage *material_package,
                                     SourcePackage *file_source_package)
{
    OP1ATrack::AddHeaderMetadata(header_metadata, material_package, file_source_package);

    if (mOP1AFile->IsClipWrapped()) {
        header_metadata->getPreface()->appendConformsToSpecifications(IMF_IAB_TRACK_FILE_LEVEL_0_LABEL);

        // SMPTE ST 2067-201 5.10
        mIABSoundfieldLabel = new IABSoundfieldLabelSubDescriptor(header_metadata);
        mIABSoundfieldLabel->setMCALinkID(generate_uuid());
        mIABSoundfieldLabel->setMCALabelDictionaryID(IAB_SOUNDFIELD_DICT_ID);
        mIABSoundfieldLabel->setMCATagSymbol("IAB");
        mIABSoundfieldLabel->setMCATagName("IAB");
        mDescriptorHelper->GetFileDescriptor()->appendSubDescriptors(mIABSoundfieldLabel);
    }
}

void OP1AIABTrack::PrepareWrite(uint8_t track_count)
{
    CompleteEssenceKeyAndTrackNum(track_count);

    if (mOP1AFile->IsFrameWrapped()) {
        mCPManager->RegisterVBESoundTrackElement(mTrackIndex, mEssenceElementKey);
    } else {
        mCPManager->RegisterSoundTrackElement(mTrackIndex, mEssenceElementKey, IAB_ELEMENT_CW_LLEN);
        // the index entries count the KL of the clip-wrapped element (SMPTE ST 2067-201 5.7.2)
        mIndexTable->SetIndexEntryOffset(mxfKey_extlen + IAB_ELEMENT_CW_LLEN);
    }
    mIndexTable->RegisterSoundTrackElement(mTrackIndex, false);
}

void OP1AIABTrack::WriteSamplesInt(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    BMX_CHECK(num_samples == 1);
    BMX_CHECK(data && size);

    CheckFrame(data, size);

    // before WriteSamples, which already uses the index entry when clip wrapped
    mIndexTable->AddIndexEntry(mTrackIndex, mPosition, 0, 0, 0x80, true, false);
    mCPManager->WriteSamples(mTrackIndex, data, size, num_samples);

    mPosition++;
}

void OP1AIABTrack::CheckFrame(const unsigned char *data, uint32_t size)
{
    // SMPTE RDD 60 4.5.3 and SMPTE ST 2067-201 5.4: an edit unit is exactly one frame
    uint32_t frame_size = mParser.ParseFrameSize(data, size);
    if (frame_size != size) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " is not exactly one Preamble and IAFrame: %u bytes given",
                       mPosition, size));
    }
    mParser.ParseFrameInfo(data, size);

    // one IAFrame fills one edit unit, so another rate would put the sound out of step with the other tracks
    Rational frame_rate = mParser.GetFrameRate();
    if (frame_rate != GetEditRate()) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has FrameRate %d/%d, the track edit rate is %d/%d", mPosition,
                       frame_rate.numerator, frame_rate.denominator, GetEditRate().numerator,
                       GetEditRate().denominator));
    }

    Rational sample_rate = mParser.GetSampleRate();
    uint32_t bit_depth = mParser.GetBitDepth();
    if (sample_rate != mIABDescriptorHelper->GetSamplingRate() ||
        bit_depth != mIABDescriptorHelper->GetQuantizationBits()) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has SampleRate %d/%d and BitDepth %u, the descriptor has "
                       "%d/%d and %u",
                       mPosition, sample_rate.numerator, sample_rate.denominator, bit_depth,
                       mIABDescriptorHelper->GetSamplingRate().numerator,
                       mIABDescriptorHelper->GetSamplingRate().denominator,
                       mIABDescriptorHelper->GetQuantizationBits()));
    }

    if (mOP1AFile->IsClipWrapped())
        mIMFConstraints.CheckFrame(data, mParser, mPosition);
}
