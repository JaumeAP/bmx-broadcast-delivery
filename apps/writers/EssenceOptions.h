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

#ifndef BMX_ESSENCE_OPTIONS_H_
#define BMX_ESSENCE_OPTIONS_H_

#include <bmx/apps/AppUtils.h>

namespace bmx
{

// The picture, sound and ANC/VBI values that raw2bmx sets for each input and bmxtranswrap for all of them
struct EssenceOptions
{
    bool set_bs_aspect_ratio;
    BMX_OPT_PROP_DECL(Rational, aspect_ratio);
    BMX_OPT_PROP_DECL(uint8_t, afd);
    BMX_OPT_PROP_DECL(MXFSignalStandard, signal_standard);
    BMX_OPT_PROP_DECL(MXFFrameLayout, frame_layout);
    BMX_OPT_PROP_DECL(uint8_t, field_dominance);
    BMX_OPT_PROP_DECL(mxfVideoLineMap, video_line_map);
    BMX_OPT_PROP_DECL(mxfUL, transfer_ch);
    BMX_OPT_PROP_DECL(mxfUL, coding_equations);
    BMX_OPT_PROP_DECL(mxfUL, color_primaries);
    BMX_OPT_PROP_DECL(MXFColorSiting, color_siting);
    BMX_OPT_PROP_DECL(uint32_t, black_ref_level);
    BMX_OPT_PROP_DECL(uint32_t, white_ref_level);
    BMX_OPT_PROP_DECL(uint32_t, color_range);
    BMX_OPT_PROP_DECL(uint32_t, comp_max_ref);
    BMX_OPT_PROP_DECL(uint32_t, comp_min_ref);
    BMX_OPT_PROP_DECL(uint8_t, scan_dir);
    BMX_OPT_PROP_DECL(mxfThreeColorPrimaries, display_primaries);
    BMX_OPT_PROP_DECL(mxfColorPrimary, display_white_point);
    BMX_OPT_PROP_DECL(uint32_t, display_max_luma);
    BMX_OPT_PROP_DECL(uint32_t, display_min_luma);
    int vc2_mode_flags;
    BMX_OPT_PROP_DECL(bool, rdd36_opaque);
    BMX_OPT_PROP_DECL(uint32_t, active_width);
    BMX_OPT_PROP_DECL(uint32_t, active_height);
    BMX_OPT_PROP_DECL(uint32_t, active_x_offset);
    BMX_OPT_PROP_DECL(uint32_t, active_y_offset);
    BMX_OPT_PROP_DECL(int32_t, display_f2_offset);
    BMX_OPT_PROP_DECL(bool, center_cut_4_3);
    BMX_OPT_PROP_DECL(bool, center_cut_14_9);
    BMX_OPT_PROP_DECL(bool, locked);
    BMX_OPT_PROP_DECL(uint32_t, aes3_non_audio);
    BMX_OPT_PROP_DECL(int8_t, audio_ref_level);
    BMX_OPT_PROP_DECL(int8_t, dial_norm);
    BMX_OPT_PROP_DECL(mxfRational, ref_image_edit_rate);
    BMX_OPT_PROP_DECL(int8_t, ref_audio_align_level);
    uint32_t anc_const_size;
    uint32_t vbi_const_size;
};

typedef enum
{
    ESSENCE_OPTION_NOT_MATCHED,
    ESSENCE_OPTION_PARSED,
    ESSENCE_OPTION_INVALID, // the error is printed
} EssenceOptionResult;

void init_essence_options(EssenceOptions *options);

// Parses argv[*index] and, if the option takes one, its argument, leaving *index at the last argument read.
// usage is called before an error message.
EssenceOptionResult parse_essence_option(int argc, const char **argv, int *index, EssenceOptions *options,
                                         void (*usage)(const char *));

}; // namespace bmx

#endif
