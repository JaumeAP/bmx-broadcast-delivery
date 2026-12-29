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

#ifndef BMX_COMMON_OPTIONS_H_
#define BMX_COMMON_OPTIONS_H_

#include <map>
#include <string>
#include <utility>
#include <vector>

#include <libMXF++/MXF.h>

#include <bmx/clip_writer/ClipWriter.h>
#include <bmx/as02/AS02PictureTrack.h>
#include <bmx/essence_parser/DVEssenceParser.h>
#include <bmx/essence_parser/MPEG2EssenceParser.h>
#include <bmx/essence_parser/AVCEssenceParser.h>
#include <bmx/essence_parser/AVCIRawEssenceReader.h>
#include <bmx/essence_parser/MJPEGEssenceParser.h>
#include <bmx/essence_parser/RDD36EssenceParser.h>
#include <bmx/essence_parser/J2CEssenceParser.h>
#include <bmx/essence_parser/VC3EssenceParser.h>
#include <bmx/essence_parser/VC2EssenceParser.h>
#include <bmx/essence_parser/JXSEssenceParser.h>
#include <bmx/essence_parser/IABEssenceParser.h>
#include <bmx/essence_parser/RawEssenceReader.h>
#include <bmx/essence_parser/FileEssenceSource.h>
#include <bmx/essence_parser/KLVEssenceSource.h>
#include <bmx/essence_parser/KLVEssenceReader.h>
#include <bmx/essence_parser/FilePatternEssenceSource.h>
#include <bmx/essence_parser/D10RawEssenceReader.h>
#include <bmx/essence_parser/MPEG2AspectRatioFilter.h>
#include <bmx/mxf_helper/RDD36MXFDescriptorHelper.h>
#include <bmx/wave/WaveFileIO.h>
#include <bmx/wave/WaveFileChunk.h>
#include <bmx/wave/WaveReader.h>
#include <bmx/wave/WaveCHNA.h>
#include <bmx/essence_parser/SoundConversion.h>
#include <bmx/URI.h>
#include <bmx/MXFUtils.h>
#include <bmx/Utils.h>
#include <bmx/Version.h>
#include <bmx/apps/AppMCALabelHelper.h>
#include <bmx/apps/AppUtils.h>
#include <bmx/apps/TimedTextManifestParser.h>
#include <bmx/apps/ADMCHNATextFileHelper.h>
#include <bmx/as11/AS11Labels.h>
#include <bmx/as10/AS10ShimNames.h>
#include <bmx/as10/AS10MPEG2Validator.h>
#include <bmx/as10/AS10RDD9Validator.h>
#include <bmx/apps/AS11Helper.h>
#include <bmx/apps/AS10Helper.h>
#include <bmx/BMXException.h>
#include <bmx/Logging.h>

namespace bmx
{

static const char DEFAULT_BEXT_ORIGINATOR[] = "bmx";

// The output settings that raw2bmx and bmxtranswrap take with the same options
struct CommonOptions
{
    const char *log_filename;
    LogLevel log_level;
    ClipWriterType clip_type;
    ClipSubType clip_sub_type;
    const char *output_name;
    std::map<EssenceType, std::string> filename_essence_type_names;
    bool product_info_set;
    std::string company_name;
    std::string product_name;
    mxfProductVersion product_version;
    std::string version_string;
    UUID product_uid;
    Timestamp creation_date;
    bool creation_date_set;
    const char *start_timecode_str;
    const char *clip_name;
    int64_t duration;
    bool realtime;
    float rt_factor;
    bool ps_avcihead;
    MICType mic_type;
    MICScope ess_component_mic_scope;
    const char *mpeg_descr_defaults_name;
    bool mpeg_descr_frame_checks;
    bool as10_loose_checks;
    bool print_mpeg_checks;
    int max_mpeg_check_same_warn_messages;
    const char *shim_id;
    const char *shim_annot;
    const char *partition_interval_str;
    bool fixed_partition_interval;
    const char *segmentation_filename;
    bool single_pass;
    bool no_tc_track;
    bool min_part;
    bool body_part;
    bool repeat_index;
    bool mp_track_num;
    bool aes3;
    bool kag_size_512;
    bool op1a_system_item;
    bool op1a_primary_package;
    bool op1a_index_follows;
    bool st379_2;
    bool op1a_clip_wrap;
    bool ard_zdf_hdf_profile;
    bool ard_zdf_xdf_profile;
    uint8_t d10_mute_sound_flags;
    uint8_t d10_invalid_sound_flags;
    const char *project_name;
    const char *tape_name;
    const char *import_name;
    std::map<std::string, std::string> user_comments;
    AvidUMIDType avid_umid_type;
    UMID mp_uid;
    bool mp_uid_set;
    Timestamp mp_created;
    bool mp_created_set;
    UMID fp_uid;
    bool fp_uid_set;
    UMID psp_uid;
    bool psp_uid_set;
    Timestamp psp_created;
    bool psp_created_set;
    bool allow_no_avci_head;
    bool avid_gf;
    int64_t avid_gf_duration;
    bool force_no_avci_head;
    const char *originator;
    bool dump_track_map;
    bool dump_track_map_exit;
    BMX_OPT_PROP_DECL(uint32_t, head_fill);
    std::vector<std::pair<std::string, std::string>> track_mca_labels;
    bool use_avc_subdesc;
    UL audio_layout_mode_label;
};

typedef enum
{
    COMMON_OPTION_NOT_MATCHED,
    COMMON_OPTION_PARSED,
    COMMON_OPTION_INVALID, // the error is printed
} CommonOptionResult;

void init_common_options(CommonOptions *options);

// Parses argv[*index] and, if the option takes any, its arguments, leaving *index at the last argument read.
// usage is called before an error message.
CommonOptionResult parse_common_option(int argc, const char **argv, int *index, CommonOptions *options,
                                       void (*usage)(const char *));

}; // namespace bmx

#endif
