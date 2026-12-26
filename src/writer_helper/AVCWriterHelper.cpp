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

#define __STDC_LIMIT_MACROS

#include <string.h>

#include <bmx/writer_helper/AVCWriterHelper.h>
#include <bmx/Utils.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace bmx;
using namespace mxfpp;

// MaxDpbFrames is limited to a maximum of 16
#define MAX_DPB_FRAMES 16

AVCWriterHelper::IndexedFrame::IndexedFrame()
{
    is_complete = false;
    is_decoded = false;
    position = 0;
    frame_type = UNKNOWN_FRAME_TYPE;
    pic_order_cnt = 0;
    decoded_frame_offset = 0;
    key_frame_offset = 0;
    temporal_offset = 0;
    flags = 0;
}

AVCWriterHelper::AVCWriterHelper()
{
    mDescriptorHelper = 0;
    mPosition = 0;
    mNextIndexedDecodedPos = 0;
    mNextIndexedPos = 0;
    mKeyFramePosition = -1;
    mIDRKeyFramePosition = -1;
    mDecodingDelay = 0;
    mBPictureCount = 0;
    mMaxBPictureCount = 0;
    mConstantBFrames = true;
    mPictureType = FRAME_PICTURE;
    mCodingType = FRAME_CODING;
    mClosedGOP = true;
    mGOPStartPosition = 0;
    mUnlimitedGOPSize = false;
    mMaxGOP = 0;
    mStartsWithIFrame = true;
    mIdenticalGOP = true;
    mFirstGOP = true;
    mMaxBitRate = 0;
    mCBGFrameSize = 0;
    mMaxNumRefFrames = 0;
    mSPSConstant = true;
    mSPSFirstAUOnly = false;
    mSPSEveryAU = false;
    mSPSGOPStart = false;
    mPPSConstant = true;
    mPPSFirstAUOnly = false;
    mPPSEveryAU = false;
    mPPSGOPStart = false;
}

AVCWriterHelper::~AVCWriterHelper() {}

void AVCWriterHelper::SetDescriptorHelper(AVCMXFDescriptorHelper *descriptor_helper)
{
    mDescriptorHelper = descriptor_helper;
}

void AVCWriterHelper::SetHeader(const unsigned char *data, uint32_t size)
{
    vector<NALReference> nals;
    mEssenceParser.ParseNALUnits(data, size, &nals);

    size_t i;
    for (i = 0; i < nals.size(); i++) {
        if (nals[i].type == SEQUENCE_PARAMETER_SET)
            SetSPS(nals[i].data, nals[i].size);
        else if (nals[i].type == PICTURE_PARAMETER_SET)
            SetPPS(nals[i].data, nals[i].size);
    }
}

void AVCWriterHelper::SetSPS(const unsigned char *data, uint32_t size)
{
    mEssenceParser.SetSPS(data, size);
}

void AVCWriterHelper::SetPPS(const unsigned char *data, uint32_t size)
{
    mEssenceParser.SetPPS(data, size);
}

