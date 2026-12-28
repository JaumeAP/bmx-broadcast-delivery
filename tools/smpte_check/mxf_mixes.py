# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The sound channels of a mix, as text: --loudness and the column "loudness" of the delivery profile table."""

import re

# ITU-R BS.1770-5 Tables 3 and 5, by number of channels. Ten are 5.1.4: L R C LFE Ls Rs Tfl Tfr Tbl Tbr, the last four overhead
WEIGHTS = {1: "1", 2: "1,1", 5: "1,1,1,1.41,1.41", 6: "1,1,1,lfe,1.41,1.41", 10: "1,1,1,lfe,1.41,1.41,1,1,1,1"}


def parse_channels(text):
    """'1-2' or '1,2,3,4,9,10' as a list of channel indexes from 0. Raises ValueError."""
    channels = []
    for part in text.split(","):
        found = re.fullmatch(r"([0-9]{1,3})(?:-([0-9]{1,3}))?", part)
        if found is None or int(found.group(2) or found.group(1)) < int(found.group(1)):
            raise ValueError("%r is not a list of channels such as 1-2" % text)
        first, last = int(found.group(1)), int(found.group(2) or found.group(1))
        channels.extend(range(first - 1, last))
    if len(channels) not in WEIGHTS or min(channels) < 0 or len(set(channels)) != len(channels):
        raise ValueError("%r: takes 1 channel (mono), 2 (L R), 5 (L R C Ls Rs), 6 (L R C LFE Ls Rs) or 10 (L R C LFE Ls Rs Tfl Tfr "
                         "Tbl Tbr), counted from 1, each one once" % text)
    return channels


def parse_mixes(text):
    """'1-2/3-8' as one list of channel indexes for each mix. Raises ValueError."""
    return [parse_channels(mix) for mix in text.split("/")]
