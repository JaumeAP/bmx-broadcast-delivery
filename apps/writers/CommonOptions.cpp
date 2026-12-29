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

#ifdef HAVE_CONFIG_H
#include "config.h"
#endif

#include <cstdio>
#include <cstring>

#include "CommonOptions.h"

using namespace std;
using namespace bmx;

void bmx::init_common_options(CommonOptions *options)
{
    options->log_filename = 0;
    options->log_level = INFO_LOG;
    options->clip_type = CW_OP1A_CLIP_TYPE;
    options->clip_sub_type = NO_CLIP_SUB_TYPE;
    options->output_name = "";
    options->product_info_set = false;
    options->creation_date_set = false;
    options->start_timecode_str = 0;
    options->clip_name = 0;
    options->duration = -1;
    options->realtime = false;
    options->rt_factor = 1.0;
    options->ps_avcihead = false;
    options->mic_type = MD5_MIC_TYPE;
    options->ess_component_mic_scope = ESSENCE_ONLY_MIC_SCOPE;
    options->mpeg_descr_defaults_name = 0;
    options->mpeg_descr_frame_checks = true;
    options->as10_loose_checks = true;
    options->print_mpeg_checks = false;
    options->max_mpeg_check_same_warn_messages = 3;
    options->shim_id = 0;
    options->shim_annot = 0;
    options->partition_interval_str = 0;
    options->fixed_partition_interval = false;
    options->segmentation_filename = 0;
    options->single_pass = false;
    options->no_tc_track = false;
    options->min_part = false;
    options->body_part = false;
    options->repeat_index = false;
    options->mp_track_num = false;
    options->aes3 = false;
    options->kag_size_512 = false;
    options->op1a_system_item = false;
    options->op1a_primary_package = false;
    options->op1a_index_follows = false;
    options->st379_2 = false;
    options->op1a_clip_wrap = false;
    options->ard_zdf_hdf_profile = false;
    options->ard_zdf_xdf_profile = false;
    options->d10_mute_sound_flags = 0;
    options->d10_invalid_sound_flags = 0;
    options->project_name = 0;
    options->tape_name = 0;
    options->import_name = 0;
    options->avid_umid_type = AAFSDK_UMID_TYPE;
    options->mp_uid = g_Null_UMID;
    options->mp_uid_set = false;
    options->mp_created_set = false;
    options->fp_uid = g_Null_UMID;
    options->fp_uid_set = false;
    options->psp_uid = g_Null_UMID;
    options->psp_uid_set = false;
    options->psp_created_set = false;
    options->allow_no_avci_head = false;
    options->avid_gf = false;
    options->avid_gf_duration = -1;
    options->force_no_avci_head = false;
    options->originator = DEFAULT_BEXT_ORIGINATOR;
    options->dump_track_map = false;
    options->dump_track_map_exit = false;
    BMX_OPT_PROP_DEFAULT(options->head_fill, 0);
    options->use_avc_subdesc = false;
    options->audio_layout_mode_label = g_Null_UL;
}

