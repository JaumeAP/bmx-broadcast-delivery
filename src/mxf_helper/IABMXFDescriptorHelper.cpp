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

#include <bmx/mxf_helper/IABMXFDescriptorHelper.h>
#include <bmx/Utils.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace bmx;
using namespace mxfpp;

// Immersive Audio Coding label (SMPTE RDD 60 4.9 and SMPTE ST 2067-201 Table 6, defined in SMPTE ST 429-18)
static const mxfUL IMMERSIVE_AUDIO_CODING_LABEL = {0x06, 0x0e, 0x2b, 0x34, 0x04, 0x01, 0x01, 0x05,
                                                   0x0e, 0x09, 0x06, 0x04, 0x00, 0x00, 0x00, 0x00};

EssenceType IABMXFDescriptorHelper::IsSupported(FileDescriptor *file_descriptor, mxfUL alternative_ec_label)
{
    mxfUL ec_label = file_descriptor->getEssenceContainer();
    if (CompareECULs(ec_label, alternative_ec_label, MXF_EC_L(IABFrameWrapped)) ||
        CompareECULs(ec_label, alternative_ec_label, MXF_EC_L(IABClipWrapped))) {
        return IAB;
    }

    // the descriptor kind is enough: a file with another container label still holds IAFrames
    if (dynamic_cast<IABDescriptor *>(file_descriptor))
        return IAB;

    return UNKNOWN_ESSENCE_TYPE;
}

bool IABMXFDescriptorHelper::IsSupported(EssenceType essence_type)
{
    return essence_type == IAB;
}

IABMXFDescriptorHelper::IABMXFDescriptorHelper() : SoundMXFDescriptorHelper()
{
    mEssenceType = IAB;
    // the default; SMPTE ST 377-1 F.5: 0 is "not known". A Bed channel count would leave the objects out, and SMPTE ST
    // 2067-201 5.9 says that readers ignore the item.
    mChannelCount = 0;
}

IABMXFDescriptorHelper::~IABMXFDescriptorHelper() {}

void IABMXFDescriptorHelper::Initialize(FileDescriptor *file_descriptor, uint16_t mxf_version,
                                        mxfUL alternative_ec_label)
{
    BMX_ASSERT(IsSupported(file_descriptor, alternative_ec_label));

    SoundMXFDescriptorHelper::Initialize(file_descriptor, mxf_version, alternative_ec_label);

    mEssenceType = IAB;
    mFrameWrapped =
        CompareECULs(file_descriptor->getEssenceContainer(), alternative_ec_label, MXF_EC_L(IABFrameWrapped));
}

FileDescriptor *IABMXFDescriptorHelper::CreateFileDescriptor(mxfpp::HeaderMetadata *header_metadata)
{
    mFileDescriptor = new IABDescriptor(header_metadata);
    UpdateFileDescriptor();
    return mFileDescriptor;
}

void IABMXFDescriptorHelper::UpdateFileDescriptor()
{
    SoundMXFDescriptorHelper::UpdateFileDescriptor();

    GenericSoundEssenceDescriptor *descriptor = dynamic_cast<GenericSoundEssenceDescriptor *>(mFileDescriptor);
    BMX_ASSERT(descriptor);

    descriptor->setSoundEssenceCompression(IMMERSIVE_AUDIO_CODING_LABEL);
}

uint32_t IABMXFDescriptorHelper::GetSampleSize()
{
    // an IAFrame has a variable size
    return 0;
}

mxfUL IABMXFDescriptorHelper::ChooseEssenceContainerUL() const
{
    return mFrameWrapped ? MXF_EC_L(IABFrameWrapped) : MXF_EC_L(IABClipWrapped);
}
