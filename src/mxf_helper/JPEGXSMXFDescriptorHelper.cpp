/*
 * Copyright (C) 2023, Fraunhofer IIS
 * All Rights Reserved.
 *
 * Author: Nisha Bhaskar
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

#include <mxf/mxf.h>
#include <mxf/mxf_labels_and_keys.h>

#include <bmx/mxf_helper/JPEGXSMXFDescriptorHelper.h>

#include <bmx/Utils.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

using namespace std;
using namespace bmx;
using namespace mxfpp;


typedef struct
{
    uint32_t profile;
    // profile code Ppih in the picture header (ISO/IEC 21122-2 Table A.7)
    uint16_t ppih;
    const mxfUL *coding_label;
    // CDCI subsampling implied by the profile's chroma format (ISO/IEC 21122-2):
    // 4:2:2 -> 2/1, 4:4:4 and 4:4:4:4 -> 1/1. 0 if the profile does not fix the chroma format.
    uint32_t horizontal_subsampling;
    uint32_t vertical_subsampling;
} JXSProfileInfo;

// The first entry is also used for unknown profiles
static const JXSProfileInfo JXS_PROFILE_INFO[] =
{
    {Profile_Unrestricted,  0x0000, &MXF_CMDEF_L(JPEGXSUnrestrictedCodestream),     0, 0},
    {Profile_Main422,       0x3540, &MXF_CMDEF_L(JPEGXSMain422_10Profile),          2, 1},
    {Profile_Main444,       0x3a40, &MXF_CMDEF_L(JPEGXSMain444_12Profile),          1, 1},
    {Profile_Main4444,      0x3e40, &MXF_CMDEF_L(JPEGXSMain4444_12Profile),         1, 1},
    {Profile_Light422,      0x1500, &MXF_CMDEF_L(JPEGXSLight422_10Profile),         2, 1},
    {Profile_Light444,      0x1a00, &MXF_CMDEF_L(JPEGXSLight444_12Profile),         1, 1},
    {Profile_LightSubline,  0x2500, &MXF_CMDEF_L(JPEGXSLightSubline422_10Profile),  2, 1},
    {Profile_High444,       0x4a40, &MXF_CMDEF_L(JPEGXSHigh444_12Profile),          1, 1},
    {Profile_High4444,      0x4e40, &MXF_CMDEF_L(JPEGXSHigh4444_12Profile),         1, 1},
};


static const JXSProfileInfo* get_jxs_profile_info(uint32_t profile)
{
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(JXS_PROFILE_INFO); i++) {
        if (JXS_PROFILE_INFO[i].profile == profile)
            return &JXS_PROFILE_INFO[i];
    }

    return &JXS_PROFILE_INFO[0];
}

// The Profile for a picture header Ppih code; Profile_Unrestricted for a code that has no profile here
// (e.g. Main 420.12, High 420.12, CHigh 444.12 or MLS.12, which have no coding label)
static uint32_t get_jxs_profile_from_ppih(uint16_t ppih)
{
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(JXS_PROFILE_INFO); i++) {
        if (JXS_PROFILE_INFO[i].ppih == ppih)
            return JXS_PROFILE_INFO[i].profile;
    }

    return Profile_Unrestricted;
}

// Prefer the sampling factors signalled for component 1 in the component table (bytes 4 + 2 * c hold
// Bc and Sx << 4 | Sy); fall back to the chroma format implied by the profile. *horizontal and *vertical are
// left unchanged if neither gives the sampling.
static void jxs_subsampling(const unsigned char *table, size_t size, uint32_t profile,
                            uint32_t *horizontal, uint32_t *vertical)
{
    uint32_t comp1_sampling = 0;
    if (table && size >= 8)
        comp1_sampling = table[7];
    if ((comp1_sampling >> 4) > 0 && (comp1_sampling & 0x0f) > 0) {
        *horizontal = comp1_sampling >> 4;
        *vertical   = comp1_sampling & 0x0f;
        return;
    }

    const JXSProfileInfo *profile_info = get_jxs_profile_info(profile);
    if (profile_info->horizontal_subsampling > 0) {
        *horizontal = profile_info->horizontal_subsampling;
        *vertical   = profile_info->vertical_subsampling;
    }
}



EssenceType JPEGXSMXFDescriptorHelper::IsSupported(FileDescriptor *file_descriptor, mxfUL alternative_ec_label)
{
    mxfUL ec_label = file_descriptor->getEssenceContainer();
    if (mxf_is_jpegxs_ec(&ec_label) || mxf_is_jpegxs_ec(&alternative_ec_label)) {
        if (dynamic_cast<CDCIEssenceDescriptor*>(file_descriptor))
            return JPEGXS_CDCI;
        else if (dynamic_cast<RGBAEssenceDescriptor*>(file_descriptor))
            return JPEGXS_RGBA;
    }

    return UNKNOWN_ESSENCE_TYPE;
}

bool JPEGXSMXFDescriptorHelper::IsSupported(EssenceType essence_type)
{
    return essence_type == JPEGXS_CDCI || essence_type == JPEGXS_RGBA;
}

void JPEGXSMXFDescriptorHelper::SetJPEGXSComponentTable(std::vector<uint8_t> value)
{
    mxfpp::ByteArray arr;
    arr.data = (unsigned char*)value.data();
    arr.length = (uint16_t)value.size();

    mJPEGXSSubDescriptor->setJPEGXSComponentTable(arr);
    mComponentTable = value;
}

JPEGXSMXFDescriptorHelper::JPEGXSMXFDescriptorHelper()
    : PictureMXFDescriptorHelper()
{
    mEssenceType = JPEGXS_CDCI;
    mJPEGXSSubDescriptor = 0;
    mHorizontalSubSampling = 0;
    mVerticalSubSampling = 0;
    mProfile = Profile_Unrestricted;
    mStoredWidth = 0;
    mStoredHeight = 0;
    mFrameLayout = 0;
    m_parse = true;
}

JPEGXSMXFDescriptorHelper::~JPEGXSMXFDescriptorHelper()
{
}

void JPEGXSMXFDescriptorHelper::Initialize(FileDescriptor *file_descriptor, uint16_t mxf_version,
    mxfUL alternative_ec_label)
{
    BMX_ASSERT(IsSupported(file_descriptor, alternative_ec_label));

    if (dynamic_cast<CDCIEssenceDescriptor*>(file_descriptor))
        mEssenceType = JPEGXS_CDCI;
    else
        mEssenceType = JPEGXS_RGBA;

    mEssenceType = JPEGXS_RGBA;

    PictureMXFDescriptorHelper::Initialize(file_descriptor, mxf_version, alternative_ec_label);

    if (file_descriptor->haveSubDescriptors()) {
        vector<SubDescriptor*> sub_descriptors = file_descriptor->getSubDescriptors();
        for (size_t i = 0; i < sub_descriptors.size(); i++) {
            mJPEGXSSubDescriptor = dynamic_cast<JPEGXSSubDescriptor*>(sub_descriptors[i]);
            if (mJPEGXSSubDescriptor)
                break;
        }
    }
}

void JPEGXSMXFDescriptorHelper::SetEssenceType(EssenceType essence_type)
{
    BMX_ASSERT(!mFileDescriptor);

    BMX_CHECK(essence_type == JPEGXS_CDCI || essence_type == JPEGXS_RGBA);
    PictureMXFDescriptorHelper::SetEssenceType(essence_type);
}

FileDescriptor* JPEGXSMXFDescriptorHelper::CreateFileDescriptor(mxfpp::HeaderMetadata *header_metadata)
{
    if (mEssenceType == JPEGXS_CDCI)
        mFileDescriptor = new CDCIEssenceDescriptor(header_metadata);
    else
        mFileDescriptor = new RGBAEssenceDescriptor(header_metadata);
    mJPEGXSSubDescriptor = new JPEGXSSubDescriptor(header_metadata);
    mFileDescriptor->appendSubDescriptors(mJPEGXSSubDescriptor);

    GenericPictureEssenceDescriptor *pict_descriptor = dynamic_cast<GenericPictureEssenceDescriptor*>(mFileDescriptor);
    pict_descriptor->setFrameLayout(MXF_FULL_FRAME);

    PictureMXFDescriptorHelper::UpdateFileDescriptor();

    return mFileDescriptor;
}


void JPEGXSMXFDescriptorHelper::UpdateFileDescriptor()
{
    // Currently only support progressive video frame layout
    GenericPictureEssenceDescriptor *pict_descriptor = dynamic_cast<GenericPictureEssenceDescriptor*>(mFileDescriptor);

    pict_descriptor->setStoredWidth(mStoredWidth);
    pict_descriptor->setStoredHeight(mStoredHeight);
    pict_descriptor->setDisplayWidth(mStoredWidth);
    pict_descriptor->setDisplayHeight(mStoredHeight);

    jxs_subsampling(mComponentTable.empty() ? 0 : &mComponentTable[0], mComponentTable.size(), mProfile,
                    &mHorizontalSubSampling, &mVerticalSubSampling);
    pict_descriptor->setPictureEssenceCoding(*get_jxs_profile_info(mProfile)->coding_label);

    pict_descriptor->setSampledWidth(pict_descriptor->getStoredWidth());
    pict_descriptor->setSampledHeight(pict_descriptor->getStoredHeight());
    pict_descriptor->setSampledXOffset(0);
    pict_descriptor->setSampledYOffset(0);

    CDCIEssenceDescriptor *cdci_descriptor = dynamic_cast<CDCIEssenceDescriptor*>(mFileDescriptor);
    if (cdci_descriptor) {
        cdci_descriptor->setPaddingBits(0);
        if (!mComponentTable.empty())
            cdci_descriptor->setComponentDepth(mComponentTable[4]);
        if (mHorizontalSubSampling > 0 && mVerticalSubSampling > 0)
        {
            cdci_descriptor->setHorizontalSubsampling(mHorizontalSubSampling);
            cdci_descriptor->setVerticalSubsampling(mVerticalSubSampling);
        }
    }

    RGBAEssenceDescriptor *rgba_descriptor = dynamic_cast<RGBAEssenceDescriptor*>(mFileDescriptor);
    if (rgba_descriptor) {
        // Include fill in the pixel layout
        if (mJPEGXSSubDescriptor)
        {
            mxfRGBALayout pixel_layout;
            for (int i = 0; i < 8; i++)
            {
                pixel_layout.components[i].code = 0;
                pixel_layout.components[i].depth = 0;
            }
                
            if (!mComponentTable.empty())
            {
                pixel_layout.components[0].code = 'R';
                pixel_layout.components[0].depth = mComponentTable[4];
                pixel_layout.components[1].code = 'G';
                pixel_layout.components[1].depth = mComponentTable[6];
                pixel_layout.components[2].code = 'B';
                pixel_layout.components[2].depth = mComponentTable[8];

                rgba_descriptor->setPixelLayout(pixel_layout);
            }

        }
    }

    PictureMXFDescriptorHelper::UpdateFileDescriptor();
    
}

void JPEGXSMXFDescriptorHelper::UpdateFileDescriptor(FileDescriptor *file_desc_in)
{
#define SET_PROPERTY(dst, src, name)                    \
    if ((src)->have##name() && !(dst)->have##name())    \
        (dst)->set##name((src)->get##name());

    GenericPictureEssenceDescriptor *comp_desc = dynamic_cast<GenericPictureEssenceDescriptor*>(mFileDescriptor);
    GenericPictureEssenceDescriptor *comp_desc_in = dynamic_cast<GenericPictureEssenceDescriptor*>(file_desc_in);

    if (comp_desc_in->haveFrameLayout() && comp_desc_in->getFrameLayout() != MXF_FULL_FRAME)
        BMX_EXCEPTION(("Only progressive video frame layout is currently supported"));

    SET_PROPERTY(comp_desc, comp_desc_in, FrameLayout)
    SET_PROPERTY(comp_desc, comp_desc_in, SignalStandard)
    SET_PROPERTY(comp_desc, comp_desc_in, AspectRatio)
    SET_PROPERTY(comp_desc, comp_desc_in, ActiveFormatDescriptor)
    SET_PROPERTY(comp_desc, comp_desc_in, VideoLineMap)
    if ((mFlavour & MXFDESC_IMF_FLAVOUR)) {
        BMX_ASSERT(comp_desc->getFrameLayout() == MXF_FULL_FRAME);
        comp_desc->setDisplayF2Offset(0);
    }
    else {
        SET_PROPERTY(comp_desc, comp_desc_in, FieldDominance)
        SET_PROPERTY(comp_desc, comp_desc_in, DisplayF2Offset)
    }
    SET_PROPERTY(comp_desc, comp_desc_in, CaptureGamma)
    SET_PROPERTY(comp_desc, comp_desc_in, CodingEquations)
    SET_PROPERTY(comp_desc, comp_desc_in, ColorPrimaries)

    SET_PROPERTY(comp_desc, comp_desc_in, MasteringDisplayPrimaries)
    SET_PROPERTY(comp_desc, comp_desc_in, MasteringDisplayWhitePointChromaticity)
    SET_PROPERTY(comp_desc, comp_desc_in, MasteringDisplayMaximumLuminance)
    SET_PROPERTY(comp_desc, comp_desc_in, MasteringDisplayMinimumLuminance)

    SET_PROPERTY(comp_desc, comp_desc_in, ActiveWidth)
    SET_PROPERTY(comp_desc, comp_desc_in, ActiveHeight)
    SET_PROPERTY(comp_desc, comp_desc_in, ActiveXOffset)
    SET_PROPERTY(comp_desc, comp_desc_in, ActiveYOffset)

    SET_PROPERTY(comp_desc, comp_desc_in, AlternativeCenterCuts);

    if (dynamic_cast<CDCIEssenceDescriptor*>(mFileDescriptor)) {
        CDCIEssenceDescriptor *cdci_desc = dynamic_cast<CDCIEssenceDescriptor*>(mFileDescriptor);
        CDCIEssenceDescriptor *cdci_desc_in = dynamic_cast<CDCIEssenceDescriptor*>(file_desc_in);

        if (!cdci_desc->haveColorSiting() && cdci_desc_in->haveColorSiting())
            SetColorSitingMod(cdci_desc_in->getColorSiting());
        SET_PROPERTY(cdci_desc, cdci_desc_in, BlackRefLevel)
        SET_PROPERTY(cdci_desc, cdci_desc_in, WhiteReflevel)
        SET_PROPERTY(cdci_desc, cdci_desc_in, ColorRange)
    }

    if (dynamic_cast<RGBAEssenceDescriptor*>(mFileDescriptor)) {
        RGBAEssenceDescriptor *rgba_desc = dynamic_cast<RGBAEssenceDescriptor*>(mFileDescriptor);
        RGBAEssenceDescriptor *rgba_desc_in = dynamic_cast<RGBAEssenceDescriptor*>(file_desc_in);

        SET_PROPERTY(rgba_desc, rgba_desc_in, ComponentMaxRef)
        SET_PROPERTY(rgba_desc, rgba_desc_in, ComponentMinRef)
        SET_PROPERTY(rgba_desc, rgba_desc_in, ScanningDirection)
    }
}

void JPEGXSMXFDescriptorHelper::UpdateFileDescriptor(JXSEssenceParser *essence_parser)
{
    mJPEGXSSubDescriptor->setJPEGXSPpih(essence_parser->GetJPEGXSPpih());
    mJPEGXSSubDescriptor->setJPEGXSPlev(essence_parser->GetJPEGXSPlev());
    mJPEGXSSubDescriptor->setJPEGXSWf(essence_parser->GetJPEGXSWf());
    mJPEGXSSubDescriptor->setJPEGXSHf(essence_parser->GetJPEGXSHf());
    mJPEGXSSubDescriptor->setJPEGXSNc(essence_parser->GetJPEGXSNc());
    mJPEGXSSubDescriptor->setJPEGXSHsl(essence_parser->GetJPEGXSHsl());

    mxfpp::ByteArray tmpArr;
    bmx::ByteArray arr = essence_parser->GetJPEGXSComponentTable();
    tmpArr.data = arr.GetBytes();
    tmpArr.length = (uint16_t)(essence_parser->GetJPEGXSComponentTable()).GetSize();
    
    mJPEGXSSubDescriptor->setJPEGXSComponentTable(tmpArr);
    mJPEGXSSubDescriptor->setJPEGXSCw(essence_parser->GetJPEGXSCw());
    if (essence_parser->GetJPEGXSMaximumBitRate() != 0)
        mJPEGXSSubDescriptor->setJPEGXSMaximumBitRate(essence_parser->GetJPEGXSMaximumBitRate());

    GenericPictureEssenceDescriptor *pict_descriptor = dynamic_cast<GenericPictureEssenceDescriptor*>(mFileDescriptor);
    pict_descriptor->setFrameLayout(MXF_FULL_FRAME);

    mProfile = get_jxs_profile_from_ppih(essence_parser->GetJPEGXSPpih());

    jxs_subsampling(arr.GetBytes(), arr.GetSize(), mProfile, &mHorizontalSubSampling, &mVerticalSubSampling);
    pict_descriptor->setPictureEssenceCoding(*get_jxs_profile_info(mProfile)->coding_label);

    // These are also set during parsing
    pict_descriptor->setDisplayWidth(essence_parser->GetStoredWidth());
    pict_descriptor->setDisplayHeight(essence_parser->GetStoredHeight());
    pict_descriptor->setSampledWidth(essence_parser->GetStoredWidth());
    pict_descriptor->setSampledHeight(essence_parser->GetStoredHeight());
    pict_descriptor->setStoredWidth(essence_parser->GetStoredWidth());
    pict_descriptor->setStoredHeight(essence_parser->GetStoredHeight());
    pict_descriptor->setSampledXOffset(0);
    pict_descriptor->setSampledYOffset(0);

    if (!BMX_OPT_PROP_IS_SET(mAspectRatio)) {
        Rational aspect_ratio;
        aspect_ratio.numerator = (int32_t)essence_parser->GetStoredWidth();
        aspect_ratio.denominator = (int32_t)essence_parser->GetStoredHeight();
        SetAspectRatio(reduce_rational(aspect_ratio));
    }
    
    CDCIEssenceDescriptor *cdci_descriptor = dynamic_cast<CDCIEssenceDescriptor*>(mFileDescriptor);
    if (cdci_descriptor) {
        cdci_descriptor->setPaddingBits(0);
        cdci_descriptor->setComponentDepth((essence_parser->GetJPEGXSComponentTable()).GetBytes()[4]);
        if (mHorizontalSubSampling > 0 && mVerticalSubSampling > 0)
        {
            cdci_descriptor->setHorizontalSubsampling(mHorizontalSubSampling);
            cdci_descriptor->setVerticalSubsampling(mVerticalSubSampling);
        }
    }

    RGBAEssenceDescriptor *rgba_descriptor = dynamic_cast<RGBAEssenceDescriptor*>(mFileDescriptor);
    if (rgba_descriptor) {
        // Include fill in the pixel layout
        mxfRGBALayout pixel_layout;

        for (int i = 0; i < 8; i++)
        {
            pixel_layout.components[i].code = 0;
            pixel_layout.components[i].depth = 0;
        }

        pixel_layout.components[0].code = 'R';
        pixel_layout.components[0].depth = essence_parser->GetJPEGXSComponentTable().GetBytes()[4];
        pixel_layout.components[1].code = 'G';
        pixel_layout.components[1].depth = essence_parser->GetJPEGXSComponentTable().GetBytes()[6];
        pixel_layout.components[2].code = 'B';
        pixel_layout.components[2].depth = essence_parser->GetJPEGXSComponentTable().GetBytes()[8];
        pixel_layout.components[3].code = 0;
        pixel_layout.components[3].depth = 0;
        rgba_descriptor->setPixelLayout(pixel_layout);
    }
    PictureMXFDescriptorHelper::UpdateFileDescriptor();
}

mxfUL JPEGXSMXFDescriptorHelper::ChooseEssenceContainerUL() const
{
    return MXF_EC_L(MXFGCFrameWrappedProgressiveJPEGXSPictures);
}