void AVCWriterHelper::ProcessFrame(const unsigned char *data, uint32_t size)
{
    mEssenceParser.ParseFrameInfo2(data, ParsedFrameSize(size));

    int32_t pic_order_cnt;
    mEssenceParser.DecodePOC(&mPOCState, &pic_order_cnt);

    MPEGFrameType frame_type = mEssenceParser.GetFrameType();
    BMX_CHECK(frame_type != UNKNOWN_FRAME_TYPE);
    MPEGFrameType second_field_frame_type = mEssenceParser.GetSecondFieldFrameType();

    bool gop_start = (frame_type == I_FRAME);

    if (frame_type == B_FRAME) {
        mBPictureCount++;
        if (mBPictureCount > mMaxBPictureCount)
            mMaxBPictureCount = mBPictureCount;
    } else if (mBPictureCount > 0) {
        if (mBPictureCount != mMaxBPictureCount)
            mConstantBFrames = false;
        mBPictureCount = 0;
    }

    if (mEssenceParser.IsSeparateFieldPicture()) {
        if (second_field_frame_type == B_FRAME) {
            mBPictureCount++;
            if (mBPictureCount > mMaxBPictureCount)
                mMaxBPictureCount = mBPictureCount;
        } else if (mBPictureCount > 0) {
            if (mBPictureCount != mMaxBPictureCount)
                mConstantBFrames = false;
            mBPictureCount = 0;
        }
    }

    if (mPosition == 0) {
        if (mEssenceParser.IsFieldPicture())
            mPictureType = FIELD_PICTURE;
        else
            mPictureType = FRAME_PICTURE;
        if (mEssenceParser.IsFrameMBSOnly())
            mCodingType = FRAME_CODING;
        else if (mEssenceParser.IsSeparateFieldPicture())
            mCodingType = FIELD_CODING;
        else if (mEssenceParser.IsMBAdaptiveFFEncoding())
            mCodingType = MB_ADAPTIVE_FRAME_FIELD_CODING;
    } else {
        if (mPictureType == FRAME_PICTURE && mEssenceParser.IsFieldPicture())
            mPictureType = FRAME_OR_FIELD_PICTURE;
        else if (mPictureType == FIELD_PICTURE && !mEssenceParser.IsFieldPicture())
            mPictureType = FRAME_OR_FIELD_PICTURE;
        if (mCodingType == FRAME_CODING && mEssenceParser.IsFieldPicture())
            mCodingType = FRAME_FIELD_ENCODING;
        else if (mCodingType == FIELD_CODING && !mEssenceParser.IsFieldPicture())
            mCodingType = FRAME_FIELD_ENCODING;
        else if (mCodingType == MB_ADAPTIVE_FRAME_FIELD_CODING && mEssenceParser.IsFieldPicture())
            mCodingType = FRAME_FIELD_ENCODING;
        else if (mCodingType == FRAME_CODING && mEssenceParser.IsMBAdaptiveFFEncoding())
            mCodingType = MB_ADAPTIVE_FRAME_FIELD_CODING;
    }

    if (gop_start && !mEssenceParser.IsIDRFrame())
        mClosedGOP = false;

    // Note that there is a calculation in CompleteProcess as well
    if (gop_start && !mUnlimitedGOPSize) {
        int64_t gop_size = mPosition - mGOPStartPosition;
        if (mEssenceParser.IsSeparateFieldPicture())
            gop_size *= 2;

        if (gop_size > UINT16_MAX) {
            mUnlimitedGOPSize = true;
            mMaxGOP = 0;
        } else if (gop_size > mMaxGOP) {
            mMaxGOP = (uint16_t)gop_size;
        }
    }

    if (mPosition == 0 && !gop_start)
        mStartsWithIFrame = false;
    if (!mStartsWithIFrame && gop_start && mIdenticalGOP)
        mIdenticalGOP = false;

    if (mIdenticalGOP) {
        if (mFirstGOP && gop_start && mPosition > 0)
            mFirstGOP = false;

        if (mFirstGOP) {
            mGOPStructure.push_back(frame_type);
            if (mEssenceParser.IsSeparateFieldPicture())
                mGOPStructure.push_back(second_field_frame_type);

            if (mGOPStructure.size() >= 4096) {
                // GOP is so large that we don't care about identical GOP information
                mIdenticalGOP = false;
            }
        } else {
            size_t pos_in_gop = (gop_start ? 0 : (size_t)(mPosition - mGOPStartPosition));
            if (mEssenceParser.IsSeparateFieldPicture())
                pos_in_gop *= 2;

            if (pos_in_gop >= mGOPStructure.size() || mGOPStructure[pos_in_gop] != frame_type)
                mIdenticalGOP = false;
            if (mIdenticalGOP && mEssenceParser.IsSeparateFieldPicture() &&
                mGOPStructure[pos_in_gop + 1] != second_field_frame_type) {
                mIdenticalGOP = false;
            }
        }
    }

    if (mEssenceParser.GetMaxNumRefFrames() > mMaxNumRefFrames)
        mMaxNumRefFrames = mEssenceParser.GetMaxNumRefFrames();
    if (mEssenceParser.GetMaxBitRate() > mMaxBitRate)
        mMaxBitRate = mEssenceParser.GetMaxBitRate();

    if (mPosition == 0) {
        if (mEssenceParser.FrameHasActiveSPS()) {
            mSPSFirstAUOnly = true;
            mSPSEveryAU = true;
            mSPSGOPStart = gop_start;
        }

        if (mEssenceParser.FrameHasActivePPS()) {
            mPPSFirstAUOnly = true;
            mPPSEveryAU = true;
            mPPSGOPStart = gop_start;
        }
    } else {
        if (mEssenceParser.FrameHasActiveSPS()) {
            if (mSPSConstant && !mEssenceParser.IsActiveSPSDataConstant())
                mSPSConstant = false;
            mSPSFirstAUOnly = false;
        } else {
            mSPSEveryAU = false;
            if (gop_start)
                mSPSGOPStart = false;
        }

        if (mEssenceParser.FrameHasActivePPS()) {
            if (mPPSConstant && !mEssenceParser.IsActivePPSDataConstant())
                mPPSConstant = false;
            mPPSFirstAUOnly = false;
        } else {
            mPPSEveryAU = false;
            if (gop_start)
                mPPSGOPStart = false;
        }
    }

    if (mEssenceParser.IsSeparateFieldPicture()) {
        if (mEssenceParser.SecondFieldHasActiveSPS()) {
            if (mSPSConstant && !mEssenceParser.IsActiveSPSDataConstant())
                mSPSConstant = false;
            mSPSFirstAUOnly = false;
        } else {
            mSPSEveryAU = false;
        }

        if (mEssenceParser.SecondFieldHasActivePPS()) {
            if (mPPSConstant && !mEssenceParser.IsActivePPSDataConstant())
                mPPSConstant = false;
            mPPSFirstAUOnly = false;
        } else {
            mPPSEveryAU = false;
        }
    }

    uint8_t flags = 0x00;
    // TODO: check if an open-GOP can be a random access point
    // Decoding can start here with the parameter sets of this access unit, or with those of the first one while they do
    // not change (SMPTE ST 381-3 clause 10)
    if (mEssenceParser.IsIDRFrame() && (mEssenceParser.FrameHasActiveSPS() || mSPSConstant) &&
        (mEssenceParser.FrameHasActivePPS() || mPPSConstant)) {
        flags |= 1 << 7; // random access bit
    }
    if (mEssenceParser.FrameHasActiveSPS())
        flags |= 1 << 6; // sequence parameter set in stream
    // TODO: determine prediction directions (which can also effect the key frame offset...)
    if (frame_type == I_FRAME)
        flags |= 0 << 4;
    else if (frame_type == P_FRAME)
        flags |= 2 << 4; // naive setting - assume forward prediction
    else
        flags |= 3 << 4; // naive setting - assume forward and backward prediction
    // SMPTE ST 381-3 Table 11: an IDR picture, or a P or B picture that other pictures refer to
    if (mEssenceParser.IsIDRFrame() || (frame_type != I_FRAME && mEssenceParser.IsReferenceFrame()))
        flags |= 1 << 2;
    if (frame_type == I_FRAME)
        flags |= 0;
    else if (frame_type == P_FRAME)
        flags |= 2;
    else
        flags |= 3;

    if (mEssenceParser.IsIDRFrame()) {
        PopAllDecodedFrames();
    } else {
        while (mDecodedFrames.size() > MAX_DPB_FRAMES)
            PopDecodedFrame();
    }

    IndexedFrame indexed_frame;
    indexed_frame.position = mPosition;
    indexed_frame.pic_order_cnt = pic_order_cnt;
    indexed_frame.frame_type = frame_type;
    indexed_frame.flags = flags;
    mIndexedCodedFrames[mPosition] = indexed_frame;

    BMX_CHECK_M(mDecodedFrames.count(pic_order_cnt) == 0, ("Duplicate AVC pic order count value %d", pic_order_cnt));
    mDecodedFrames[pic_order_cnt] = mPosition;

    if (mEssenceParser.IsIDRFrame())
        mIDRKeyFramePosition = mPosition;

    if (mPosition == 0)
        mDescriptorHelper->UpdateFileDescriptor(&mEssenceParser);

    if (frame_type == I_FRAME)
        mGOPStartPosition = mPosition;
    mPosition++;
}

