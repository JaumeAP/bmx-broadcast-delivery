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

OP1AIABTrack::OP1AIABTrack(OP1AFile *file, uint32_t track_index, uint32_t track_id, uint8_t track_type_number,
                           mxfRational frame_rate, EssenceType essence_type)
    : OP1ATrack(file, track_index, track_id, track_type_number, frame_rate, essence_type)
{
    BMX_ASSERT(essence_type == IAB);

    // Frame-Wrapped IAB Sound Element key (SMPTE RDD 60 Table 1); the element count and number are completed
    // in PrepareWrite
    mEssenceElementKey = MXF_IAB_EE_K(0x01, MXF_IAB_FRAME_WRAPPED_EE_TYPE, 0x00);
    mTrackNumber = MXF_IAB_TRACK_NUM(0x01, MXF_IAB_FRAME_WRAPPED_EE_TYPE, 0x00);

    mIABDescriptorHelper = dynamic_cast<IABDescriptorHelper *>(mDescriptorHelper);
    BMX_ASSERT(mIABDescriptorHelper);

    mPosition = 0;
    mIAFrameRate = g_Null_Rational;
    mIASampleRate = g_Null_Rational;
    mIABitDepth = 0;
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

void OP1AIABTrack::PrepareWrite(uint8_t track_count)
{
    CompleteEssenceKeyAndTrackNum(track_count);

    mCPManager->RegisterIABTrackElement(mTrackIndex, mEssenceElementKey);
    mIndexTable->RegisterIABTrackElement(mTrackIndex);
}

void OP1AIABTrack::WriteSamplesInt(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    BMX_CHECK(num_samples == 1);
    BMX_CHECK(data && size);

    CheckFrame(data, size);

    mCPManager->WriteSamples(mTrackIndex, data, size, num_samples);
    mIndexTable->AddIndexEntry(mTrackIndex, mPosition, 0, 0, 0x80, true, false);

    mPosition++;
}

void OP1AIABTrack::CheckFrame(const unsigned char *data, uint32_t size)
{
    // SMPTE RDD 60 4.5.3: the value of an IAB Sound Element is exactly one frame
    uint32_t frame_size = mParser.ParseFrameSize(data, size);
    if (frame_size != size) {
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " is not exactly one Preamble and IAFrame: %u bytes given",
                       mPosition, size));
    }
    mParser.ParseFrameInfo(data, size);

    Rational frame_rate = mParser.GetFrameRate();
    Rational sample_rate = mParser.GetSampleRate();
    uint32_t bit_depth = mParser.GetBitDepth();

    if (mPosition == 0) {
        mIAFrameRate = frame_rate;
        mIASampleRate = sample_rate;
        mIABitDepth = bit_depth;

        if (frame_rate != GetEditRate()) {
            // one IAFrame fills one edit unit, so another rate would put the sound out of step with the other tracks
            BMX_EXCEPTION(("IAFrame FrameRate %d/%d differs from the track edit rate %d/%d", frame_rate.numerator,
                           frame_rate.denominator, GetEditRate().numerator, GetEditRate().denominator));
        }
        if (sample_rate != mIABDescriptorHelper->GetSamplingRate() ||
            bit_depth != mIABDescriptorHelper->GetQuantizationBits()) {
            BMX_EXCEPTION(("IAFrame SampleRate %d/%d and BitDepth %u differ from the descriptor's %d/%d and %u",
                           sample_rate.numerator, sample_rate.denominator, bit_depth,
                           mIABDescriptorHelper->GetSamplingRate().numerator,
                           mIABDescriptorHelper->GetSamplingRate().denominator,
                           mIABDescriptorHelper->GetQuantizationBits()));
        }
    } else if (frame_rate != mIAFrameRate || sample_rate != mIASampleRate || bit_depth != mIABitDepth) {
        // SMPTE RDD 60 4.6: all IAFrames have the same FrameRate, BitDepth and SampleRate
        BMX_EXCEPTION(("IAB frame at position %" PRId64 " has FrameRate %d/%d, SampleRate %d/%d and BitDepth %u; "
                       "the first frame has %d/%d, %d/%d and %u",
                       mPosition, frame_rate.numerator, frame_rate.denominator, sample_rate.numerator,
                       sample_rate.denominator, bit_depth, mIAFrameRate.numerator, mIAFrameRate.denominator,
                       mIASampleRate.numerator, mIASampleRate.denominator, mIABitDepth));
    }
}