CommonOptionResult bmx::parse_common_option(int argc, const char **argv, int *index, CommonOptions *options,
                                            void (*usage)(const char *))
{
    int64_t i64value;

    if (strcmp(argv[*index], "-l") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->log_filename = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--log-level") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_log_level(argv[*index + 1], &options->log_level)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "-t") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_clip_type(argv[*index + 1], &options->clip_type, &options->clip_sub_type)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "-o") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->output_name = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--ess-type-names") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_essence_type_names(argv[*index + 1], &options->filename_essence_type_names)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--prod-info") == 0) {
        if (*index + 5 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing arguments for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_product_info(&argv[*index + 1], 5, &options->company_name, &options->product_name,
                                &options->product_version, &options->version_string, &options->product_uid)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid values '%s' etc. for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->product_info_set = true;
        (*index) += 5;
    } else if (strcmp(argv[*index], "--create-date") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_timestamp(argv[*index + 1], &options->creation_date)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->creation_date_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "-y") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->start_timecode_str = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--clip") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->clip_name = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--dur") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &options->duration) || options->duration < 0) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--rt") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_float(argv[*index + 1], &options->rt_factor) || options->rt_factor <= 0.0) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->realtime = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--ps-avcihead") == 0) {
        options->ps_avcihead = true;
    } else if (strcmp(argv[*index], "--mic-type") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_mic_type(argv[*index + 1], &options->mic_type)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--mic-file") == 0) {
        options->ess_component_mic_scope = ENTIRE_FILE_MIC_SCOPE;
    } else if (strcmp(argv[*index], "--mpeg-checks") == 0) {
        options->mpeg_descr_frame_checks = true;
        if (*index + 1 < argc) {
            options->mpeg_descr_defaults_name = argv[*index + 1];
            if (*options->mpeg_descr_defaults_name == '-') // optional <name> is not present
                options->mpeg_descr_defaults_name = NULL;
            else
                (*index)++;
        }
    } else if (strcmp(argv[*index], "--loose-checks") == 0) {
        options->as10_loose_checks = true;
    } else if (strcmp(argv[*index], "--print-checks") == 0) {
        options->print_mpeg_checks = true;
    } else if (strcmp(argv[*index], "--max-same-warnings") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &options->max_mpeg_check_same_warn_messages) ||
            options->max_mpeg_check_same_warn_messages < 0) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--shim-id") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->shim_id = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--shim-annot") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->shim_annot = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--part") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->partition_interval_str = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--fixed-part") == 0) {
        options->fixed_partition_interval = true;
    } else if (strcmp(argv[*index], "--seg") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->segmentation_filename = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--single-pass") == 0) {
        options->single_pass = true;
    } else if (strcmp(argv[*index], "--no-tc-track") == 0) {
        options->no_tc_track = true;
    } else if (strcmp(argv[*index], "--min-part") == 0) {
        options->min_part = true;
    } else if (strcmp(argv[*index], "--body-part") == 0) {
        options->body_part = true;
    } else if (strcmp(argv[*index], "--repeat-index") == 0) {
        options->repeat_index = true;
    } else if (strcmp(argv[*index], "--mp-track-num") == 0) {
        options->mp_track_num = true;
    } else if (strcmp(argv[*index], "--aes-3") == 0) {
        options->aes3 = true;
    } else if (strcmp(argv[*index], "--kag-size-512") == 0) {
        options->kag_size_512 = true;
    } else if (strcmp(argv[*index], "--system-item") == 0) {
        options->op1a_system_item = true;
    } else if (strcmp(argv[*index], "--primary-package") == 0) {
        options->op1a_primary_package = true;
    } else if (strcmp(argv[*index], "--index-follows") == 0) {
        options->op1a_index_follows = true;
    } else if (strcmp(argv[*index], "--st379-2") == 0) {
        options->st379_2 = true;
    } else if (strcmp(argv[*index], "--clip-wrap") == 0) {
        options->op1a_clip_wrap = true;
    } else if (strcmp(argv[*index], "--ard-zdf-hdf") == 0) {
        options->ard_zdf_hdf_profile = true;
    } else if (strcmp(argv[*index], "--ard-zdf-xdf") == 0) {
        options->ard_zdf_xdf_profile = true;
    } else if (strcmp(argv[*index], "--d10-mute") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_d10_sound_flags(argv[*index + 1], &options->d10_mute_sound_flags)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--d10-invalid") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_d10_sound_flags(argv[*index + 1], &options->d10_invalid_sound_flags)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--project") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->project_name = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--tape") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->tape_name = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--import") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->import_name = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--comment") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->user_comments["Comments"] = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--desc") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for %s\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->user_comments["Descript"] = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--tag") == 0) {
        if (*index + 2 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument(s) for %s\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->user_comments[argv[*index + 1]] = argv[*index + 2];
        (*index) += 2;
    } else if (strcmp(argv[*index], "--umid-type") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_avid_umid_type(argv[*index + 1], &options->avid_umid_type)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else if (strcmp(argv[*index], "--mp-uid") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_umid(argv[*index + 1], &options->mp_uid)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->mp_uid_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--mp-created") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_timestamp(argv[*index + 1], &options->mp_created)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->mp_created_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--fp-uid") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_umid(argv[*index + 1], &options->fp_uid)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->fp_uid_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--psp-uid") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_umid(argv[*index + 1], &options->psp_uid)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->psp_uid_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--psp-created") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_timestamp(argv[*index + 1], &options->psp_created)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->psp_created_set = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--allow-no-avci-head") == 0) {
        options->allow_no_avci_head = true;
    } else if (strcmp(argv[*index], "--avid-gf") == 0) {
        options->avid_gf = true;
    } else if (strcmp(argv[*index], "--avid-gf-dur") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &options->avid_gf_duration) || options->avid_gf_duration < 0) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->avid_gf = true;
        (*index)++;
    } else if (strcmp(argv[*index], "--force-no-avci-head") == 0) {
        options->force_no_avci_head = true;
    } else if (strcmp(argv[*index], "--orig") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->originator = argv[*index + 1];
        (*index)++;
    } else if (strcmp(argv[*index], "--dump-track-map") == 0) {
        options->dump_track_map = true;
    } else if (strcmp(argv[*index], "--dump-track-map-exit") == 0) {
        options->dump_track_map = true;
        options->dump_track_map_exit = true;
    } else if (strcmp(argv[*index], "--head-fill") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!parse_bytes_size(argv[*index + 1], &i64value) || i64value > UINT32_MAX) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->head_fill, (uint32_t)i64value);
        (*index)++;
    } else if (strcmp(argv[*index], "--track-mca-labels") == 0) {
        if (*index + 3 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument(s) for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        options->track_mca_labels.push_back(make_pair(argv[*index + 1], argv[*index + 2]));
        (*index) += 2;
    } else if (strcmp(argv[*index], "--use-avc-subdesc") == 0) {
        options->use_avc_subdesc = true;
    } else if (strcmp(argv[*index], "--audio-layout") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        if (!AppMCALabelHelper::ParseAudioLayoutMode(argv[*index + 1], &options->audio_layout_mode_label) &&
            !parse_mxf_auid(argv[*index + 1], &options->audio_layout_mode_label)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return COMMON_OPTION_INVALID;
        }
        (*index)++;
    } else {
        return COMMON_OPTION_NOT_MATCHED;
    }
    return COMMON_OPTION_PARSED;
}
