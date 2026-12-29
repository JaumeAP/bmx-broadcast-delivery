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

#include "EssenceOptions.h"
#include <bmx/MXFUtils.h>
#include <bmx/Utils.h>
#include <bmx/apps/AppUtils.h>
#include <bmx/BMXException.h>

using namespace std;
using namespace bmx;

void bmx::init_essence_options(EssenceOptions *options)
{
    BMX_OPT_PROP_DEFAULT(options->aspect_ratio, ASPECT_RATIO_16_9);
    BMX_OPT_PROP_DEFAULT(options->afd, 0);
    BMX_OPT_PROP_DEFAULT(options->signal_standard, MXF_SIGNAL_STANDARD_NONE);
    BMX_OPT_PROP_DEFAULT(options->frame_layout, MXF_FULL_FRAME);
    BMX_OPT_PROP_DEFAULT(options->field_dominance, 1);
    BMX_OPT_PROP_DEFAULT(options->video_line_map, g_Null_Video_Line_Map);
    BMX_OPT_PROP_DEFAULT(options->transfer_ch, g_Null_UL);
    BMX_OPT_PROP_DEFAULT(options->coding_equations, g_Null_UL);
    BMX_OPT_PROP_DEFAULT(options->color_primaries, g_Null_UL);
    BMX_OPT_PROP_DEFAULT(options->color_siting, MXF_COLOR_SITING_UNKNOWN);
    BMX_OPT_PROP_DEFAULT(options->black_ref_level, 0);
    BMX_OPT_PROP_DEFAULT(options->white_ref_level, 0);
    BMX_OPT_PROP_DEFAULT(options->color_range, 0);
    BMX_OPT_PROP_DEFAULT(options->comp_max_ref, 0);
    BMX_OPT_PROP_DEFAULT(options->comp_min_ref, 0);
    BMX_OPT_PROP_DEFAULT(options->scan_dir, 0);
    BMX_OPT_PROP_DEFAULT(options->display_primaries, g_Null_Three_Color_Primaries);
    BMX_OPT_PROP_DEFAULT(options->display_white_point, g_Null_Color_Primary);
    BMX_OPT_PROP_DEFAULT(options->display_max_luma, 0);
    BMX_OPT_PROP_DEFAULT(options->display_min_luma, 0);
    parse_vc2_mode("1", &options->vc2_mode_flags);
    BMX_OPT_PROP_DEFAULT(options->rdd36_opaque, false);
    BMX_OPT_PROP_DEFAULT(options->active_width, 0);
    BMX_OPT_PROP_DEFAULT(options->active_height, 0);
    BMX_OPT_PROP_DEFAULT(options->active_x_offset, 0);
    BMX_OPT_PROP_DEFAULT(options->active_y_offset, 0);
    BMX_OPT_PROP_DEFAULT(options->display_f2_offset, 0);
    BMX_OPT_PROP_DEFAULT(options->center_cut_4_3, false);
    BMX_OPT_PROP_DEFAULT(options->center_cut_14_9, false);
    BMX_OPT_PROP_DEFAULT(options->ref_image_edit_rate, g_Null_Rational);
    BMX_OPT_PROP_DEFAULT(options->ref_audio_align_level, 0);
    options->set_bs_aspect_ratio = false;
    BMX_OPT_PROP_DEFAULT(options->locked, false);
    BMX_OPT_PROP_DEFAULT(options->aes3_non_audio, 0);
    BMX_OPT_PROP_DEFAULT(options->audio_ref_level, 0);
    BMX_OPT_PROP_DEFAULT(options->dial_norm, 0);
    options->anc_const_size = 0;
    options->vbi_const_size = 0;
}

