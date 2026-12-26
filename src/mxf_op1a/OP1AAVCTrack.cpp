/*
 * Copyright (C) 2015, British Broadcasting Corporation
 * All Rights Reserved.
 *
 * Author: Philip de Nier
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

#include <string.h>

#include <bmx/mxf_op1a/OP1AAVCTrack.h>
#include <bmx/mxf_op1a/OP1AFile.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace bmx;
using namespace mxfpp;

static const mxfKey VIDEO_ELEMENT_KEY = MXF_MPEG_PICT_EE_K(0x01, MXF_MPEG_PICT_FRAME_WRAPPED_EE_TYPE, 0x00);

OP1AAVCTrack::OP1AAVCTrack(OP1AFile *file, uint32_t track_index, uint32_t track_id, uint8_t track_type_number,
                           mxfRational frame_rate, EssenceType essence_type)
    : OP1APictureTrack(file, track_index, track_id, track_type_number, frame_rate, essence_type)
{
    mTrackNumber = MXF_MPEG_PICT_TRACK_NUM(0x01, MXF_MPEG_PICT_FRAME_WRAPPED_EE_TYPE, 0x00);
    mEssenceElementKey = VIDEO_ELEMENT_KEY;
    mWriterHelper.SetDescriptorHelper(dynamic_cast<AVCMXFDescriptorHelper *>(mDescriptorHelper));
    mCBGFrameSize = 0;
    mCBGHeaderSize = UINT32_MAX;

    log_warn("AVC support is work-in-progress\n");
}

OP1AAVCTrack::~OP1AAVCTrack() {}

void OP1AAVCTrack::SetHeader(const unsigned char *data, uint32_t size)
{
    mWriterHelper.SetHeader(data, size);
}

void OP1AAVCTrack::SetSPS(const unsigned char *data, uint32_t size)
{
    mWriterHelper.SetSPS(data, size);
}

void OP1AAVCTrack::SetPPS(const unsigned char *data, uint32_t size)
{
    mWriterHelper.SetPPS(data, size);
}

void OP1AAVCTrack::SetCBGFrameSize(uint32_t size)
{
    mCBGFrameSize = size;
    mWriterHelper.SetCBGFrameSize(size);
}

void OP1AAVCTrack::PrepareWrite(uint8_t track_count)
{
    CompleteEssenceKeyAndTrackNum(track_count);

    bool is_cbe = (mCBGFrameSize > 0);
    mCPManager->RegisterPictureTrackElement(mTrackIndex, mEssenceElementKey, is_cbe);
    mIndexTable->RegisterPictureTrackElement(mTrackIndex, is_cbe, !is_cbe);
}

void OP1AAVCTrack::WriteSamplesInt(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    BMX_CHECK(num_samples == 1);
    BMX_CHECK(data && size);

    mWriterHelper.ProcessFrame(data, size);

    if (mCBGFrameSize > 0) {
        // the index table is CBE, so no index entries are written
        WriteCBGFrame(data, size);

        int64_t position;
        int8_t temporal_offset;
        int8_t key_frame_offset;
        uint8_t flags;
        MPEGFrameType frame_type;
        while (
            mWriterHelper.TakeCompleteIndexEntry(&position, &temporal_offset, &key_frame_offset, &flags, &frame_type)) {
        }
        return;
    }

    // update previous index entries and get the current index

    bool require_update = true;
    int64_t position = -1;
    int8_t temporal_offset;
    int8_t key_frame_offset;
    uint8_t flags;
    MPEGFrameType frame_type;
    while (mWriterHelper.TakeCompleteIndexEntry(&position, &temporal_offset, &key_frame_offset, &flags, &frame_type)) {
        if (position == mWriterHelper.GetFramePosition()) {
            require_update = false;
            break;
        }
        mIndexTable->UpdateIndexEntry(mTrackIndex, position, temporal_offset, key_frame_offset, flags);
    }
    if (require_update)
        mWriterHelper.GetIncompleteIndexEntry(&position, &temporal_offset, &key_frame_offset, &flags, &frame_type);

    // write frame and add index entry

    mCPManager->WriteSamples(mTrackIndex, data, size, num_samples);
    mIndexTable->AddIndexEntry(mTrackIndex, position, temporal_offset, key_frame_offset, flags, frame_type == I_FRAME,
                               require_update);
}

void OP1AAVCTrack::WriteCBGFrame(const unsigned char *data, uint32_t size)
{
    // The coded frame size is "the total length of the slice data and the padding bytes" (SMPTE RDD 32 C.1.1), so the
    // other NAL units are counted apart, and those before the first slice are padded to a constant size too.
    uint32_t slices_offset, coded_size;
    mWriterHelper.GetCodedFrameSize(data, size, &slices_offset, &coded_size);
    uint32_t header_size = size - coded_size;

    BMX_CHECK_M(coded_size <= mCBGFrameSize,
                ("AVC coded frame size %u exceeds the CBG coded frame size %u", coded_size, mCBGFrameSize));
    if (mCBGHeaderSize == UINT32_MAX) // the first frame
        mCBGHeaderSize = (header_size + 511) / 512 * 512;
    BMX_CHECK_M(
        header_size <= mCBGHeaderSize,
        ("AVC frame with %u bytes of headers, the CBG picture element has space for %u", header_size, mCBGHeaderSize));

    // Annex B trailing_zero_8bits after the headers
    mCBGHeaderPadding.assign(mCBGHeaderSize - header_size, 0);

    // A filler data NAL unit after the slices (ITU-T H.264 7.3.2.7: start code, NAL header 0x0c, 0xff bytes,
    // rbsp_trailing_bits 0x80). A gap too small for one (under 6 bytes) is filled with Annex B trailing_zero_8bits.
    uint32_t gap = mCBGFrameSize - coded_size;
    mCBGPadding.assign(gap, gap >= 6 ? 0xff : 0x00);
    if (gap >= 6) {
        static const unsigned char FILLER_NAL_START[5] = {0x00, 0x00, 0x00, 0x01, 0x0c};
        memcpy(&mCBGPadding[0], FILLER_NAL_START, sizeof(FILLER_NAL_START));
        mCBGPadding[gap - 1] = 0x80;
    }

    CDataBuffer data_array[4];
    uint32_t count = 0;
    if (slices_offset > 0) {
        data_array[count].data = (unsigned char *)data;
        data_array[count++].size = slices_offset;
    }
    if (!mCBGHeaderPadding.empty()) {
        data_array[count].data = &mCBGHeaderPadding[0];
        data_array[count++].size = (uint32_t)mCBGHeaderPadding.size();
    }
    data_array[count].data = (unsigned char *)&data[slices_offset];
    data_array[count++].size = size - slices_offset;
    if (gap > 0) {
        data_array[count].data = &mCBGPadding[0];
        data_array[count++].size = gap;
    }
    mCPManager->WriteSample(mTrackIndex, data_array, count);
}

void OP1AAVCTrack::CompleteWrite()
{
    mWriterHelper.CompleteProcess();

    int64_t position;
    int8_t temporal_offset;
    int8_t key_frame_offset;
    uint8_t flags;
    MPEGFrameType frame_type;
    while (mWriterHelper.TakeCompleteIndexEntry(&position, &temporal_offset, &key_frame_offset, &flags, &frame_type)) {
        if (mCBGFrameSize == 0)
            mIndexTable->UpdateIndexEntry(mTrackIndex, position, temporal_offset, key_frame_offset, flags);
    }
}
