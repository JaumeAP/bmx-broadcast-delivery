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

#ifndef BMX_CLIP_WRITER_TRACKS_H_
#define BMX_CLIP_WRITER_TRACKS_H_

#include <bmx/clip_writer/ClipWriterTrack.h>

// One ClipWriterTrack subclass for each kind of track that ClipWriter creates

namespace bmx
{

class AS02ClipWriterTrack : public ClipWriterTrack
{
public:
    AS02ClipWriterTrack(EssenceType essence_type, AS02Track *track);

    virtual AS02Track *GetAS02Track() const { return mTrack; }

    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();
    virtual void SetAspectRatio(Rational aspect_ratio);
    virtual void SetComponentDepth(uint32_t depth);
    virtual void SetAVCIMode(AVCIMode mode);
    virtual void SetAVCIHeader(const unsigned char *data, uint32_t size);
    virtual void SetUseAVCSubDescriptor(bool enable);
    virtual void SetAFD(uint8_t afd);
    virtual void SetInputHeight(uint32_t height);
    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void SetLocked(bool locked);
    virtual void SetAudioRefLevel(int8_t level);
    virtual void SetDialNorm(int8_t dial_norm);
    virtual void SetSequenceOffset(uint8_t offset);
    virtual void SetChannelAssignment(UL label);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual uint32_t GetAVCISampleWithoutHeaderSize() const;
    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;

private:
    AS02Track *mTrack;
};

class OP1AClipWriterTrack : public ClipWriterTrack
{
public:
    OP1AClipWriterTrack(EssenceType essence_type, OP1ATrack *track);

    virtual OP1ATrack *GetOP1ATrack() const { return mTrack; }

    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();
    virtual void SetAspectRatio(Rational aspect_ratio);
    virtual void SetComponentDepth(uint32_t depth);
    virtual void SetAVCIMode(AVCIMode mode);
    virtual void SetAVCIHeader(const unsigned char *data, uint32_t size);
    virtual void SetReplaceAVCIHeader(bool enable);
    virtual void SetUseAVCSubDescriptor(bool enable);
    virtual void SetAFD(uint8_t afd);
    virtual void SetInputHeight(uint32_t height);
    virtual void SetVC2ModeFlags(int flags);
    virtual void SetAES3Mapping(bool enable);
    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void SetAES3NonAudio(uint32_t word_length);
    virtual void SetSoundEssenceCoding(mxfUL label);
    virtual void SetLocked(bool locked);
    virtual void SetAudioRefLevel(int8_t level);
    virtual void SetDialNorm(int8_t dial_norm);
    virtual void SetSequenceOffset(uint8_t offset);
    virtual void SetChannelAssignment(UL label);
    virtual mxfpp::AudioChannelLabelSubDescriptor *
    AddAudioChannelLabel(mxfpp::AudioChannelLabelSubDescriptor *copy_from);
    virtual mxfpp::SoundfieldGroupLabelSubDescriptor *
    AddSoundfieldGroupLabel(mxfpp::SoundfieldGroupLabelSubDescriptor *copy_from);
    virtual mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *
    AddGroupOfSoundfieldGroupLabel(mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from);
    virtual mxfpp::ADMSoundfieldGroupLabelSubDescriptor *
    AddADMSoundfieldGroupLabel(mxfpp::ADMSoundfieldGroupLabelSubDescriptor *copy_from);
    virtual void AddADMAudioID(const WaveCHNA::AudioID &audio_id);
    virtual void AddWaveChunkReference(uint32_t stream_id);
    virtual void SetConstantDataSize(uint32_t size);
    virtual void SetMaxDataSize(uint32_t size);
    virtual void SetTimedTextSource(const TimedTextManifest *manifest);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual uint32_t GetAVCISampleWithoutHeaderSize() const;
    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;
    virtual void SetAVCCBGFrameSize(uint32_t size);
    virtual void SetTimedTextResourceProvider(TimedTextMXFResourceProvider *provider);

private:
    OP1ATrack *mTrack;
};

class AvidClipWriterTrack : public ClipWriterTrack
{
public:
    AvidClipWriterTrack(EssenceType essence_type, AvidTrack *track);

    virtual AvidTrack *GetAvidTrack() const { return mTrack; }

    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();
    virtual void SetAspectRatio(Rational aspect_ratio);
    virtual void SetComponentDepth(uint32_t depth);
    virtual void SetAVCIMode(AVCIMode mode);
    virtual void SetAVCIHeader(const unsigned char *data, uint32_t size);
    virtual void SetInputHeight(uint32_t height);
    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void SetLocked(bool locked);
    virtual void SetAudioRefLevel(int8_t level);
    virtual void SetDialNorm(int8_t dial_norm);
    virtual void SetSequenceOffset(uint8_t offset);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual uint32_t GetAVCISampleWithoutHeaderSize() const;
    virtual bool IsSingleField() const;
    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;
    virtual uint32_t GetInputSampleSize() const;

private:
    AvidTrack *mTrack;
};

class D10ClipWriterTrack : public ClipWriterTrack
{
public:
    D10ClipWriterTrack(EssenceType essence_type, D10Track *track);

