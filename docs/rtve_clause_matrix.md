# RTVE technical specification (07/07/2026): MXF requirements and profile coverage

Source: RTVE, Especificaciones técnicas de materiales a entregar a RTVE (07-07-2026), section numbers as in that document. Profiles: `rtve-hd` (1), `rtve-uhd` (2), `rtve-promo` (12.1.1, 28, 29, 35, 36), `rtve-promo-uhd` (12.1.2), `rtve-ad` (23, the audio description), `rtve-signed` (24), `rtve-com-hd`, `rtve-com-uhd` and `rtve-com-wav` (31) in [meta/dolby_e_delivery/profiles.tsv](../meta/dolby_e_delivery/profiles.tsv), checked by `mxf_smpte_check.py --profile NAME`.

Status: `CHK` checked from the file by the profile; `PART` only some of the value is checked; `NOT` not checked from the file (content, delivery, or outside the MXF file); `INFO` outside the MXF file. A profile result means "consistent with the profile as the checker reads it", never a certificate.

| Section | Requirement | Status | Profile column or reason |
|---|---|---|---|
| 1.1 | MXF, OP1a | CHK | `rtve-hd` clip rdd9 (OP1a file), OP check |
| 1.1 | XDCAM HD422 at 50 Mbps | PART | `rtve-hd` `video_mbps` 50: the rate the MPEG-2 sequence headers state and the mean of the pictures (within 10% and the size of the decoder buffer, so a short file is judged loosely). The checks of SMPTE RDD 9 read the MPEG-2 stream |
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
| 1.3 | Loudness -23 LUFS, +/-1 LU, TP -1 dBTP | PART | Column `loudness` of the profile table, or `--loudness`: the PCM mixes are measured with `bmxloudness` ([standards_layers.md](standards_layers.md)). The rows of `profiles.tsv` name no mix. The sound inside Dolby E is not measured |
| 1.3 | Dolby E metadata (Dynamic range, Lo/Ro downmix, Surround phase shift, LFE) | PART | Column `Dolby E metadata`, with an external reader ([dolby_e_reader.md](dolby_e_reader.md)); the rows of `profiles.tsv` ask for none |
| 1.4, 2.4 | File naming | PART | Column `file name`, a warning; the rows of `profiles.tsv` name none. Only the characters, the year and the last part are compared |
| 2.1 | 3840x2160 | CHK | `rtve-uhd` `size` |
| 2.1 | 50 frames, progressive | CHK | `rtve-uhd` `rates` 50/1, `scan` p |
| 2.1 | YCbCr 4:2:2 or 4:4:4 | CHK | `chroma` 422,444 |
| 2.1 | BT.2020 colour | CHK | `colour` bt2020-hlg |
| 2.1 | HLG transfer characteristic | CHK | `colour` bt2020-hlg (Transfer Characteristic) |
| 2.1 | 10 bit per sample minimum | CHK | `video_bits` 10,12 |
| 2.1 | TC starts 00:00:00:00 | CHK | `rtve-uhd` `tc_start` 0 |
| 2.2 | MXF, XAVC Intra 300 or XAVC Long GOP 200 | CHK | `video_coding`: the SMPTE RDD 32 Picture Essence Coding label; Intra: no picture above the 1250304 bytes of slice data and padding of Class 300; Long GOP: mean rate up to 200 Mbps |
| 2.2 | ProRes in `.mov` | INFO | Not MXF |
| 2.3 | 16 audio tracks | CHK | `rtve-uhd` `channels` 16 |
| 2.3 | 24 bit PCM, 48 kHz | CHK | `bits24`, every profile 48000/1 |
| 2.3 | KAG 512 | CHK | `kag` 512 |
| 2.3 | Dolby E 20 bit, 48 kHz | CHK | `rtve-uhd` `dolbye_bits` 20 and `dolbye_tracks` 3-4: as for HD, one burst per two pictures, in the first of them |
| 2.3 | 5.1+2 Dolby E structure, Atmos 5.1.4 bed | PART | Programme configuration: as the Dolby E metadata of 1.3. The loudness of the bed is measured as a mix of 10 channels; which channel is which is not read |
| 12.1.1 | HD promo: 1920x1080, 25 fps interlaced, 4:2:2, ITU-709, 8 bit, OP1a, 50 Mbps | CHK | `rtve-promo` |
| 12.1.2 | UHD promo: 3840x2160, 50 fps, 10 bit, BT.2020, OP1a, XAVC Intra 300 | CHK | `rtve-promo-uhd`; HLG is required too, as for the master, although 12.1.2 does not name it; Long GOP is refused |
| 12.2 | Promo sound: PCM 24 bit, 48 kHz, stereo | PART | `bits24`, 48000/1, `dolbye_tracks` none; `rtve-promo` takes 2, 4 or 8 tracks (RDD 9), `rtve-promo-uhd` 2 or more; content not read |
| 23 | Audio description: Broadcast Wave file, PCM 16 bit, 48 kHz, mono | CHK | `rtve-ad`: format, rate, bits, one channel, bext chunk, whole data chunk (768 kbps follows) |
| 23 | Mix, voice level, synchronism with the programme | NOT | Content |
| 24 | Signed video: MXF OP1a, MPEG-2, 50 Mbps | CHK | `rtve-signed` OP1a, `size`, `scan`, `chroma`, `video_bits`, `video_mbps` 50 (MPEG-2 sequence headers and mean) |
| 24 | PCM 24 bit, 48 kHz | CHK | `rtve-signed` `bits24`, 48000/1, `dolbye_tracks` none |
| 24 | Audio on tracks 1 and 2 | PART | `rtve-signed` `channels` 2, 4 or 8 (RDD 9); content of tracks 1 and 2 not read |
| 24 | TC-MXF track required, starting where the programme master starts | CHK | `rtve-signed` `tc_track` 1, `tc_start` 0 |
| 24 | Additional SMPTE TC track | NOT | Optional, not constrained |
| 28, 29 | Trailers in `.mxf`: OP1a XDCAM HD 50 PAL 4:2:2 | PART | `rtve-promo`; other XDCAM quality settings not read |
| 28, 29 | Trailers in `.mp4` | INFO | Not MXF |
| 31 | Commercial master, video: as the emission masters | CHK | `rtve-com-hd`, `rtve-com-uhd`: the video columns of `rtve-hd` and `rtve-uhd` |
| 31 | Commercial master, sound: 16 PCM tracks in one of two layouts, by contract | PART | `channels` 16, `bits24`, `dolbye_tracks` none; which layout, and what each track holds, not read |
| 31 | 5.1.4 soundtrack for dubbing: PCM 24 bit WAVE | PART | `rtve-com-wav`: 10 channels, 24 bits, 48 kHz; channel order not read |
| 31 | No subtitles or titles in the picture | NOT | Content |
| 35, 36 | Screening copy and making of: MXF OP1a XDCAM HD 50 PAL 4:2:2 | PART | `rtve-promo`; as for the trailers |
| 3, 4, 5 to 11, 13 to 22, 25 to 27 | Pre-master MP4, programme report, scripts, subtitles EBU-STL, images, documents | INFO | Not MXF |

## Gaps

- XAVC: the profile compares the Picture Essence Coding label and the picture sizes or mean rate. `--rdd32` reads the AVC stream.
- MP4 and `.mov` (ProRes) deliveries: bmx does not write these containers.
- Loudness of the sound inside Dolby E: it has to be decoded first.
- Dolby E metadata: read only with an external program.
- Track content (language order, stereo pairs, 5.1+2 layout, Atmos bed): not read. A Dolby E track that is silent from start to end passes, because RTVE allows empty tracks.