void AVCWriterHelper::CompleteProcess()
{
    PopAllDecodedFrames();

    if (!mUnlimitedGOPSize) {
        int64_t gop_size = mPosition - mGOPStartPosition;
        if (mEssenceParser.IsSeparateFieldPicture())
            gop_size *= 2;

        if (gop_size > UINT16_MAX) {
            mUnlimitedGOPSize = true;
            mMaxGOP = 0;
        } else if (gop_size > mMaxGOP) {
            mMaxGOP = (uint16_t)gop_size;
        }
    }

    CDCIEssenceDescriptor *cdci_descriptor =
        dynamic_cast<CDCIEssenceDescriptor *>(mDescriptorHelper->GetFileDescriptor());
    BMX_ASSERT(cdci_descriptor);

    if (!cdci_descriptor->haveFrameLayout()) {
        // TODO: not sure progressive/interlaced can be deduced from the coding parameters
        if (mPictureType == FRAME_PICTURE && mCodingType == FRAME_CODING)
            cdci_descriptor->setFrameLayout(MXF_FULL_FRAME);
        else
            cdci_descriptor->setFrameLayout(MXF_SEPARATE_FIELDS);
    }
    if (cdci_descriptor->getFrameLayout() == MXF_SEPARATE_FIELDS) {
        if (cdci_descriptor->haveStoredHeight())
            cdci_descriptor->setStoredHeight(cdci_descriptor->getStoredHeight() / 2);
        if (cdci_descriptor->haveDisplayHeight())
            cdci_descriptor->setDisplayHeight(cdci_descriptor->getDisplayHeight() / 2);
        if (cdci_descriptor->haveSampledHeight())
            cdci_descriptor->setSampledHeight(cdci_descriptor->getSampledHeight() / 2);
        // {42, 0} is progressive 1080 (ARD ZDF XDF); separate fields have a line for each field (SMPTE ST 377-1 G.2.12)
        if (cdci_descriptor->haveVideoLineMap() && cdci_descriptor->getVideoLineMapStruct().first == 42 &&
            cdci_descriptor->getVideoLineMapStruct().second == 0) {
            cdci_descriptor->setVideoLineMap(21, 584);
        }
    }
    if (mCBGFrameSize > 0)
        SetXAVCProperties(cdci_descriptor);
    if (!cdci_descriptor->haveVideoLineMap()) {
        // TODO: take signal standard into account
        if (cdci_descriptor->getFrameLayout() == MXF_FULL_FRAME) {
            cdci_descriptor->setVideoLineMap(1, 0);
        } else {
            int32_t height_factor = 1;
            if (cdci_descriptor->getFrameLayout() == MXF_MIXED_FIELDS ||
                cdci_descriptor->getFrameLayout() == MXF_SEGMENTED_FRAME) {
                height_factor = 2;
            }
            if (cdci_descriptor->haveDisplayHeight())
                cdci_descriptor->setVideoLineMap(
                    1, (int32_t)(cdci_descriptor->getDisplayHeight() / (uint32_t)height_factor + 1));
            else
                cdci_descriptor->setVideoLineMap(1, 0);
        }
    }

    AVCSubDescriptor *avc_sub_desc = dynamic_cast<AVCMXFDescriptorHelper *>(mDescriptorHelper)->GetAVCSubDescriptor();

    if (mMaxBPictureCount > 0) {
        avc_sub_desc->setAVCDecodingDelay(mDecodingDelay);
        if (!avc_sub_desc->haveAVCConstantBPictureFlag())
            avc_sub_desc->setAVCConstantBPictureFlag(mConstantBFrames);
    } else {
        avc_sub_desc->setAVCDecodingDelay(0);
    }
    if (mPictureType == FRAME_PICTURE && mCodingType == FRAME_CODING) {
        avc_sub_desc->setAVCCodedContentKind(MXF_AVC_PROGRESSIVE_FRAME_PICTURE);
    } else if (mPictureType == FIELD_PICTURE && mCodingType == FIELD_CODING) {
        avc_sub_desc->setAVCCodedContentKind(MXF_AVC_INTERLACED_FIELD_PICTURE);
    } else if (mPictureType == FRAME_PICTURE && mCodingType == MB_ADAPTIVE_FRAME_FIELD_CODING) {
        avc_sub_desc->setAVCCodedContentKind(MXF_AVC_INTERLACED_FRAME_PICTURE);
    } else if (mPictureType == FRAME_OR_FIELD_PICTURE &&
               (mCodingType == MB_ADAPTIVE_FRAME_FIELD_CODING || mCodingType == FRAME_FIELD_ENCODING)) {
        avc_sub_desc->setAVCCodedContentKind(MXF_AVC_INTERLACED_FRAME_AND_FIELD_PICTURE);
    } else {
        avc_sub_desc->setAVCCodedContentKind(MXF_AVC_UNKNOWN_CODED_CONTENT_TYPE);
    }
    avc_sub_desc->setAVCClosedGOPIndicator(mClosedGOP);
    avc_sub_desc->setAVCIdenticalGOPIndicator(mIdenticalGOP);
    avc_sub_desc->setAVCMaximumGOPSize(mMaxGOP);
    avc_sub_desc->setAVCMaximumBPictureCount(mMaxBPictureCount);
    if (mMaxBitRate > 0) {
        avc_sub_desc->setAVCMaximumBitrate(mMaxBitRate);
    } else if (mCBGFrameSize > 0) {
        // Without HRD parameters: the coded frame size x the rounded frame rate x 8 (SMPTE RDD 32 Table D.4 note)
        mxfRational rate = mDescriptorHelper->GetSampleRate();
        if (rate.numerator > 0 && rate.denominator > 0) {
            uint64_t rounded_rate =
                ((uint64_t)rate.numerator + (uint64_t)rate.denominator - 1) / (uint64_t)rate.denominator;
            uint64_t bit_rate = (uint64_t)mCBGFrameSize * rounded_rate * 8;
            if (bit_rate <= 0xffffffffULL)
                avc_sub_desc->setAVCMaximumBitrate((uint32_t)bit_rate);
        }
    }
    // avc_sub_desc->setAVCAverageBitrate(); // TODO
    avc_sub_desc->setAVCMaximumRefFrames(mMaxNumRefFrames);
    if (!avc_sub_desc->haveAVCSequenceParameterSetFlag())
        avc_sub_desc->setAVCSequenceParameterSetFlag(GetSPSFlag());
    if (!avc_sub_desc->haveAVCPictureParameterSetFlag())
        avc_sub_desc->setAVCPictureParameterSetFlag(GetPPSFlag());
    if (mCBGFrameSize > 0) {
        // SMPTE RDD 32 Table D.4: no B pictures is a constant number of them; the constancy of the parameter sets is
        // not stated (bit 7) in the XAVC 4K Intra profile
        avc_sub_desc->setAVCConstantBPictureFlag(true);
        if (cdci_descriptor->getStoredWidth() > 1920) {
            avc_sub_desc->setAVCSequenceParameterSetFlag(avc_sub_desc->getAVCSequenceParameterSetFlag() & 0x7f);
            avc_sub_desc->setAVCPictureParameterSetFlag(avc_sub_desc->getAVCPictureParameterSetFlag() & 0x7f);
        }
    }
}

