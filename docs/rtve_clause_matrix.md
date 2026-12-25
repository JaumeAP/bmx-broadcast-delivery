# RTVE technical specification (07/07/2026): MXF requirements and profile coverage

Source: RTVE, Especificaciones técnicas de materiales a entregar a RTVE (07-07-2026), section numbers as in that document. Profiles: `rtve-hd` (1.x, 12.1.1), `rtve-uhd` (2.x), `rtve-ad` (24, the signed video, in spite of its name), `rtve-promo` (12.1, 28.1) in [meta/dolby_e_delivery/profiles.tsv](../meta/dolby_e_delivery/profiles.tsv), checked by `mxf_smpte_check.py --profile NAME`.

Status: `CHK` checked from the file by the profile; `PART` only some of the value is checked; `NOT` not checked from the file (content, delivery, or outside the MXF file); `INFO` outside the MXF file. A profile result means "consistent with the profile as the checker reads it", never a certificate.

| Section | Requirement | Status | Profile column or reason |
|---|---|---|---|
| 1.1 | MXF, OP1a | CHK | `rtve-hd` clip rdd9 (OP1a file), OP check |
| 1.1 | XDCAM HD422 at 50 Mbps | PART | `rtve-hd` `video_mbps` 50: the rate the MPEG-2 sequence headers state and the mean of the pictures (within 10%, from one second of video); MPEG-2 profile and level not compared |
| 1.1 | No bars and tone in the file | NOT | Content |
| 1.1 | First frame is the first picture; TC starts 00:00:00:00 | PART | `rtve-hd` `tc_start` 0 checks the Timecode Component; first picture not checked |
| 1.1 | Textless: 10 s black after last frame | NOT | Content |
| 1.2 | 1920 px by 1080 lines | CHK | `size` 1920x1080 (for separate fields the stored height is that of a field, 540 or the 544 of RDD 9; the display size is checked too) |
| 1.2 | 25 fps interlaced | CHK | `rates` 25/1, `scan` i |
| 1.2 | YCbCr 4:2:2 | CHK | `chroma` 422 |
| 1.2 | SMPTE 274M | NOT | Standard reference, not a file field |
| 1.2 | ITU-709 colour | CHK | `colour` bt709 |
| 1.2 | 8 bit per sample minimum | CHK | `video_bits` 8,10 (the list is the accepted set; 8 or more is not expressible) |
| 1.3 | PCM audio | PART | `bits24` checks PCM descriptors; codec not read |
| 1.3 | 24 bit | CHK | `bits24` |
| 1.3 | 48 kHz | CHK | every profile: Audio Sampling Rate 48000/1 |
| 1.3 | 8 audio tracks | CHK | `channels` 8 |
| 1.3 | Track structure (stereo pairs, Dolby E, language order) | PART | `rtve-hd` `dolbye_tracks` 5-8 or 3-8: marked as non-audio, and carrying Dolby E or silent; RTVE does not ask for the mark itself. Languages and PCM content not read |
| 1.3 | Dolby E at 48 kHz, 20 bit, frame rate equal to video | CHK | `rtve-hd` `dolbye_bits` 20 (word length of the AES3 channel status), SMPTE ST 337 bursts of 20 bits, one per picture, starting 450 to 1860 microseconds after it (SMPTE RDD 33 Table 4) |
| 1.3 | Loudness -23 LUFS, +/-1 LU, TP -1 dBTP | NOT | Out of scope: loudness and true-peak control happen before the MXF wrapper |
| 1.3 | Dolby E metadata (Dynamic range, Lo/Ro downmix, Surround phase shift, LFE) | NOT | Dolby E payload (RDD 6), not decoded |
| 1.4 | File naming | NOT | File name |
| 2.1 | 3840x2160 | CHK | `rtve-uhd` `size` |
| 2.1 | 50 frames, progressive | CHK | `rtve-uhd` `rates` 50/1, `scan` p |
| 2.1 | YCbCr 4:2:2 or 4:4:4 | CHK | `chroma` 422,444 |
| 2.1 | BT.2020 colour | CHK | `colour` bt2020-hlg |
| 2.1 | HLG transfer characteristic | CHK | `colour` bt2020-hlg (Transfer Characteristic) |
| 2.1 | 10 bit per sample minimum | CHK | `video_bits` 10,12 |
| 2.1 | TC starts 00:00:00:00 | CHK | `rtve-uhd` `tc_start` 0 |
| 2.2 | MXF, XAVC Intra 300 or XAVC Long GOP 200 | NOT | Codec and bit rate not read; OP1a only |
| 2.3 | 16 audio tracks | CHK | `rtve-uhd` `channels` 16 |
| 2.3 | 24 bit PCM, 48 kHz | CHK | `bits24`, every profile 48000/1 |
| 2.3 | KAG 512 | CHK | `kag` 512 |
| 2.3 | Dolby E 20 bit, 48 kHz | CHK | `rtve-uhd` `dolbye_bits` 20 and `dolbye_tracks` 3-4: as for HD, one burst per two pictures, in the first of them |
| 2.3 | 5.1+2 Dolby E structure, Atmos 5.1.4 bed | NOT | Dolby E programme configuration not decoded, PCM content not read |
| 12.1.1 | HD promo: 1920x1080, 25 fps interlaced, 4:2:2, ITU-709, 8 bit, OP1a | CHK | `rtve-promo` |
| 12.1.2 | UHD promo: 3840x2160, 50 fps, 10 bit, BT.2020 HLG, OP1a | CHK | `rtve-promo-uhd`; XAVC Intra 300 codec not read |
| 23 | Audio description: Broadcast Wave file, PCM 16 bit, 48 kHz, mono | INFO | Not MXF |
| 24 | Signed video: MXF OP1a, MPEG-2, 50 Mbps | CHK | `rtve-ad` OP1a, `size`, `scan`, `chroma`, `video_bits`, `video_mbps` 50 (MPEG-2 sequence headers and mean) |
| 24 | PCM 24 bit, 48 kHz | CHK | `rtve-ad` `bits24`, 48000/1 |
| 24 | Audio on tracks 1 and 2 | PART | `rtve-ad` `channels` 2+ (at least two tracks); content of tracks 1 and 2 not read |
| 24 | TC-MXF track required | CHK | `rtve-ad` `tc_track` 1 |
| 24 | Additional SMPTE TC track | NOT | Optional, not constrained |
| 28.1, 12.1 | Trailers and chapter masters: MXF OP1a XDCAM HD 50 PAL 4:2:2 Special Quality 100 | PART | `rtve-promo` (HD parameters); `video_mbps` 50; other XDCAM quality settings not read |
| 3, 4, 5 to 11, 13 to 22, 25 to 27 | Pre-master MP4, programme report, scripts, subtitles EBU-STL, images, documents | INFO | Not MXF |

## Gaps

- Codec (MPEG-2 profile and level, XAVC Intra 300, XAVC Long GOP 200) and the bit rate of XAVC: the checker has no Picture Essence Coding UL table for these, so they are not read.
- Loudness and true-peak (-23 LUFS, TP -1 dBTP): out of scope, handled upstream of the MXF container.
- Dolby E metadata (dynamic range, Lo/Ro, phase shift, LFE): RDD 6 payload, not decoded.
- Track content (language order, stereo pairs, 5.1+2 layout, Atmos bed): not read. A Dolby E track that is silent from start to end passes, because RTVE allows empty tracks.
