/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

// Unit tests of the MXF descriptor helpers

#include <libMXF++/MXF.h>

#include <bmx/BMXException.h>
#include <bmx/Utils.h>
#include <bmx/essence_parser/JXSEssenceParser.h>
#include <bmx/mxf_helper/JPEGXSMXFDescriptorHelper.h>

#include "unit_test.h"

using namespace std;
using namespace bmx;
using namespace unit_test;
using mxfpp::CDCIEssenceDescriptor;
using mxfpp::DataModel;
using mxfpp::HeaderMetadata;
using mxfpp::IABChannelSubDescriptor;
using mxfpp::IABDescriptor;
using mxfpp::WaveAudioDescriptor;

// A JPEG XS CDCI descriptor helper with its file descriptor created in its own header metadata
class JXSDescriptorFixture
{
public:
    JXSDescriptorFixture() : mHeaderMetadata(&mDataModel) { mHelper.SetEssenceType(JPEGXS_CDCI); }

    // Sets the values that UpdateFileDescriptor() without a parser uses
    void SetStored(uint32_t profile, uint32_t width, uint32_t height)
    {
        mHelper.SetJXSProfile(profile);
        mHelper.SetStoredWidth(width);
        mHelper.SetStoredHeight(height);
    }

    // Creates the file descriptor; the helper values set before are used
    void Create() { mHelper.CreateFileDescriptor(&mHeaderMetadata); }

    JPEGXSMXFDescriptorHelper *GetHelper() { return &mHelper; }

    CDCIEssenceDescriptor *GetCDCI() { return dynamic_cast<CDCIEssenceDescriptor *>(mHelper.GetFileDescriptor()); }

    // Checks the subsampling of the CDCI descriptor; 0 means that it must not be set
    void CheckSubsampling(uint32_t horizontal, uint32_t vertical, const string &where)
    {
        CDCIEssenceDescriptor *cdci = GetCDCI();
        CHECK_MSG(cdci != 0, where);
        if (!cdci)
            return;
        if (horizontal == 0) {
            CHECK_MSG(!cdci->haveHorizontalSubsampling() && !cdci->haveVerticalSubsampling(), where);
            return;
        }
        CHECK_MSG(cdci->haveHorizontalSubsampling() && cdci->haveVerticalSubsampling(), where);
        if (cdci->haveHorizontalSubsampling() && cdci->haveVerticalSubsampling()) {
            CHECK_MSG(cdci->getHorizontalSubsampling() == horizontal, where + ": horizontal " +
                                                                          value_text(cdci->getHorizontalSubsampling()) +
                                                                          ", expected " + value_text(horizontal));
            CHECK_MSG(cdci->getVerticalSubsampling() == vertical, where + ": vertical " +
                                                                      value_text(cdci->getVerticalSubsampling()) +
                                                                      ", expected " + value_text(vertical));
        }
    }

private:
    JXSDescriptorFixture(const JXSDescriptorFixture &);
    JXSDescriptorFixture &operator=(const JXSDescriptorFixture &);

private:
    DataModel mDataModel;
    HeaderMetadata mHeaderMetadata;
    JPEGXSMXFDescriptorHelper mHelper;
};

// Profile table: picture header Ppih code (ISO/IEC 21122-2 Table A.7), (H, V) subsampling and coding
// label per profile. H and V are 0 if the profile does not fix the chroma format. The last entries have
// a Profile or a Ppih code that bmx has no label for and get the Unrestricted label.
struct JXSProfile
{
    uint32_t profile;
    uint16_t ppih;
    uint32_t h;
    uint32_t v;
    mxfUL label;
};

static const JXSProfile JXS_PROFILES[] = {
    {Profile_Unrestricted, 0x0000, 0, 0, MXF_CMDEF_L(JPEGXSUnrestrictedCodestream)},
    {Profile_Main422, 0x3540, 2, 1, MXF_CMDEF_L(JPEGXSMain422_10Profile)},
    {Profile_Main444, 0x3a40, 1, 1, MXF_CMDEF_L(JPEGXSMain444_12Profile)},
    {Profile_Main4444, 0x3e40, 1, 1, MXF_CMDEF_L(JPEGXSMain4444_12Profile)},
    {Profile_Light422, 0x1500, 2, 1, MXF_CMDEF_L(JPEGXSLight422_10Profile)},
    {Profile_Light444, 0x1a00, 1, 1, MXF_CMDEF_L(JPEGXSLight444_12Profile)},
    {Profile_LightSubline, 0x2500, 2, 1, MXF_CMDEF_L(JPEGXSLightSubline422_10Profile)},
    {Profile_High444, 0x4a40, 1, 1, MXF_CMDEF_L(JPEGXSHigh444_12Profile)},
    {Profile_High4444, 0x4e40, 1, 1, MXF_CMDEF_L(JPEGXSHigh4444_12Profile)},
    {0x7f, 0x3240, 0, 0, MXF_CMDEF_L(JPEGXSUnrestrictedCodestream)}, // Main 420.12
    {0x7f, 0x4a44, 0, 0, MXF_CMDEF_L(JPEGXSUnrestrictedCodestream)}, // CHigh 444.12
    {0x7f, 0x0002, 0, 0, MXF_CMDEF_L(JPEGXSUnrestrictedCodestream)}, // Profile_Main422 value
};