void AVCWriterHelper::SetXAVCProperties(CDCIEssenceDescriptor *cdci_descriptor)
{
    // SMPTE RDD 32 Table D.3; a video line map and a signal standard that were set by an option are kept
    cdci_descriptor->setSampledWidth(cdci_descriptor->getDisplayWidth());
    cdci_descriptor->setSampledHeight(cdci_descriptor->getDisplayHeight());

    uint32_t width = cdci_descriptor->getStoredWidth();
    bool interlaced = (cdci_descriptor->getFrameLayout() == MXF_SEPARATE_FIELDS);
    if (!cdci_descriptor->haveSignalStandard()) {
        if (width > 1920)
            cdci_descriptor->setSignalStandard(MXF_SIGNAL_STANDARD_NONE);
        else if (width > 1280)
            cdci_descriptor->setSignalStandard(MXF_SIGNAL_STANDARD_SMPTE274M);
        else
            cdci_descriptor->setSignalStandard(MXF_SIGNAL_STANDARD_SMPTE296M);
    }
    if (!cdci_descriptor->haveVideoLineMap()) {
        if (interlaced)
            cdci_descriptor->setVideoLineMap(21, 584);
        else
            cdci_descriptor->setVideoLineMap(width > 1280 ? 42 : 26, 0);
    }

    // Table 2: the label of the class that the coded frame size of Table C.2 gives. Other sizes keep the unconstrained
    // label.
    static const struct
    {
        uint32_t width;
        uint32_t frame_size;
        uint8_t rp2027_class;
        bool is_50hz;
    } HD_OPERATING_POINTS[] = {
        {1280, 230912, 0x31, false}, {1280, 279040, 0x31, true},  {1440, 223232, 0x21, false},
        {1440, 271360, 0x21, true},  {1920, 462848, 0x31, false}, {1920, 559104, 0x31, true},
        {1920, 943104, 0x32, false}, {1920, 1134592, 0x32, true},
    };
    mxfRational rate = mDescriptorHelper->GetSampleRate();
    bool is_50hz = (rate == FRAME_RATE_25 || rate == FRAME_RATE_50);
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(HD_OPERATING_POINTS); i++) {
        if (HD_OPERATING_POINTS[i].width == width && HD_OPERATING_POINTS[i].frame_size == mCBGFrameSize &&
            HD_OPERATING_POINTS[i].is_50hz == is_50hz) {
            mxfUL label = MXF_CMDEF_L(AVCI_100_1080_60_I);
            label.octet7 = (HD_OPERATING_POINTS[i].rp2027_class == 0x32 ? 0x0d : 0x0a);
            label.octet14 = HD_OPERATING_POINTS[i].rp2027_class;
            // the interlaced formats have 25 or 29.97 frames per second
            bool interlaced_label = (interlaced && rate != FRAME_RATE_50 && rate != FRAME_RATE_5994);
            label.octet15 = (uint8_t)((width == 1280 ? 8 : interlaced_label ? 1 : 3) + (is_50hz ? 1 : 0));
            cdci_descriptor->setPictureEssenceCoding(label);
            break;
        }
    }
}