    virtual D10Track *GetD10Track() const { return mTrack; }

    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();
    virtual void SetAspectRatio(Rational aspect_ratio);
    virtual void SetAFD(uint8_t afd);
    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void SetLocked(bool locked);
    virtual void SetAudioRefLevel(int8_t level);
    virtual void SetDialNorm(int8_t dial_norm);
    virtual void SetSequenceOffset(uint8_t offset);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;

private:
    D10Track *mTrack;
};

class RDD9ClipWriterTrack : public ClipWriterTrack
{
public:
    RDD9ClipWriterTrack(EssenceType essence_type, RDD9Track *track);

    virtual RDD9Track *GetRDD9Track() const { return mTrack; }

    virtual void SetOutputTrackNumber(uint32_t track_number);
    virtual MXFDescriptorHelper *GetMXFDescriptorHelper();
    virtual void SetAspectRatio(Rational aspect_ratio);
    virtual void SetAFD(uint8_t afd);
    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void SetAES3NonAudio(uint32_t word_length);
    virtual void SetSoundEssenceCoding(mxfUL label);
    virtual void SetLocked(bool locked);
    virtual void SetAudioRefLevel(int8_t level);
    virtual void SetDialNorm(int8_t dial_norm);
    virtual void SetSequenceOffset(uint8_t offset);
    virtual void SetChannelAssignment(UL label);
    virtual mxfpp::AudioChannelLabelSubDescriptor *
    AddAudioChannelLabel(mxfpp::AudioChannelLabelSubDescriptor *copy_from);
    virtual mxfpp::SoundfieldGroupLabelSubDescriptor *
    AddSoundfieldGroupLabel(mxfpp::SoundfieldGroupLabelSubDescriptor *copy_from);
    virtual mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *
    AddGroupOfSoundfieldGroupLabel(mxfpp::GroupOfSoundfieldGroupsLabelSubDescriptor *copy_from);
    virtual mxfpp::ADMSoundfieldGroupLabelSubDescriptor *
    AddADMSoundfieldGroupLabel(mxfpp::ADMSoundfieldGroupLabelSubDescriptor *copy_from);
    virtual void SetConstantDataSize(uint32_t size);
    virtual void SetMaxDataSize(uint32_t size);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual std::vector<uint32_t> GetShiftedSampleSequence() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;

private:
    RDD9Track *mTrack;
};

class WaveClipWriterTrack : public ClipWriterTrack
{
public:
    WaveClipWriterTrack(EssenceType essence_type, WaveTrackWriter *track);

    virtual WaveTrackWriter *GetWaveTrack() const { return mTrack; }

    virtual void SetSamplingRate(Rational sampling_rate);
    virtual void SetQuantizationBits(uint32_t bits);
    virtual void SetChannelCount(uint32_t count);
    virtual void AddADMAudioID(const WaveCHNA::AudioID &audio_id);
    virtual void WriteSamples(const unsigned char *data, uint32_t size, uint32_t num_samples);
    virtual bool IsPicture() const;
    virtual uint32_t GetSampleSize() const;
    virtual uint32_t GetChannelCount() const;
    virtual int64_t GetDuration() const;
    virtual int64_t GetContainerDuration() const;

private:
    WaveTrackWriter *mTrack;
};

class OP1AXMLClipWriterTrack : public ClipWriterTrack
{
public:
    OP1AXMLClipWriterTrack(OP1AXMLTrack *track);

    virtual OP1AXMLTrack *GetOP1AXMLTrack() const { return mTrack; }

    virtual void SetXMLSource(const std::string &filename);
    virtual void SetXMLSchemeId(UL id);
    virtual void SetXMLLanguageCode(const std::string &code);

private:
    OP1AXMLTrack *mTrack;
};

class D10XMLClipWriterTrack : public ClipWriterTrack
{
public:
    D10XMLClipWriterTrack(D10XMLTrack *track);

    virtual D10XMLTrack *GetD10XMLTrack() const { return mTrack; }

    virtual void SetXMLSource(const std::string &filename);
    virtual void SetXMLSchemeId(UL id);
    virtual void SetXMLLanguageCode(const std::string &code);

private:
    D10XMLTrack *mTrack;
};

class RDD9XMLClipWriterTrack : public ClipWriterTrack
{
public:
    RDD9XMLClipWriterTrack(RDD9XMLTrack *track);

    virtual RDD9XMLTrack *GetRDD9XMLTrack() const { return mTrack; }

    virtual void SetXMLSource(const std::string &filename);
    virtual void SetXMLSchemeId(UL id);
    virtual void SetXMLLanguageCode(const std::string &code);

private:
    RDD9XMLTrack *mTrack;
};

}; // namespace bmx

#endif
