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

#ifndef BMX_CLIP_WRITER_TRACK_H_
#define BMX_CLIP_WRITER_TRACK_H_

#include <bmx/as02/AS02Track.h>
#include <bmx/mxf_op1a/OP1ATrack.h>
#include <bmx/avid_mxf/AvidTrack.h>
#include <bmx/d10_mxf/D10Track.h>
#include <bmx/rdd9_mxf/RDD9Track.h>
#include <bmx/wave/WaveTrackWriter.h>
#include <bmx/mxf_op1a/OP1AXMLTrack.h>
#include <bmx/d10_mxf/D10XMLTrack.h>
#include <bmx/rdd9_mxf/RDD9XMLTrack.h>
#include <bmx/writer_helper/AVCIWriterHelper.h>
#include <bmx/mxf_helper/PictureMXFDescriptorHelper.h>
#include <bmx/mxf_helper/TimedTextManifest.h>
#include <bmx/mxf_helper/TimedTextMXFResourceProvider.h>
#include <bmx/clip_writer/ClipWriterType.h>
#include <bmx/wave/WaveCHNA.h>

namespace bmx
{

class ClipWriterTrack
{
public:
    static bool IsSupported(ClipWriterType clip_type, EssenceType essence_type, Rational sample_rate);

public:
    virtual ~ClipWriterTrack();

public:
    // General properties
    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();

    // Picture properties
    virtual void SetAspectRatio(Rational aspect_ratio); // default 16/9
    virtual void SetComponentDepth(uint32_t depth);     // default 8; alternative is 10
    virtual void SetAVCIMode(AVCIMode mode);            // default depends on track type
    virtual void SetAVCIHeader(const unsigned char *data, uint32_t size);
    virtual void SetReplaceAVCIHeader(bool enable);   // default false; requires SetAVCIHeader if true
    virtual void SetUseAVCSubDescriptor(bool enable); // default false
    virtual void SetAVCCBGFrameSize(uint32_t size);   // default 0 (variable); OP-1A AVC only
    virtual void SetAFD(uint8_t afd);                 // default not set
    virtual void SetInputHeight(uint32_t height);     // uncompressed; default 0
    virtual void SetVC2ModeFlags(int flags);          // default VC2_PICTURE_ONLY | VC2_COMPLETE_SEQUENCES

    // Sound properties
    virtual void SetAES3Mapping(bool enable);             // default BWF mapping
    virtual void SetSamplingRate(Rational sampling_rate); // default 48000/1
    virtual void SetQuantizationBits(uint32_t bits);      // default 16
    virtual void SetChannelCount(uint32_t count);         // default 1
    virtual void SetLocked(bool locked);                  // default not set
    virtual void SetAES3NonAudio(uint32_t word_length);   // default not set; OP-1A and RDD 9 only
    virtual void SetSoundEssenceCoding(mxfUL label);      // default not set; OP-1A only (RDD 9 ignores it)
    virtual void SetAudioRefLevel(int8_t level);          // default not set
    virtual void SetDialNorm(int8_t dial_norm);           // default not set
    virtual void SetSequenceOffset(uint8_t offset);       // default D10 determined from input or not set
    virtual void SetChannelAssignment(UL label);          // default not set
    virtual mxfpp::AudioChannelLabelSubDescriptor *
    AddAudioChannelLabel(mxfpp::AudioChannelLabelSubDescriptor *copy_from = 0);
    virtual mxfpp::SoundfieldGroupLabelSubDescriptor *
    AddSoundfieldGroupLabel(mxfpp::SoundfieldGroupLabelSubDescriptor *copy_from = 0);
    virtual mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *
    AddGroupOfSoundfieldGroupLabel(mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from = 0);
    virtual mxfpp::ADMSoundfieldGroupLabelSubDescriptor *
    AddADMSoundfieldGroupLabel(mxfpp::ADMSoundfieldGroupLabelSubDescriptor *copy_from = 0);

    virtual void AddWaveChunkReference(uint32_t stream_id);
    virtual void AddADMAudioID(const WaveCHNA::AudioID &audio_id);

    // Data properties
    virtual void SetConstantDataSize(uint32_t size);
    virtual void SetMaxDataSize(uint32_t size);

    // XML properties
    virtual void SetXMLSource(const std::string &filename);
    virtual void SetXMLSchemeId(UL id);
    virtual void SetXMLLanguageCode(const std::string &code);

    // Timed Text
    virtual void SetTimedTextSource(const TimedTextManifest *manifest);
    virtual void SetTimedTextResourceProvider(TimedTextMXFResourceProvider *provider);

public:
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);

public:
    virtual bool IsPicture() const;

    virtual uint32_t GetSampleSize() const;
    virtual uint32_t GetInputSampleSize() const;
    virtual uint32_t GetAVCISampleWithoutHeaderSize() const;
    virtual bool IsSingleField() const;

    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;

    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;

public:
    ClipWriterType GetClipType() const { return mClipType; }
    EssenceType GetEssenceType() const { return mEssenceType; }

    virtual AS02Track *GetAS02Track() const { return 0; }
    virtual OP1ATrack *GetOP1ATrack() const { return 0; }
    virtual AvidTrack *GetAvidTrack() const { return 0; }
    virtual D10Track *GetD10Track() const { return 0; }
    virtual RDD9Track *GetRDD9Track() const { return 0; }
    virtual WaveTrackWriter *GetWaveTrack() const { return 0; }
    virtual OP1AXMLTrack *GetOP1AXMLTrack() const { return 0; }
    virtual D10XMLTrack *GetD10XMLTrack() const { return 0; }
    virtual RDD9XMLTrack *GetRDD9XMLTrack() const { return 0; }

protected:
    ClipWriterTrack(ClipWriterType clip_type, EssenceType essence_type);

private:
    ClipWriterType mClipType;
    EssenceType mEssenceType;
};

}; // namespace bmx

#endif