bool AVCWriterHelper::TakeCompleteIndexEntry(int64_t *position, int8_t *temporal_offset, int8_t *key_frame_offset,
                                             uint8_t *flags, MPEGFrameType *frame_type)
{
    if (mCompleteIndexedFrames.empty())
        return false;

    IndexedFrame complete_index = mCompleteIndexedFrames.front();
    mCompleteIndexedFrames.pop();

    SetIndexResult(complete_index, position, temporal_offset, key_frame_offset, flags, frame_type);

    return true;
}

void AVCWriterHelper::GetIncompleteIndexEntry(int64_t *position, int8_t *temporal_offset, int8_t *key_frame_offset,
                                              uint8_t *flags, MPEGFrameType *frame_type)
{
    int64_t current_pos = GetFramePosition();
    IndexedFrame incomplete_index;
    if (mIndexedCodedFrames.count(current_pos))
        incomplete_index = mIndexedCodedFrames[current_pos];
    else if (mIndexedDecodedFrames.count(current_pos))
        incomplete_index = mIndexedDecodedFrames[current_pos];
    else
        incomplete_index = mIncompleteIndexedFrames[current_pos];

    SetIndexResult(incomplete_index, position, temporal_offset, key_frame_offset, flags, frame_type);
}

void AVCWriterHelper::SetIndexResult(const IndexedFrame &indexed_frame, int64_t *position, int8_t *temporal_offset,
                                     int8_t *key_frame_offset, uint8_t *flags, MPEGFrameType *frame_type)
{
    *position = indexed_frame.position;
    *flags = indexed_frame.flags;
    if (indexed_frame.temporal_offset < INT8_MIN || indexed_frame.temporal_offset > INT8_MAX) {
        if (indexed_frame.temporal_offset < INT8_MIN)
            *temporal_offset = INT8_MIN;
        else
            *temporal_offset = INT8_MAX;
        *flags |= 1 << 3;
    } else {
        *temporal_offset = (int8_t)indexed_frame.temporal_offset;
    }
    if (indexed_frame.key_frame_offset < INT8_MIN) {
        *key_frame_offset = INT8_MIN;
        *flags |= 1 << 3;
    } else {
        *key_frame_offset = (int8_t)indexed_frame.key_frame_offset;
    }
    *frame_type = indexed_frame.frame_type;
}