static const JXSProfile *find_jxs_profile_by_ppih(uint16_t ppih)
{
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(JXS_PROFILES); i++) {
        if (JXS_PROFILES[i].ppih == ppih)
            return &JXS_PROFILES[i];
    }
    return &JXS_PROFILES[0];
}

// UpdateFileDescriptor with a parser: the component table sampling factors of component 1 give the
// subsampling, and the profile gives it if component 1 has no sampling factors
static void test_jxs_helper_parser()
{
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(JXS_TEST_FILES); i++) {
        string where = JXS_TEST_FILES[i].name;
        vector<unsigned char> data = read_binary_file(data_path(JXS_TEST_FILES[i].name));

        JXSEssenceParser parser;
        CHECK_NO_THROW(parser.ParseFrameInfo(&data[0], (uint32_t)data.size()));
        {
            JXSDescriptorFixture fixture;
            fixture.Create();
            CHECK_NO_THROW(fixture.GetHelper()->UpdateFileDescriptor(&parser));
            fixture.CheckSubsampling(JXS_TEST_FILES[i].horizontal_subsampling, JXS_TEST_FILES[i].vertical_subsampling,
                                     where);
        }

        size_t cdt_offset = find_jxs_marker(data, JXS_CDT_MARKER);
        size_t pih_offset = find_jxs_marker(data, JXS_PIH_MARKER);
        CHECK(cdt_offset != JXS_NO_MARKER && pih_offset != JXS_NO_MARKER);
        if (cdt_offset == JXS_NO_MARKER || pih_offset == JXS_NO_MARKER)
            continue;

        // component 1 without sampling factors: fall back to the profile's chroma format, if any. The
        // descriptor has no subsampling if the profile doesn't fix it.
        vector<unsigned char> no_sampling = data;
        no_sampling[cdt_offset + 4 + 3] = 0;
        {
            JXSEssenceParser no_sampling_parser;
            CHECK_NO_THROW(no_sampling_parser.ParseFrameInfo(&no_sampling[0], (uint32_t)no_sampling.size()));
            const JXSProfile *profile = find_jxs_profile_by_ppih(no_sampling_parser.GetJPEGXSPpih());
            JXSDescriptorFixture fixture;
            fixture.Create();
            CHECK_NO_THROW(fixture.GetHelper()->UpdateFileDescriptor(&no_sampling_parser));
            fixture.CheckSubsampling(profile->h, profile->v,
                                     where + " without sampling factors, profile " +
                                         value_text(no_sampling_parser.GetJPEGXSPpih()));
        }

        // each Ppih code in the picture header gives its profile's coding label, and its chroma format
        // when component 1 has no sampling factors
        size_t p;
        for (p = 0; p < BMX_ARRAY_SIZE(JXS_PROFILES); p++) {
            string profile_where = where + " without sampling factors, Ppih " + value_text(JXS_PROFILES[p].ppih);
            no_sampling[pih_offset + 8] = (unsigned char)(JXS_PROFILES[p].ppih >> 8);
            no_sampling[pih_offset + 9] = (unsigned char)(JXS_PROFILES[p].ppih & 0xff);
            JXSEssenceParser ppih_parser;
            CHECK_NO_THROW(ppih_parser.ParseFrameInfo(&no_sampling[0], (uint32_t)no_sampling.size()));
            CHECK_MSG(ppih_parser.GetJPEGXSPpih() == JXS_PROFILES[p].ppih, profile_where);
            JXSDescriptorFixture fixture;
            fixture.Create();
            CHECK_NO_THROW(fixture.GetHelper()->UpdateFileDescriptor(&ppih_parser));
            fixture.CheckSubsampling(JXS_PROFILES[p].h, JXS_PROFILES[p].v, profile_where);
            CDCIEssenceDescriptor *cdci = fixture.GetCDCI();
            if (cdci) {
                mxfUL label = cdci->getPictureEssenceCoding();
                CHECK_MSG(mxf_equals_ul(&label, &JXS_PROFILES[p].label), profile_where + ": coding label");
            }
        }
    }
}

// UpdateFileDescriptor without a parser: the profile table gives the subsampling and coding label
static void test_jxs_helper_profiles()
{
    size_t p;
    for (p = 0; p < BMX_ARRAY_SIZE(JXS_PROFILES); p++) {
        string where = "profile " + value_text(JXS_PROFILES[p].profile);
        JXSDescriptorFixture fixture;
        fixture.SetStored(JXS_PROFILES[p].profile, 1920, 1080);
        // used when the profile does not fix the chroma format
        fixture.GetHelper()->SetHorizontalSubsampling(4);
        fixture.GetHelper()->SetVerticalSubsampling(2);
        fixture.Create();
        fixture.GetHelper()->UpdateFileDescriptor();
        CDCIEssenceDescriptor *cdci = fixture.GetCDCI();
        CHECK_MSG(cdci != 0, where);
        if (!cdci)
            continue;
        mxfUL label = cdci->getPictureEssenceCoding();
        CHECK_MSG(mxf_equals_ul(&label, &JXS_PROFILES[p].label), where);
        fixture.CheckSubsampling(JXS_PROFILES[p].h ? JXS_PROFILES[p].h : 4, JXS_PROFILES[p].v ? JXS_PROFILES[p].v : 2,
                                 where);
    }
}

