/*
 * Copyright (C) 2016, British Broadcasting Corporation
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

#ifndef BMX_APP_MCA_LABELS_H_
#define BMX_APP_MCA_LABELS_H_

#include <bmx/apps/AppMCALabelHelper.h>

// The labels known to AppMCALabelHelper

namespace bmx
{

typedef struct
{
    const MCALabelEntry *entries;
    size_t num_entries;
} MCALabelTable;

extern const MCALabelTable DC_MCA_LABEL_TABLE;
extern const MCALabelTable IMF_MCA_LABEL_TABLE;
extern const MCALabelTable AS11_MCA_LABEL_TABLE;
extern const MCALabelTable AS11_OVERRIDE_MCA_LABEL_TABLE; // replaces D-Cinema labels in AS-11 files
extern const MCALabelTable ADM_MCA_LABEL_TABLE;
extern const MCALabelTable IAB_MCA_LABEL_TABLE;

// SMPTE ST 2067-8 Numbered Source Channel, 1 to 127
UL get_numbered_source_channel_label(uint8_t number);

}; // namespace bmx

#endif