void AVCWriterHelper::PopAllDecodedFrames()
{
    while (!mDecodedFrames.empty())
        PopDecodedFrame();
}

void AVCWriterHelper::PopDecodedFrame()
{
    int64_t decoded_pos = mPosition - (int64_t)mDecodedFrames.size();
    int64_t coded_pos = mDecodedFrames.begin()->second;

    int64_t decoding_delay = coded_pos - decoded_pos;
    // AVC Decoding Delay is decoded pictures in number of access units
    if ((mEssenceParser.IsSeparateFieldPicture()))
        decoding_delay *= 2;

    if (decoding_delay > (int64_t)mDecodingDelay)
        mDecodingDelay = (uint8_t)decoding_delay;

    mIndexedDecodedFrames[coded_pos] = mIndexedCodedFrames[coded_pos];
    mIndexedCodedFrames.erase(coded_pos);
    IndexedFrame &indexed_dec_frame = mIndexedDecodedFrames[coded_pos];
    if (indexed_dec_frame.frame_type == I_FRAME) {
        indexed_dec_frame.key_frame_offset = 0;
        mKeyFramePosition = coded_pos;
    } else if (mKeyFramePosition >= 0) {
        indexed_dec_frame.key_frame_offset = mKeyFramePosition - coded_pos;
    } else if (mIDRKeyFramePosition >= 0 && mIDRKeyFramePosition <= coded_pos &&
               (mKeyFramePosition < 0 || mIDRKeyFramePosition >= mKeyFramePosition)) {
        // This first IDR frame is a key frame because it occurs before this frame in coded order
        // and the frame can't reference / require frames before that
        indexed_dec_frame.key_frame_offset = mIDRKeyFramePosition - coded_pos;
        // B-frame can only have backward prediction
        if (indexed_dec_frame.frame_type == B_FRAME)
            indexed_dec_frame.flags &= 0xdf;
    } else {
        // There is no key frame before this frame in coded order
        indexed_dec_frame.key_frame_offset = (int64_t)INT32_MIN - 1;
    }
    indexed_dec_frame.decoded_frame_offset = decoded_pos - coded_pos;
    if (indexed_dec_frame.decoded_frame_offset == 0)
        indexed_dec_frame.is_complete = true;
    indexed_dec_frame.is_decoded = true;

    while (!mIndexedDecodedFrames.empty() && mIndexedDecodedFrames.begin()->first == mNextIndexedDecodedPos &&
           mIndexedDecodedFrames.begin()->second.is_decoded) {
        if (mIncompleteIndexedFrames.count(mNextIndexedDecodedPos)) {
            IndexedFrame &forward_frame = mIncompleteIndexedFrames[mNextIndexedDecodedPos];
            mIndexedDecodedFrames[mNextIndexedDecodedPos].temporal_offset = forward_frame.temporal_offset;
            mIndexedDecodedFrames[mNextIndexedDecodedPos].is_complete = true;
        }
        mIncompleteIndexedFrames[mNextIndexedDecodedPos] = mIndexedDecodedFrames[mNextIndexedDecodedPos];
        mIndexedDecodedFrames.erase(mIndexedDecodedFrames.begin());

        IndexedFrame &indexed_frame = mIncompleteIndexedFrames[mNextIndexedDecodedPos];
        if (indexed_frame.decoded_frame_offset != 0) {
            int64_t decode_pos = mNextIndexedDecodedPos + indexed_frame.decoded_frame_offset;
            if (mIncompleteIndexedFrames.count(decode_pos)) {
                mIncompleteIndexedFrames[decode_pos].temporal_offset = -indexed_frame.decoded_frame_offset;
                mIncompleteIndexedFrames[decode_pos].is_complete = true;
            } else {
                IndexedFrame forward_frame;
                forward_frame.temporal_offset = -indexed_frame.decoded_frame_offset;
                mIncompleteIndexedFrames[decode_pos] = forward_frame;
            }
        }

        mNextIndexedDecodedPos++;
    }

    while (!mIncompleteIndexedFrames.empty() && mIncompleteIndexedFrames.begin()->first == mNextIndexedPos &&
           mIncompleteIndexedFrames.begin()->second.is_complete) {
        IndexedFrame &indexed_frame = mIncompleteIndexedFrames.begin()->second;
        if (indexed_frame.frame_type == I_FRAME && indexed_frame.temporal_offset == 0)
            indexed_frame.flags |= 1 << 7; // random access bit

        mCompleteIndexedFrames.push(indexed_frame);
        mIncompleteIndexedFrames.erase(mIncompleteIndexedFrames.begin());

        mNextIndexedPos++;
    }

    mDecodedFrames.erase(mDecodedFrames.begin());
}