// UpdateFileDescriptor without a parser: the component table set on the helper takes precedence over
// the profile table
static void test_jxs_helper_component_table()
{
    // marker, Lcdt and (Bc, Sx << 4 | Sy) for 3 components
    struct
    {
        unsigned char comp1_sampling;
        uint32_t profile;
        uint32_t h;
        uint32_t v;
    } tests[] = {
        {0x21, Profile_Main444, 2, 1},      // component table 4:2:2, profile 4:4:4
        {0x22, Profile_Main422, 2, 2},      // component table 4:2:0
        {0x11, Profile_Main422, 1, 1},      // component table 4:4:4, profile 4:2:2
        {0x00, Profile_Main422, 2, 1},      // no sampling factors: the profile
        {0x20, Profile_Main444, 1, 1},      // Sy is 0: the profile
        {0x02, Profile_Main444, 1, 1},      // Sx is 0: the profile
        {0x00, Profile_Unrestricted, 0, 0}, // neither: no subsampling
    };
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(tests); i++) {
        string where =
            "component 1 sampling " + value_text(tests[i].comp1_sampling) + ", profile " + value_text(tests[i].profile);
        const unsigned char table_bytes[] = {
            0xff, 0x13, 0x00, 0x08, 10, 0x11, 10, tests[i].comp1_sampling, 10, tests[i].comp1_sampling};
        JXSDescriptorFixture fixture;
        fixture.SetStored(tests[i].profile, 1920, 1080);
        fixture.Create();
        fixture.GetHelper()->SetJPEGXSComponentTable(vector<uint8_t>(table_bytes, table_bytes + sizeof(table_bytes)));
        CHECK_NO_THROW(fixture.GetHelper()->UpdateFileDescriptor());
        fixture.CheckSubsampling(tests[i].h, tests[i].v, where);
        CDCIEssenceDescriptor *cdci = fixture.GetCDCI();
        if (cdci) {
            CHECK_MSG(cdci->haveComponentDepth() && cdci->getComponentDepth() == 10, where);
        }
    }
}

// The IAB descriptor kind decides, whatever the container label says; a Wave descriptor stays Wave
static void test_iab_descriptor_kind()
{
    DataModel data_model;
    HeaderMetadata header_metadata(&data_model);
    IABDescriptor *iab = new IABDescriptor(&header_metadata);
    WaveAudioDescriptor *wave = new WaveAudioDescriptor(&header_metadata);
    const mxfUL labels[] = {MXF_EC_L(IABClipWrapped), MXF_EC_L(IABFrameWrapped), MXF_EC_L(BWFClipWrapped),
                            MXF_EC_L(AES3ClipWrapped)};
    size_t i;
    for (i = 0; i < BMX_ARRAY_SIZE(labels); i++) {
        iab->setEssenceContainer(labels[i]);
        CHECK_MSG(MXFDescriptorHelper::IsSupported(iab, g_Null_UL) == IAB, "label " + value_text(i));
    }
    wave->setEssenceContainer(MXF_EC_L(BWFClipWrapped));
    CHECK(MXFDescriptorHelper::IsSupported(wave, g_Null_UL) == WAVE_PCM);
}

// The items of the IAB Channel SubDescriptor (SMPTE ST 2067-201 Annex E)
static void test_iab_channel_sub_descriptor()
{
    DataModel data_model;
    HeaderMetadata header_metadata(&data_model);
    IABChannelSubDescriptor *channel = new IABChannelSubDescriptor(&header_metadata);
    channel->setIABBedMetaID(4096);
    channel->setIABChannelID(13);
    channel->setIABAudioDescription(0x80);
    CHECK(!channel->haveIABAudioDescriptionText());
    channel->setIABAudioDescriptionText("Music");
    CHECK(channel->getIABBedMetaID() == 4096);
    CHECK(channel->getIABChannelID() == 13);
    CHECK(channel->getIABAudioDescription() == 0x80);
    CHECK(channel->haveIABAudioDescriptionText() && channel->getIABAudioDescriptionText() == "Music");
}

void unit_test::get_mxf_helper_tests(vector<TestCase> *tests)
{
    const TestCase cases[] = {
        UNIT_TEST_CASE(test_jxs_helper_parser),          UNIT_TEST_CASE(test_jxs_helper_profiles),
        UNIT_TEST_CASE(test_jxs_helper_component_table), UNIT_TEST_CASE(test_iab_descriptor_kind),
        UNIT_TEST_CASE(test_iab_channel_sub_descriptor),
    };
    tests->insert(tests->end(), cases, cases + BMX_ARRAY_SIZE(cases));
}
