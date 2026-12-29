/*
 * Copyright (C) 2011, British Broadcasting Corporation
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

#include <bmx/clip_writer/ClipWriterTrack.h>
#include "ClipWriterTracks.h"
#include <bmx/as02/AS02PictureTrack.h>
#include <bmx/as02/AS02DVTrack.h>
#include <bmx/as02/AS02UncTrack.h>
#include <bmx/as02/AS02D10Track.h>
#include <bmx/as02/AS02MPEG2LGTrack.h>
#include <bmx/as02/AS02AVCITrack.h>
#include <bmx/as02/AS02PCMTrack.h>
#include <bmx/mxf_op1a/OP1APictureTrack.h>
#include <bmx/mxf_op1a/OP1ADVTrack.h>
#include <bmx/mxf_op1a/OP1AUncTrack.h>
#include <bmx/mxf_op1a/OP1AD10Track.h>
#include <bmx/mxf_op1a/OP1AMPEG2LGTrack.h>
#include <bmx/mxf_op1a/OP1AAVCITrack.h>
#include <bmx/mxf_op1a/OP1AAVCTrack.h>
#include <bmx/mxf_op1a/OP1APCMTrack.h>
#include <bmx/mxf_op1a/OP1AIABTrack.h>
#include <bmx/mxf_op1a/OP1ADataTrack.h>
#include <bmx/mxf_op1a/OP1ARDD36Track.h>
#include <bmx/mxf_op1a/OP1AVC2Track.h>
#include <bmx/mxf_op1a/OP1AXMLTrack.h>
#include <bmx/mxf_op1a/OP1ATimedTextTrack.h>
#include <bmx/avid_mxf/AvidPictureTrack.h>
#include <bmx/avid_mxf/AvidDVTrack.h>
#include <bmx/avid_mxf/AvidD10Track.h>
#include <bmx/avid_mxf/AvidMPEG2LGTrack.h>
#include <bmx/avid_mxf/AvidMJPEGTrack.h>
#include <bmx/avid_mxf/AvidVC3Track.h>
#include <bmx/avid_mxf/AvidAVCITrack.h>
#include <bmx/avid_mxf/AvidUncTrack.h>
#include <bmx/avid_mxf/AvidAlphaTrack.h>
#include <bmx/avid_mxf/AvidPCMTrack.h>
#include <bmx/d10_mxf/D10MPEGTrack.h>
#include <bmx/d10_mxf/D10PCMTrack.h>
#include <bmx/d10_mxf/D10XMLTrack.h>
#include <bmx/rdd9_mxf/RDD9MPEG2LGTrack.h>
#include <bmx/rdd9_mxf/RDD9PCMTrack.h>
#include <bmx/rdd9_mxf/RDD9DataTrack.h>
#include <bmx/rdd9_mxf/RDD9XMLTrack.h>
#include <bmx/MXFUtils.h>
#include <bmx/Utils.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace mxfpp;
using namespace bmx;

bool ClipWriterTrack::IsSupported(ClipWriterType clip_type, EssenceType essence_type, Rational sample_rate)
{
    switch (clip_type) {
        case CW_AS02_CLIP_TYPE:
            return AS02Track::IsSupported(essence_type, sample_rate);
        case CW_OP1A_CLIP_TYPE:
            return OP1ATrack::IsSupported(essence_type, sample_rate);
        case CW_AVID_CLIP_TYPE:
            return AvidTrack::IsSupported(essence_type, sample_rate);
        case CW_D10_CLIP_TYPE:
            return D10Track::IsSupported(essence_type, sample_rate);
        case CW_RDD9_CLIP_TYPE:
            return RDD9Track::IsSupported(essence_type, sample_rate);
        case CW_WAVE_CLIP_TYPE:
            return essence_type == WAVE_PCM;
        case CW_UNKNOWN_CLIP_TYPE:
            break;
    }

    return false;
}

ClipWriterTrack::ClipWriterTrack(ClipWriterType clip_type, EssenceType essence_type)
    : mClipType(clip_type), mEssenceType(essence_type)
{}

ClipWriterTrack::~ClipWriterTrack() {}

void ClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    (void)track_number;
}

MXFDescriptorHelper *ClipWriterTrack::GetMXFDescriptorHelper()
{
    return 0;
}

void ClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    (void)aspect_ratio;
}

void ClipWriterTrack::SetComponentDepth(uint32_t depth)
{
    (void)depth;
}

void ClipWriterTrack::SetAVCIMode(AVCIMode mode)
{
    (void)mode;
}

void ClipWriterTrack::SetAVCIHeader(const unsigned char *data, uint32_t size)
{
    (void)data;
    (void)size;
}

void ClipWriterTrack::SetReplaceAVCIHeader(bool enable)
{
    (void)enable;
}

void ClipWriterTrack::SetUseAVCSubDescriptor(bool enable)
{
    (void)enable;
}

void ClipWriterTrack::SetAVCCBGFrameSize(uint32_t size)
{
    (void)size;
    BMX_EXCEPTION(("AVC Intra CBG requires an OP-1A AVC track"));
}

void ClipWriterTrack::SetAFD(uint8_t afd)
{
    (void)afd;
}

void ClipWriterTrack::SetInputHeight(uint32_t height)
{
    (void)height;
}

void ClipWriterTrack::SetVC2ModeFlags(int flags)
{
    (void)flags;
}

void ClipWriterTrack::SetAES3Mapping(bool enable)
{
    (void)enable;
}

void ClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    (void)sampling_rate;
}

void ClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    (void)bits;
}

void ClipWriterTrack::SetChannelCount(uint32_t count)
{
    (void)count;
}

void ClipWriterTrack::SetAES3NonAudio(uint32_t word_length)
{
    (void)word_length;
    // Writing these as PCM would mislabel the data: refuse instead.
    BMX_EXCEPTION(("AES3 non-audio is only supported for OP-1A and RDD 9 clips"));
}

void ClipWriterTrack::SetSoundEssenceCoding(mxfUL label)
{
    (void)label;
    BMX_EXCEPTION(("Sound essence coding is only supported for OP-1A clips"));
}

void ClipWriterTrack::SetLocked(bool locked)
{
    (void)locked;
}

void ClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    (void)level;
}

void ClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    (void)dial_norm;
}

void ClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    (void)offset;
}

void ClipWriterTrack::SetChannelAssignment(UL label)
{
    (void)label;
}

AudioChannelLabelSubDescriptor *ClipWriterTrack::AddAudioChannelLabel(AudioChannelLabelSubDescriptor *copy_from)
{
    (void)copy_from;
    return 0;
}

SoundfieldGroupLabelSubDescriptor *
ClipWriterTrack::AddSoundfieldGroupLabel(SoundfieldGroupLabelSubDescriptor *copy_from)
{
    (void)copy_from;
    return 0;
}

GroupOfSoundfieldGroupsLabelSubDescriptor *
ClipWriterTrack::AddGroupOfSoundfieldGroupLabel(GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from)
{
    (void)copy_from;
    return 0;
}

ADMSoundfieldGroupLabelSubDescriptor *
ClipWriterTrack::AddADMSoundfieldGroupLabel(ADMSoundfieldGroupLabelSubDescriptor *copy_from)
{
    (void)copy_from;
    return 0;
}

void ClipWriterTrack::AddADMAudioID(const WaveCHNA::AudioID &audio_id)
{
    (void)audio_id;
}

void ClipWriterTrack::AddWaveChunkReference(uint32_t stream_id)
{
    (void)stream_id;
}

void ClipWriterTrack::SetConstantDataSize(uint32_t size)
{
    (void)size;
}

void ClipWriterTrack::SetMaxDataSize(uint32_t size)
{
    (void)size;
}

void ClipWriterTrack::SetXMLSource(const string &filename)
{
    (void)filename;
}

void ClipWriterTrack::SetXMLSchemeId(UL id)
{
    (void)id;
}

void ClipWriterTrack::SetXMLLanguageCode(const string &code)
{
    (void)code;
}

void ClipWriterTrack::SetTimedTextSource(const TimedTextManifest *manifest)
{
    (void)manifest;
}

void ClipWriterTrack::SetTimedTextResourceProvider(TimedTextMXFResourceProvider *provider)
{
    delete provider;
}

void ClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    (void)data;
    (void)size;
    (void)num_samples;
    BMX_ASSERT(false);
}

bool ClipWriterTrack::IsPicture() const
{
    return false;
}

uint32_t ClipWriterTrack::GetSampleSize() const
{
    return 0;
}

uint32_t ClipWriterTrack::GetInputSampleSize() const
{
    return GetSampleSize();
}

uint32_t ClipWriterTrack::GetAVCISampleWithoutHeaderSize() const
{
    return 0;
}

bool ClipWriterTrack::IsSingleField() const
{
    return false;
}

vector<uint32_t> ClipWriterTrack::GetShiftedSampleSequence() const
{
    return vector<uint32_t>(1, 1);
}

uint32_t ClipWriterTrack::GetChannelCount() const
{
    return 0;
}

int64_t ClipWriterTrack::GetDuration() const
{
    return 0;
}

int64_t ClipWriterTrack::GetContainerDuration() const
{
    return 0;
}

AS02ClipWriterTrack::AS02ClipWriterTrack(EssenceType essence_type, AS02Track *track)
    : ClipWriterTrack(CW_AS02_CLIP_TYPE, essence_type), mTrack(track)
{}

void AS02ClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    mTrack->SetOutputTrackNumber(track_number);
}

MXFDescriptorHelper *AS02ClipWriterTrack::GetMXFDescriptorHelper()
{
    return mTrack->GetMXFDescriptorHelper();
}

void AS02ClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    AS02PictureTrack *pict_track = dynamic_cast<AS02PictureTrack *>(mTrack);
    if (pict_track)
        pict_track->SetAspectRatio(aspect_ratio);
}

void AS02ClipWriterTrack::SetComponentDepth(uint32_t depth)
{
    AS02DVTrack *dv_track = dynamic_cast<AS02DVTrack *>(mTrack);
    AS02UncTrack *unc_track = dynamic_cast<AS02UncTrack *>(mTrack);
    if (dv_track)
        dv_track->SetComponentDepth(depth);
    else if (unc_track)
        unc_track->SetComponentDepth(depth);
}

void AS02ClipWriterTrack::SetAVCIMode(AVCIMode mode)
{
    AS02AVCITrack *avci_track = dynamic_cast<AS02AVCITrack *>(mTrack);
    if (avci_track) {
        switch (mode) {
            case AVCI_PASS_MODE:
            case AVCI_FIRST_OR_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(AS02_AVCI_FIRST_OR_ALL_FRAME_HEADER_MODE);
                break;
            case AVCI_FIRST_FRAME_HEADER_MODE:
                avci_track->SetMode(AS02_AVCI_FIRST_FRAME_HEADER_MODE);
                break;
            case AVCI_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(AS02_AVCI_ALL_FRAME_HEADER_MODE);
                break;
            default:
                log_warn("AVCI mode %d not supported\n", mode);
                break;
        }
    }
}

void AS02ClipWriterTrack::SetAVCIHeader(const unsigned char *data, uint32_t size)
{
    AS02AVCITrack *avci_track = dynamic_cast<AS02AVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetHeader(data, size);
}

void AS02ClipWriterTrack::SetUseAVCSubDescriptor(bool enable)
{
    AS02AVCITrack *avci_track = dynamic_cast<AS02AVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetUseAVCSubDescriptor(enable);
}

void AS02ClipWriterTrack::SetAFD(uint8_t afd)
{
    AS02PictureTrack *picture_track = dynamic_cast<AS02PictureTrack *>(mTrack);
    if (picture_track)
        picture_track->SetAFD(afd);
}

void AS02ClipWriterTrack::SetInputHeight(uint32_t height)
{
    AS02UncTrack *unc_track = dynamic_cast<AS02UncTrack *>(mTrack);
    if (unc_track)
        unc_track->SetInputHeight(height);
}

void AS02ClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSamplingRate(sampling_rate);
}

void AS02ClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetQuantizationBits(bits);
}

void AS02ClipWriterTrack::SetChannelCount(uint32_t count)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelCount(count);
}

void AS02ClipWriterTrack::SetLocked(bool locked)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetLocked(locked);
}

void AS02ClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAudioRefLevel(level);
}

void AS02ClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetDialNorm(dial_norm);
}

void AS02ClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSequenceOffset(offset);
}

void AS02ClipWriterTrack::SetChannelAssignment(UL label)
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelAssignment(label);
}

void AS02ClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool AS02ClipWriterTrack::IsPicture() const
{
    return mTrack->IsPicture();
}

uint32_t AS02ClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

uint32_t AS02ClipWriterTrack::GetAVCISampleWithoutHeaderSize() const
{
    AS02AVCITrack *avci_track = dynamic_cast<AS02AVCITrack *>(mTrack);
    if (avci_track)
        return avci_track->GetSampleWithoutHeaderSize();
    return ClipWriterTrack::GetAVCISampleWithoutHeaderSize();
}

vector<uint32_t> AS02ClipWriterTrack::GetShiftedSampleSequence() const
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetShiftedSampleSequence();
    return ClipWriterTrack::GetShiftedSampleSequence();
}

uint32_t AS02ClipWriterTrack::GetChannelCount() const
{
    AS02PCMTrack *pcm_track = dynamic_cast<AS02PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetChannelCount();
    return ClipWriterTrack::GetChannelCount();
}

int64_t AS02ClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t AS02ClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetContainerDuration();
}

OP1AClipWriterTrack::OP1AClipWriterTrack(EssenceType essence_type, OP1ATrack *track)
    : ClipWriterTrack(CW_OP1A_CLIP_TYPE, essence_type), mTrack(track)
{}

void OP1AClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    mTrack->SetOutputTrackNumber(track_number);
}

MXFDescriptorHelper *OP1AClipWriterTrack::GetMXFDescriptorHelper()
{
    return mTrack->GetMXFDescriptorHelper();
}

void OP1AClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    OP1APictureTrack *pict_track = dynamic_cast<OP1APictureTrack *>(mTrack);
    if (pict_track)
        pict_track->SetAspectRatio(aspect_ratio);
}

void OP1AClipWriterTrack::SetComponentDepth(uint32_t depth)
{
    OP1ADVTrack *dv_track = dynamic_cast<OP1ADVTrack *>(mTrack);
    OP1AUncTrack *unc_track = dynamic_cast<OP1AUncTrack *>(mTrack);
    OP1ARDD36Track *rdd36_track = dynamic_cast<OP1ARDD36Track *>(mTrack);
    if (dv_track)
        dv_track->SetComponentDepth(depth);
    else if (unc_track)
        unc_track->SetComponentDepth(depth);
    else if (rdd36_track)
        rdd36_track->SetComponentDepth(depth);
}

void OP1AClipWriterTrack::SetAVCIMode(AVCIMode mode)
{
    OP1AAVCITrack *avci_track = dynamic_cast<OP1AAVCITrack *>(mTrack);
    if (avci_track) {
        switch (mode) {
            case AVCI_PASS_MODE:
            case AVCI_FIRST_OR_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(OP1A_AVCI_FIRST_OR_ALL_FRAME_HEADER_MODE);
                break;
            case AVCI_FIRST_FRAME_HEADER_MODE:
                avci_track->SetMode(OP1A_AVCI_FIRST_FRAME_HEADER_MODE);
                break;
            case AVCI_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(OP1A_AVCI_ALL_FRAME_HEADER_MODE);
                break;
            case AVCI_NO_OR_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(OP1A_AVCI_NO_OR_ALL_FRAME_HEADER_MODE);
                break;
            case AVCI_NO_FRAME_HEADER_MODE:
                avci_track->SetMode(OP1A_AVCI_NO_FRAME_HEADER_MODE);
                break;
            default:
                log_warn("AVCI mode %d not supported\n", mode);
                break;
        }
    }
}

void OP1AClipWriterTrack::SetAVCIHeader(const unsigned char *data, uint32_t size)
{
    OP1AAVCITrack *avci_track = dynamic_cast<OP1AAVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetHeader(data, size);
}

void OP1AClipWriterTrack::SetReplaceAVCIHeader(bool enable)
{
    OP1AAVCITrack *avci_track = dynamic_cast<OP1AAVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetReplaceHeader(enable);
}

void OP1AClipWriterTrack::SetUseAVCSubDescriptor(bool enable)
{
    OP1AAVCITrack *avci_track = dynamic_cast<OP1AAVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetUseAVCSubDescriptor(enable);
}

void OP1AClipWriterTrack::SetAFD(uint8_t afd)
{
    OP1APictureTrack *picture_track = dynamic_cast<OP1APictureTrack *>(mTrack);
    if (picture_track)
        picture_track->SetAFD(afd);
}

void OP1AClipWriterTrack::SetInputHeight(uint32_t height)
{
    OP1AUncTrack *unc_track = dynamic_cast<OP1AUncTrack *>(mTrack);
    if (unc_track)
        unc_track->SetInputHeight(height);
}

void OP1AClipWriterTrack::SetVC2ModeFlags(int flags)
{
    OP1AVC2Track *vc2_track = dynamic_cast<OP1AVC2Track *>(mTrack);
    if (vc2_track)
        vc2_track->SetModeFlags(flags);
}

void OP1AClipWriterTrack::SetAES3Mapping(bool enable)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAES3Mapping(enable);
}

void OP1AClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    OP1AIABTrack *iab_track = dynamic_cast<OP1AIABTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSamplingRate(sampling_rate);
    else if (iab_track)
        iab_track->SetSamplingRate(sampling_rate);
}

void OP1AClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    OP1AIABTrack *iab_track = dynamic_cast<OP1AIABTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetQuantizationBits(bits);
    else if (iab_track)
        iab_track->SetQuantizationBits(bits);
}

void OP1AClipWriterTrack::SetChannelCount(uint32_t count)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    OP1AIABTrack *iab_track = dynamic_cast<OP1AIABTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelCount(count);
    else if (iab_track)
        iab_track->SetChannelCount(count);
}

void OP1AClipWriterTrack::SetAES3NonAudio(uint32_t word_length)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAES3NonAudio(word_length);
}

void OP1AClipWriterTrack::SetSoundEssenceCoding(mxfUL label)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSoundEssenceCoding(label);
}

void OP1AClipWriterTrack::SetLocked(bool locked)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetLocked(locked);
}

void OP1AClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAudioRefLevel(level);
}

void OP1AClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetDialNorm(dial_norm);
}

void OP1AClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSequenceOffset(offset);
}

void OP1AClipWriterTrack::SetChannelAssignment(UL label)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelAssignment(label);
}

AudioChannelLabelSubDescriptor *OP1AClipWriterTrack::AddAudioChannelLabel(AudioChannelLabelSubDescriptor *copy_from)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddAudioChannelLabel(copy_from);
    return ClipWriterTrack::AddAudioChannelLabel(copy_from);
}

SoundfieldGroupLabelSubDescriptor *
OP1AClipWriterTrack::AddSoundfieldGroupLabel(SoundfieldGroupLabelSubDescriptor *copy_from)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddSoundfieldGroupLabel(copy_from);
}

GroupOfSoundfieldGroupsLabelSubDescriptor *
OP1AClipWriterTrack::AddGroupOfSoundfieldGroupLabel(GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddGroupOfSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddGroupOfSoundfieldGroupLabel(copy_from);
}

ADMSoundfieldGroupLabelSubDescriptor *
OP1AClipWriterTrack::AddADMSoundfieldGroupLabel(ADMSoundfieldGroupLabelSubDescriptor *copy_from)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddADMSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddADMSoundfieldGroupLabel(copy_from);
}

void OP1AClipWriterTrack::AddADMAudioID(const WaveCHNA::AudioID &audio_id)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->AddADMAudioID(audio_id);
}

void OP1AClipWriterTrack::AddWaveChunkReference(uint32_t stream_id)
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->AddWaveChunkReference(stream_id);
}

void OP1AClipWriterTrack::SetConstantDataSize(uint32_t size)
{
    OP1ADataTrack *data_track = dynamic_cast<OP1ADataTrack *>(mTrack);
    if (data_track)
        data_track->SetConstantDataSize(size);
}

void OP1AClipWriterTrack::SetMaxDataSize(uint32_t size)
{
    OP1ADataTrack *data_track = dynamic_cast<OP1ADataTrack *>(mTrack);
    if (data_track)
        data_track->SetMaxDataSize(size);
}

void OP1AClipWriterTrack::SetTimedTextSource(const TimedTextManifest *manifest)
{
    OP1ATimedTextTrack *tt_track = dynamic_cast<OP1ATimedTextTrack *>(mTrack);
    if (tt_track) {
        tt_track->SetSource(manifest);
    }
}

void OP1AClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool OP1AClipWriterTrack::IsPicture() const
{
    return mTrack->GetDataDef() == MXF_PICTURE_DDEF;
}

uint32_t OP1AClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

uint32_t OP1AClipWriterTrack::GetAVCISampleWithoutHeaderSize() const
{
    OP1AAVCITrack *avci_track = dynamic_cast<OP1AAVCITrack *>(mTrack);
    if (avci_track)
        return avci_track->GetSampleWithoutHeaderSize();
    return ClipWriterTrack::GetAVCISampleWithoutHeaderSize();
}

vector<uint32_t> OP1AClipWriterTrack::GetShiftedSampleSequence() const
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetShiftedSampleSequence();
    return ClipWriterTrack::GetShiftedSampleSequence();
}

uint32_t OP1AClipWriterTrack::GetChannelCount() const
{
    OP1APCMTrack *pcm_track = dynamic_cast<OP1APCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetChannelCount();
    return ClipWriterTrack::GetChannelCount();
}

int64_t OP1AClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t OP1AClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetContainerDuration();
}

void OP1AClipWriterTrack::SetAVCCBGFrameSize(uint32_t size)
{
    OP1AAVCTrack *avc_track = dynamic_cast<OP1AAVCTrack *>(mTrack);
    if (!avc_track)
        ClipWriterTrack::SetAVCCBGFrameSize(size);
    avc_track->SetCBGFrameSize(size);
}

void OP1AClipWriterTrack::SetTimedTextResourceProvider(TimedTextMXFResourceProvider *provider)
{
    OP1ATimedTextTrack *tt_track = dynamic_cast<OP1ATimedTextTrack *>(mTrack);
    if (tt_track)
        tt_track->SetResourceProvider(provider);
    else
        delete provider;
}

AvidClipWriterTrack::AvidClipWriterTrack(EssenceType essence_type, AvidTrack *track)
    : ClipWriterTrack(CW_AVID_CLIP_TYPE, essence_type), mTrack(track)
{}

void AvidClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    mTrack->SetOutputTrackNumber(track_number);
}

MXFDescriptorHelper *AvidClipWriterTrack::GetMXFDescriptorHelper()
{
    return mTrack->GetMXFDescriptorHelper();
}

void AvidClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    AvidPictureTrack *pict_track = dynamic_cast<AvidPictureTrack *>(mTrack);
    if (pict_track)
        pict_track->SetAspectRatio(aspect_ratio);
}

void AvidClipWriterTrack::SetComponentDepth(uint32_t depth)
{
    AvidDVTrack *dv_track = dynamic_cast<AvidDVTrack *>(mTrack);
    if (dv_track)
        dv_track->SetComponentDepth(depth);
}

void AvidClipWriterTrack::SetAVCIMode(AVCIMode mode)
{
    AvidAVCITrack *avci_track = dynamic_cast<AvidAVCITrack *>(mTrack);
    if (avci_track) {
        switch (mode) {
            case AVCI_PASS_MODE:
            case AVCI_NO_OR_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(AVID_AVCI_NO_OR_ALL_FRAME_HEADER_MODE);
                break;
            case AVCI_NO_FRAME_HEADER_MODE:
                avci_track->SetMode(AVID_AVCI_NO_FRAME_HEADER_MODE);
                break;
            case AVCI_ALL_FRAME_HEADER_MODE:
                avci_track->SetMode(AVID_AVCI_ALL_FRAME_HEADER_MODE);
                break;
            default:
                log_warn("AVCI mode %d not supported\n", mode);
                break;
        }
    }
}

void AvidClipWriterTrack::SetAVCIHeader(const unsigned char *data, uint32_t size)
{
    AvidAVCITrack *avci_track = dynamic_cast<AvidAVCITrack *>(mTrack);
    if (avci_track)
        avci_track->SetHeader(data, size);
}

void AvidClipWriterTrack::SetInputHeight(uint32_t height)
{
    AvidUncTrack *unc_track = dynamic_cast<AvidUncTrack *>(mTrack);
    AvidAlphaTrack *alpha_track = dynamic_cast<AvidAlphaTrack *>(mTrack);
    if (unc_track)
        unc_track->SetInputHeight(height);
    else if (alpha_track)
        alpha_track->SetInputHeight(height);
}

void AvidClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSamplingRate(sampling_rate);
}

void AvidClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetQuantizationBits(bits);
}

void AvidClipWriterTrack::SetChannelCount(uint32_t count)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelCount(count);
}

void AvidClipWriterTrack::SetLocked(bool locked)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetLocked(locked);
}

void AvidClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAudioRefLevel(level);
}

void AvidClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetDialNorm(dial_norm);
}

void AvidClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSequenceOffset(offset);
}

void AvidClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool AvidClipWriterTrack::IsPicture() const
{
    return mTrack->IsPicture();
}

uint32_t AvidClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

uint32_t AvidClipWriterTrack::GetAVCISampleWithoutHeaderSize() const
{
    AvidAVCITrack *avci_track = dynamic_cast<AvidAVCITrack *>(mTrack);
    if (avci_track)
        return avci_track->GetSampleWithoutHeaderSize();
    return ClipWriterTrack::GetAVCISampleWithoutHeaderSize();
}

bool AvidClipWriterTrack::IsSingleField() const
{
    AvidMJPEGTrack *mjpeg_track = dynamic_cast<AvidMJPEGTrack *>(mTrack);
    if (mjpeg_track)
        return mjpeg_track->IsSingleField();
    return ClipWriterTrack::IsSingleField();
}

vector<uint32_t> AvidClipWriterTrack::GetShiftedSampleSequence() const
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetShiftedSampleSequence();
    return ClipWriterTrack::GetShiftedSampleSequence();
}

uint32_t AvidClipWriterTrack::GetChannelCount() const
{
    AvidPCMTrack *pcm_track = dynamic_cast<AvidPCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetChannelCount();
    return ClipWriterTrack::GetChannelCount();
}

int64_t AvidClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t AvidClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetContainerDuration();
}

uint32_t AvidClipWriterTrack::GetInputSampleSize() const
{
    BMX_ASSERT(mTrack);
    AvidUncTrack *unc_track = dynamic_cast<AvidUncTrack *>(mTrack);
    if (unc_track)
        return unc_track->GetInputSampleSize();
    return ClipWriterTrack::GetInputSampleSize();
}

D10ClipWriterTrack::D10ClipWriterTrack(EssenceType essence_type, D10Track *track)
    : ClipWriterTrack(CW_D10_CLIP_TYPE, essence_type), mTrack(track)
{}

void D10ClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    mTrack->SetOutputTrackNumber(track_number);
}

MXFDescriptorHelper *D10ClipWriterTrack::GetMXFDescriptorHelper()
{
    return mTrack->GetMXFDescriptorHelper();
}

void D10ClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    D10MPEGTrack *mpeg_track = dynamic_cast<D10MPEGTrack *>(mTrack);
    if (mpeg_track)
        mpeg_track->SetAspectRatio(aspect_ratio);
}

void D10ClipWriterTrack::SetAFD(uint8_t afd)
{
    D10MPEGTrack *mpeg_track = dynamic_cast<D10MPEGTrack *>(mTrack);
    if (mpeg_track)
        mpeg_track->SetAFD(afd);
}

void D10ClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSamplingRate(sampling_rate);
}

void D10ClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetQuantizationBits(bits);
}

void D10ClipWriterTrack::SetChannelCount(uint32_t count)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelCount(count);
}

void D10ClipWriterTrack::SetLocked(bool locked)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetLocked(locked);
}

void D10ClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAudioRefLevel(level);
}

void D10ClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetDialNorm(dial_norm);
}

void D10ClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSequenceOffset(offset);
}

void D10ClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool D10ClipWriterTrack::IsPicture() const
{
    return mTrack->IsPicture();
}

uint32_t D10ClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

vector<uint32_t> D10ClipWriterTrack::GetShiftedSampleSequence() const
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetShiftedSampleSequence();
    return ClipWriterTrack::GetShiftedSampleSequence();
}

uint32_t D10ClipWriterTrack::GetChannelCount() const
{
    D10PCMTrack *pcm_track = dynamic_cast<D10PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetChannelCount();
    return ClipWriterTrack::GetChannelCount();
}

int64_t D10ClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t D10ClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetDuration();
}

RDD9ClipWriterTrack::RDD9ClipWriterTrack(EssenceType essence_type, RDD9Track *track)
    : ClipWriterTrack(CW_RDD9_CLIP_TYPE, essence_type), mTrack(track)
{}

void RDD9ClipWriterTrack::SetOutputTrackNumber(uint32_t track_number)
{
    mTrack->SetOutputTrackNumber(track_number);
}

MXFDescriptorHelper *RDD9ClipWriterTrack::GetMXFDescriptorHelper()
{
    return mTrack->GetMXFDescriptorHelper();
}

void RDD9ClipWriterTrack::SetAspectRatio(Rational aspect_ratio)
{
    RDD9MPEG2LGTrack *mpeg_track = dynamic_cast<RDD9MPEG2LGTrack *>(mTrack);
    if (mpeg_track)
        mpeg_track->SetAspectRatio(aspect_ratio);
}

void RDD9ClipWriterTrack::SetAFD(uint8_t afd)
{
    RDD9MPEG2LGTrack *mpeg_track = dynamic_cast<RDD9MPEG2LGTrack *>(mTrack);
    if (mpeg_track)
        mpeg_track->SetAFD(afd);
}

void RDD9ClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSamplingRate(sampling_rate);
}

void RDD9ClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetQuantizationBits(bits);
}

void RDD9ClipWriterTrack::SetChannelCount(uint32_t count)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelCount(count);
}

void RDD9ClipWriterTrack::SetAES3NonAudio(uint32_t word_length)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAES3NonAudio(word_length);
}

void RDD9ClipWriterTrack::SetSoundEssenceCoding(mxfUL label)
{
    // RDD 9 section 7: the sound descriptor has no Sound Essence Coding property, except in the ARD ZDF HDF
    // profile.
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (!pcm_track || !pcm_track->SetSoundEssenceCoding(label))
        log_warn("Sound essence coding is not written in RDD 9 clips\n");
}

void RDD9ClipWriterTrack::SetLocked(bool locked)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetLocked(locked);
}

void RDD9ClipWriterTrack::SetAudioRefLevel(int8_t level)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetAudioRefLevel(level);
}

void RDD9ClipWriterTrack::SetDialNorm(int8_t dial_norm)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetDialNorm(dial_norm);
}

void RDD9ClipWriterTrack::SetSequenceOffset(uint8_t offset)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetSequenceOffset(offset);
}

void RDD9ClipWriterTrack::SetChannelAssignment(UL label)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        pcm_track->SetChannelAssignment(label);
}

AudioChannelLabelSubDescriptor *RDD9ClipWriterTrack::AddAudioChannelLabel(AudioChannelLabelSubDescriptor *copy_from)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddAudioChannelLabel(copy_from);
    return ClipWriterTrack::AddAudioChannelLabel(copy_from);
}

SoundfieldGroupLabelSubDescriptor *
RDD9ClipWriterTrack::AddSoundfieldGroupLabel(SoundfieldGroupLabelSubDescriptor *copy_from)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddSoundfieldGroupLabel(copy_from);
}

GroupOfSoundfieldGroupsLabelSubDescriptor *
RDD9ClipWriterTrack::AddGroupOfSoundfieldGroupLabel(GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddGroupOfSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddGroupOfSoundfieldGroupLabel(copy_from);
}

ADMSoundfieldGroupLabelSubDescriptor *
RDD9ClipWriterTrack::AddADMSoundfieldGroupLabel(ADMSoundfieldGroupLabelSubDescriptor *copy_from)
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->AddADMSoundfieldGroupLabel(copy_from);
    return ClipWriterTrack::AddADMSoundfieldGroupLabel(copy_from);
}

void RDD9ClipWriterTrack::SetConstantDataSize(uint32_t size)
{
    RDD9DataTrack *data_track = dynamic_cast<RDD9DataTrack *>(mTrack);
    if (data_track)
        data_track->SetConstantDataSize(size);
}

void RDD9ClipWriterTrack::SetMaxDataSize(uint32_t size)
{
    RDD9DataTrack *data_track = dynamic_cast<RDD9DataTrack *>(mTrack);
    if (data_track)
        data_track->SetMaxDataSize(size);
}

void RDD9ClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool RDD9ClipWriterTrack::IsPicture() const
{
    return mTrack->GetDataDef() == MXF_PICTURE_DDEF;
}

uint32_t RDD9ClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

vector<uint32_t> RDD9ClipWriterTrack::GetShiftedSampleSequence() const
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetShiftedSampleSequence();
    return ClipWriterTrack::GetShiftedSampleSequence();
}

uint32_t RDD9ClipWriterTrack::GetChannelCount() const
{
    RDD9PCMTrack *pcm_track = dynamic_cast<RDD9PCMTrack *>(mTrack);
    if (pcm_track)
        return pcm_track->GetChannelCount();
    return ClipWriterTrack::GetChannelCount();
}

int64_t RDD9ClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t RDD9ClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetContainerDuration();
}

WaveClipWriterTrack::WaveClipWriterTrack(EssenceType essence_type, WaveTrackWriter *track)
    : ClipWriterTrack(CW_WAVE_CLIP_TYPE, essence_type), mTrack(track)
{}

void WaveClipWriterTrack::SetSamplingRate(Rational sampling_rate)
{
    mTrack->SetSamplingRate(sampling_rate);
}

void WaveClipWriterTrack::SetQuantizationBits(uint32_t bits)
{
    BMX_CHECK(bits <= UINT16_MAX);
    mTrack->SetQuantizationBits((uint16_t)bits);
}

void WaveClipWriterTrack::SetChannelCount(uint32_t count)
{
    BMX_CHECK(count <= UINT16_MAX);
    mTrack->SetChannelCount((uint16_t)count);
}

void WaveClipWriterTrack::AddADMAudioID(const WaveCHNA::AudioID &audio_id)
{
    mTrack->AddADMAudioID(audio_id);
}

void WaveClipWriterTrack::WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples)
{
    mTrack->WriteSamples(data, size, num_samples);
}

bool WaveClipWriterTrack::IsPicture() const
{
    return false;
}

uint32_t WaveClipWriterTrack::GetSampleSize() const
{
    return mTrack->GetSampleSize();
}

uint32_t WaveClipWriterTrack::GetChannelCount() const
{
    return mTrack->GetChannelCount();
}

int64_t WaveClipWriterTrack::GetDuration() const
{
    return mTrack->GetDuration();
}

int64_t WaveClipWriterTrack::GetContainerDuration() const
{
    return mTrack->GetDuration();
}

OP1AXMLClipWriterTrack::OP1AXMLClipWriterTrack(OP1AXMLTrack *track)
    : ClipWriterTrack(CW_OP1A_CLIP_TYPE, UNKNOWN_ESSENCE_TYPE), mTrack(track)
{}

void OP1AXMLClipWriterTrack::SetXMLSource(const string &filename)
{
    OP1AXMLTrack *xml_track = dynamic_cast<OP1AXMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSource(filename);
}

void OP1AXMLClipWriterTrack::SetXMLSchemeId(UL id)
{
    OP1AXMLTrack *xml_track = dynamic_cast<OP1AXMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSchemeId(id);
}

void OP1AXMLClipWriterTrack::SetXMLLanguageCode(const string &code)
{
    OP1AXMLTrack *xml_track = dynamic_cast<OP1AXMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetLanguageCode(code);
}

D10XMLClipWriterTrack::D10XMLClipWriterTrack(D10XMLTrack *track)
    : ClipWriterTrack(CW_D10_CLIP_TYPE, UNKNOWN_ESSENCE_TYPE), mTrack(track)
{}

void D10XMLClipWriterTrack::SetXMLSource(const string &filename)
{
    D10XMLTrack *xml_track = dynamic_cast<D10XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSource(filename);
}

void D10XMLClipWriterTrack::SetXMLSchemeId(UL id)
{
    D10XMLTrack *xml_track = dynamic_cast<D10XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSchemeId(id);
}

void D10XMLClipWriterTrack::SetXMLLanguageCode(const string &code)
{
    D10XMLTrack *xml_track = dynamic_cast<D10XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetLanguageCode(code);
}

RDD9XMLClipWriterTrack::RDD9XMLClipWriterTrack(RDD9XMLTrack *track)
    : ClipWriterTrack(CW_RDD9_CLIP_TYPE, UNKNOWN_ESSENCE_TYPE), mTrack(track)
{}

void RDD9XMLClipWriterTrack::SetXMLSource(const string &filename)
{
    RDD9XMLTrack *xml_track = dynamic_cast<RDD9XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSource(filename);
}

void RDD9XMLClipWriterTrack::SetXMLSchemeId(UL id)
{
    RDD9XMLTrack *xml_track = dynamic_cast<RDD9XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetSchemeId(id);
}

void RDD9XMLClipWriterTrack::SetXMLLanguageCode(const string &code)
{
    RDD9XMLTrack *xml_track = dynamic_cast<RDD9XMLTrack *>(mTrack);
    if (xml_track)
        xml_track->SetLanguageCode(code);
}