void AVCWriterHelper::SetCBGFrameSize(uint32_t size)
{
    mCBGFrameSize = size;
}

void AVCWriterHelper::GetCodedFrameSize(const unsigned char *data, uint32_t size, uint32_t *slices_offset,
                                        uint32_t *coded_size)
{
    vector<NALReference> nals;
    mEssenceParser.ParseNALUnits(data, size, &nals);

    bool have_slice = false;
    *slices_offset = 0;
    *coded_size = 0;
    size_t i;
    vector<uint32_t> starts(nals.size());
    for (i = 0; i < nals.size(); i++) {
        starts[i] = (uint32_t)(nals[i].data - data) - 3;
        if (starts[i] > 0 && data[starts[i] - 1] == 0x00)
            starts[i]--; // the zero_byte of the start code
    }
    for (i = 0; i < nals.size(); i++) {
        bool is_slice = (nals[i].type >= CODED_SLICE_NON_IDR_PICT && nals[i].type <= CODED_SLICE_IDR_PICT);
        if (is_slice && !have_slice) {
            have_slice = true;
            *slices_offset = starts[i];
        }
        uint32_t end = (i + 1 < nals.size() ? starts[i + 1] : size);
        if (have_slice && (is_slice || nals[i].type == FILLER))
            *coded_size += end - starts[i];
    }
    BMX_CHECK_M(have_slice, ("AVC frame without slice data"));
}

uint8_t AVCWriterHelper::GetSPSFlag() const
{
    uint8_t flag = 0;
    if (mSPSConstant)
        flag |= 1 << 7;

    if (mSPSEveryAU)
        flag |= 2 << 4;
    else if (mSPSGOPStart)
        flag |= 3 << 4;
    else if (mSPSFirstAUOnly)
        flag |= 1 << 4;

    return flag;
}

uint8_t AVCWriterHelper::GetPPSFlag() const
{
    uint8_t flag = 0;
    if (mPPSConstant)
        flag |= 1 << 7;

    if (mPPSEveryAU)
        flag |= 2 << 4;
    else if (mPPSGOPStart)
        flag |= 3 << 4;
    else if (mPPSFirstAUOnly)
        flag |= 1 << 4;

    return flag;
}