EssenceOptionResult bmx::parse_essence_option(int argc, const char **argv, int *index, EssenceOptions *options,
                                              void (*usage)(const char *))
{
    int value, num, den;
    unsigned int uvalue;
    mxfThreeColorPrimaries three_color_primaries;
    mxfColorPrimary color_primary;
    Rational rate;

    if (strcmp(argv[*index], "-a") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int_pair(argv[*index + 1], ':', &num, &den) || num <= 0 || den <= 0) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        options->aspect_ratio.numerator = num;
        options->aspect_ratio.denominator = den;
        BMX_OPT_PROP_MARK(options->aspect_ratio, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--bsar") == 0) {
        options->set_bs_aspect_ratio = true;
    } else if (strcmp(argv[*index], "--afd") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &value) || value < 0 || value > 255) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->afd, (uint8_t)value);
        (*index)++;
    } else if (strcmp(argv[*index], "--signal-std") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_signal_standard(argv[*index + 1], &options->signal_standard)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->signal_standard, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--frame-layout") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_frame_layout(argv[*index + 1], &options->frame_layout)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->frame_layout, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--field-dom") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_field_dominance(argv[*index + 1], &options->field_dominance)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->field_dominance, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--video-line-map") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_video_line_map(argv[*index + 1], &options->video_line_map)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->video_line_map, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--transfer-ch") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_transfer_ch(argv[*index + 1], &options->transfer_ch)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->transfer_ch, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--coding-eq") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_coding_equations(argv[*index + 1], &options->coding_equations)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->coding_equations, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--color-prim") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_color_primaries(argv[*index + 1], &options->color_primaries)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->color_primaries, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--color-siting") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_color_siting(argv[*index + 1], &options->color_siting)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->color_siting, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--black-level") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->black_ref_level, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--white-level") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->white_ref_level, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--color-range") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->color_range, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--comp-max-ref") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->comp_max_ref, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--comp-min-ref") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->comp_min_ref, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--scan-dir") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue) || uvalue > 255) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->scan_dir, (uint8_t)uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--display-primaries") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_three_color_primaries(argv[*index + 1], &three_color_primaries)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->display_primaries, three_color_primaries);
        (*index)++;
    } else if (strcmp(argv[*index], "--display-white-point") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_color_primary(argv[*index + 1], &color_primary)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->display_white_point, color_primary);
        (*index)++;
    } else if (strcmp(argv[*index], "--display-max-luma") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->display_max_luma, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--display-min-luma") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->display_min_luma, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--rdd36-opaque") == 0) {
        BMX_OPT_PROP_SET(options->rdd36_opaque, true);
    } else if (strcmp(argv[*index], "--active-width") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->active_width, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--active-height") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->active_height, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--active-x-offset") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->active_x_offset, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--active-y-offset") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->active_y_offset, uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--display-f2-offset") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &value)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->display_f2_offset, value);
        (*index)++;
    } else if (strcmp(argv[*index], "--center-cut-4-3") == 0) {
        BMX_OPT_PROP_SET(options->center_cut_4_3, true);
    } else if (strcmp(argv[*index], "--center-cut-14-9") == 0) {
        BMX_OPT_PROP_SET(options->center_cut_14_9, true);
    } else if (strcmp(argv[*index], "--locked") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_bool(argv[*index + 1], &options->locked)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_MARK(options->locked, true);
        (*index)++;
    } else if (strcmp(argv[*index], "--aes3-non-audio") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        unsigned int word_length;
        if (sscanf(argv[*index + 1], "%u", &word_length) != 1 ||
            (word_length != 16 && word_length != 20 && word_length != 24)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->aes3_non_audio, word_length);
        (*index)++;
    } else if (strcmp(argv[*index], "--audio-ref") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &value) || value < -128 || value > 127) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->audio_ref_level, (int8_t)value);
        (*index)++;
    } else if (strcmp(argv[*index], "--dial-norm") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &value) || value < -128 || value > 127) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->dial_norm, (int8_t)value);
        (*index)++;
    } else if (strcmp(argv[*index], "--ref-image-edit-rate") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_frame_rate(argv[*index + 1], &rate)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->ref_image_edit_rate, rate);
        (*index)++;
    } else if (strcmp(argv[*index], "--ref-audio-align-level") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &value) || value < -128 || value > 127) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        BMX_OPT_PROP_SET(options->ref_audio_align_level, (int8_t)value);
        (*index)++;
    } else if (strcmp(argv[*index], "--anc-const") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        options->anc_const_size = (uint32_t)(uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--vbi-const") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_int(argv[*index + 1], &uvalue)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        options->vbi_const_size = (uint32_t)(uvalue);
        (*index)++;
    } else if (strcmp(argv[*index], "--vc2-mode") == 0) {
        if (*index + 1 >= argc) {
            usage(argv[0]);
            fprintf(stderr, "Missing argument for Option '%s'\n", argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        if (!parse_vc2_mode(argv[*index + 1], &options->vc2_mode_flags)) {
            usage(argv[0]);
            fprintf(stderr, "Invalid value '%s' for Option '%s'\n", argv[*index + 1], argv[*index]);
            return ESSENCE_OPTION_INVALID;
        }
        (*index)++;
    } else {
        return ESSENCE_OPTION_NOT_MATCHED;
    }
    return ESSENCE_OPTION_PARSED;
}
