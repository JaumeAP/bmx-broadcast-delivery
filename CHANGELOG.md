# bmx Changelog

## vNext

### Breaking changes

* `ClipWriterTrack` is now an abstract base with virtual methods and one subclass for each kind of track, and it can no longer be constructed from a track: `ClipWriter` creates the tracks. The output files do not change
* `mxf_smpte_check.py --profile rtve-ad` checks the RTVE audio description, a WAVE file (section 23). The signed video (section 24), which it checked before, is `rtve-signed`
* The Dolby E delivery script takes only `-g 1250304` (Class 300) with `rtve-uhd`
* raw2bmx `--xavc-intra-cbg` counts only the slice data and the padding of a frame, as SMPTE RDD 32 C.1.1 says, and no longer the access unit delimiter, the parameter sets and the SEI. Class 100, 200, 300 and 480 frames of their exact size are now accepted; the picture elements are larger by the size of those headers. The checker (`--rdd32` and the XAVC Intra 300 rule of the RTVE profiles) counts the same way and no longer rejects such files
* raw2bmx `--xavc-intra-cbg` writes the descriptor values of SMPTE RDD 32 Annex D: Sampled Height without the padding lines, the Video Line Map (42, 26, or 21 and 584) and the Signal Standard, AVC Constant B Picture Flag TRUE, and for HD the Class 50, 100 or 200 label when the size is an operating point of Table C.2. mxf2raw shows these HD files as AVC-Intra; before, the label was the unconstrained High 4:2:2 Intra one
* Options inherited from upstream write different files (details under Features): bmxtranswrap `--group` takes the picture rate when lower-rate members hold only frame-wrapped PCM sound; `--system-item` sets the field mark above 30 Hz and writes the Body UMID; OP-1A `--aes-3` writes Channel Status Mode `1` and Fixed Channel Status Data on PCM AES3 descriptors; raw2bmx `--xavc-intra-cbg` adds the ST 379-2 Container Constraints Sub Descriptor and the RDD 32 Table B.1 descriptor properties
* VC-3 thin raster descriptors (1244, 1258, 1259, 1260) carry Sampled and Display Width equal to the Stored Width (1440, or 960 for 1258), as SMPTE ST 2019-4 Table 5 and ST 377-1 G.1.2 require; before, they carried the full raster width 1920 (1280). The Avid flavour keeps the full raster width
* C++ headers: `ClipWriterType` moves to `bmx/clip_writer/ClipWriterType.h` and `IMF_MCA_LABEL_FRAMEWORK` and `ADM_MCA_LABEL_FRAMEWORK` to `bmx/mxf_helper/MXFMCALabelHelper.h`; `ClipWriterTrack.h` no longer includes `AppUtils.h`, nor `AS11WriterHelper.h` `AppMCALabelHelper.h`. Code that relied on those includes must add them
* C++ API and ABI changes in installed headers: `deinterleave_audio` and `interleave_audio` take `uint32_t` channel count and number (and check the number is below the count), and `convert_aes3_to_pcm` and `convert_aes3_to_mc_pcm` take a `uint32_t` channel number and count; `BitBuffer::GetBytesAvailable` is removed; `MPEG2LGWriterHelper` stores the key frame temporal reference as `uint32_t`; `JPEGXSMXFDescriptorHelper` no longer has the `pc_label` member; `parse_xml_enum` returns `uint8_t`. New functions `init_timestamp`, `sign_extend` and `reduce_rational_u64` in `bmx/Utils.h`, and `init_timecode` and `add_timecode_duration` in `bmx/apps/AppUtils.h`. Code built against an earlier libbmx must be rebuilt
* JPEG XS CDCI descriptors carry the horizontal and vertical subsampling of the codestream's component table (falling back to the profile: 1/1 for the 4:4:4 and 4:4:4:4 profiles, 2/1 for the 4:2:2 profiles); before, the 4:2:2 profiles other than Light422 and every file with the Unrestricted profile wrote none, and Main444 and High444 wrote 2/1
* Command-line and text-file values that do not fit their field are refused instead of wrapping: raw2bmx and bmxtranswrap `--ref-audio-align-level` (-128..127), `--scan-dir` (0..255), raw2bmx `-s` (1..2147483647), `--audio-chan` (1..65535) and `--height` (above 0); frame rates, RDD 6 lines, colour primaries and product versions above their field; timecode fields outside 0..32767; timestamps outside year 0..9999, month 0..12, day 0..31, 0..23:0..59:0..59 and quarter-milliseconds 0..249; AS-11 segment part numbers, CHNA track indexes, AS-10 negative values and AS-11 / framework durations with negative fields

### Features

* `mxf_smpte_check.py --profile` measures the EBU R 128 loudness of the mixes that the new column "loudness" of the profile table names, and compares the file name with the new column "file name" (a warning). `--loudness` also takes ten channels, a 5.1.4 mix, and the Dolby E metadata column takes `dialnorm-23`. No profile of the table in this repository uses the new columns
* `mxf_smpte_check.py` checks the Dolby E metadata (damaged frames, frame rate, timecode) when `DOLBY_E_READER` names an external reader program, and compares it with the new column "Dolby E metadata" of the profile table; without a reader the report says that it is not checked (`docs/dolby_e_reader.md`)
* `mxf_smpte_check.py` checks the rules that were open in four documents: SMPTE ST 378 (streamable and external essence bits, minimum implementation), ST 390 (Essence Container labels against the Descriptor, minimum implementation, recommended partitions), ST 377-4 (set keys, MCA Link IDs, a channel in two Soundfield Groups, language tags) and RDD 60 (frame rate, no clip wrapping). The README marks them as Verified
* `mxf_smpte_check.py` reads the MPEG-2 video stream and checks all of SMPTE ST 381-1 and, with `--rdd9`, of RDD 9: one frame per element, the MPEG Video Descriptor against the stream, picture types and offsets of the Index Table, GOP structure, System Items, ANC packets, alignment and the descriptor values of Annex C. For all frame-wrapped files it compares the offsets of the Index Table with the start of the elements. The README marks both documents as Verified
* `mxf_smpte_check.py --rdd32` checks all of SMPTE RDD 32: it reads the AVC stream (IDR pictures, field pairs, parameter sets, HRD bit rates) and compares the profile, level, coded frame size and bit rate with the operating points of Annex C, the descriptors with Annex D, and the Data Item, the index places and the files generated on the fly with their clauses
* `mxf_smpte_check.py` reads the VC-3 frame headers and checks SMPTE ST 2019-4 with its Amendment 1:2024: one whole frame per element, the frames against the label and the descriptor, RGBA and Alpha values, resolution independent rasters. A constant bitrate file without an Index Table is now a warning, as the document only recommends one
* The report of `mxf_smpte_check.py` closes with one line for each standard that applies to the file: "verified against SMPTE ST 378" when all its rules are checked and none fails, or what is not checked
* `mxf_smpte_check.py --loudness CHANNELS` measures the EBU R 128 programme loudness and true peak of a mono, stereo or 5.1 PCM mix of an MXF file, with `bmxloudness` (on `PATH`, or given with `--bmxloudness FILE`). More than 1 LU from -23 LUFS, or a true peak more than 0.3 dB (the measurement tolerance) above -1 dBTP, is an error; more than 0.2 LU, or a true peak above -1 dBTP within the tolerance, is a warning. Channels that carry Dolby E are refused. Tests `bmx_ebu_r128_mxf` and `test/cli/smpte_loudness_unit.py`
* `bmxloudness --pcm` measures samples with no header, also from the standard input. On Windows, WAVE files of more than 2 GB are measured whole
* `bmxloudness --weights` takes `lfe` for an LFE channel: left out of the loudness, as ITU-R BS.1770 says, and measured for the true peak. The loudness range keeps the levels equal to its gates, as EBU Tech 3342 does
* `mxf_smpte_check.py` checks SMPTE ST 379-1 and ST 379-2 in full: only KLV Fill between the elements, up to 127 elements in an Item, unique Element Numbers, the pack or Local Set coding of the System Item, frame and clip wrapping against the Essence Container label, and for the containers that signal ST 379-2 the KLV Fill places, the duration of the Content Packages, clips of one element and the meaning of the Stream Offsets (`docs/st379_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE ST 382 in full: element sizes and aggregate sample rate, clip and custom wrapping, unused low bits of the samples, the Wave and AES3 descriptors with their channel status properties, Channel IDs, the peak envelope, the quality and unknown chunks of the Wave Audio Physical Descriptor, and the ST 339 time stamps and V-sync bursts in ST 337 data (`docs/st382_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE ST 381-3 in full: it reads the AVC stream and compares one frame or field per element, the Picture Essence Coding label, the AVC Sub Descriptor values and every Index Entry with it (`docs/st381-3_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE ST 377-1 in full: order and alignment of the partitions, repetitions of the Header Metadata, types and references of every set, Tracks and components, descriptive and application plug-ins, picture and sound descriptor values, and the Index Tables against the essence (`docs/st377-1_clause_matrix.md`). It accepts a pre-charge and the rounding of the Timecode Track in the duration rule of ST 378 6.2
* `mxf_smpte_check.py` checks SMPTE ST 2098-2 in full: the syntax and the rules of the Immersive Audio Bitstream, with the lossless audio decoded (`docs/st2098-2_clause_matrix.md`), and SMPTE ST 429-18 in full: frame size, UserData, UseCase and ChannelID limits, SubDescriptor Items, Edit Rate and Primer Pack
* `mxf_smpte_check.py --dcinema` checks SMPTE ST 429-3 and ST 429-20 in full: one element for each Edit Unit, one image structure, Timecode Tracks, the Package UID, and the ST 377-1 Items that D-Cinema files leave out
* `mxf_smpte_check.py` checks SMPTE ST 429-6 in full: sizes, Initialization Vectors, TrackFile ID and Sequence Number of the Encrypted Triplets, the Cryptographic Framework and its DM Track, and the labels. `--keys FILE` gives the keys, with which it checks the Check Value, the Padding and the MIC
* `mxf_smpte_check.py --imf` checks SMPTE ST 2067-5 and the Track File clauses of ST 2067-2 in full: one track of one kind of essence, 60 s partitions, index tables after the essence, the Header Metadata, the audio labels, the Active Area and the integrity check. The files that ST 2067-201 labels have these checks always (`docs/st2067-5_clause_matrix.md`, `docs/st2067-2_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE ST 410 in full (`docs/st410_clause_matrix.md`) and the rules that were open in ST 2067-201: the IAB Channel SubDescriptors against the bitstream, the recommended Items and the vocabulary of ST 377-41
* `mxf_smpte_check.py` checks the vocabulary, the XML document and the Group of Soundfield Groups labels of SMPTE ST 2131, and with `--imf-adm` that the file has the samples of every audioTrackUID.
* `mxf_smpte_check.py` checks SMPTE ST 2131 and ST 2067-204 in full: it reads the `<axml>`, `<bxml>` and `<sxml>` chunks and applies the Rules for XML Chunks of ITU-R BS.2088-2 (`docs/st2131_clause_matrix.md`)
* `bmxloudness` prints the maximum momentary and short-term loudness, and its tests cover every EBU Tech 3341 and Tech 3342 case that can be made without the recordings of the EBU. `mxf_smpte_check.py --loudness` takes 5.0 mixes and several mixes (`1-2/3-8`), and names the sound channels that are in none
* `mxf_smpte_check.py` checks SMPTE ST 12-1 and ST 12-2 in full: the time code of the Timecode Components, the System Items, the Ancillary Time Code packets and the VITC lines, with its count, flags, date and field marks (`docs/st12_clause_matrix.md`)
* `mxf_smpte_check.py` checks EBU Tech 3250 in full: every field of the channel status of the AES3 descriptors, the CRCC, the word length against the samples, and the parity, blocks and channel status of the 8-channel AES3 sound of D-10 (`docs/tech3250_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE ST 337 and ST 338 in full: the data bursts of the sound in the three data modes, in frame and subframe mode, with their preamble, length, stream numbers, data types and spacing, and the channel status of the data channels (`docs/st337_st338_clause_matrix.md`)
* `mxf_smpte_check.py` checks SMPTE RDD 33 and RDD 19 in full: the repetition rate, position against the picture, guard band and gaps of the Dolby E bursts, at one or two pictures for each Dolby E frame (`docs/rdd33_rdd19_clause_matrix.md`)
* `dcp_iab_check.py CPL.xml` checks a D-Cinema composition with immersive audio against SMPTE ST 429-19: the elements of each reel, the metadata of the Composition Playlist, the Sound Track Files with the synchronization signal of ST 430-12 in channel 14, and the Immersive Audio Track Files. With `--rdd57` it adds SMPTE RDD 57 (IAB Profile 1); `mxf_smpte_check.py --rdd57` checks its bitstream limits on one file. The package rules of ST 429-2 and RDD 52 are not checked (`docs/st429-19_clause_matrix.md`, `docs/rdd57_clause_matrix.md`)
* `mxf_smpte_check.py` no longer reports the label of the source essence as missing in encrypted files, reads Index Table Segments with BER lengths, and finds descriptive metadata sets whose key byte 14 is 01h
* The last Index Table Segments of OP-1A and RDD 9 files say where the Index Table and the essence are (Single Index Location, Single Essence Location and Forward Index Direction) as the finished file has them, as SMPTE ST 377-1 11.2.3 requires
* The Timecode Tracks of AS-02 files and of clip-wrapped OP-1A sound files run at the frame rate and no longer at the sound sample rate, with the origin and the duration converted: the Rounded Timecode Base has to match the Edit Rate (SMPTE ST 377-1 B.17). bmxtranswrap converts a start timecode of the source that has another base than the clip
* OP-1A files with several Material Packages or Source Clips (OP1b, 2b, 3b) have the uni-track label when they hold one track of picture or sound
* The Video Line Map of field coded AVC and of JPEG XS video has the two values that SMPTE ST 377-1 G.2.12 asks for
* The Index Entries of AVC video mark referenced P and B pictures (bit 2), as SMPTE ST 381-3 Table 11 says, and those of AVC-Intra video in OP-1A files with variable size elements mark IDR pictures and sequence parameter sets; the Random Access bit is not set when the parameter sets changed and the picture does not have them
* raw2bmx reads field coded AVC streams to the end: the last frames, or a whole short stream, were joined into one frame
* AES3 descriptors of PCM tracks with several channels (`--aes-3`, RDD 9 and ARD profiles) have one Channel Status Mode and one Fixed Channel Status Data entry per channel, as SMPTE ST 382 Table A.3 requires; there was one entry for the whole track
* OP-1A files that signal ST 379-2 (`--st379-2`, XAVC Intra CBG, ProRes, ARD XDF) with a KAG above 1 have a KLV Fill after every element of variable size, also when it ends on the KAG, as ST 379-2 8.3 requires
* The Dolby E delivery script writes the other RTVE deliveries: signed video (`rtve-signed`), promos (`rtve-promo`, `rtve-promo-uhd`), commercial master (`rtve-com-hd`, `rtve-com-uhd`, and the 5.1.4 WAVE `rtve-com-wav`) and audio description as a Broadcast Wave file (`rtve-ad`); `-G` takes XAVC Long GOP 200 video for `rtve-uhd` and `rtve-com-uhd`
* `mxf_smpte_check.py --profile` checks WAVE files (format, rate, bits, channels, bext chunk, whole data chunk), the XAVC coding (Intra 300 or Long GOP 200, with picture size or mean rate) and that a PCM delivery carries no Dolby E. The MPEG-2 rate check allows for the decoder buffer, so short files no longer fail or go unmeasured
* The Dolby E delivery script has an `as11-x1` profile (AMWA AS-11 X1 v1.0.0, UHD programmes): AVC High 4:2:2 Long GOP 3840x2160 at 25 or 50 fps in OP-1A, one PCM track per soundfield group as the MCA labels file (`-L`) lists them, the `DM_Programmes` XML (`-D`), segmentation (`-S`), PQ, HLG or SDR BT.2020 transfer (`-T`) and audio layout mode 0 or 1 (`-l`); `mxf_smpte_check.py --profile as11-x1` checks the file
* The `ard-xdf` profile takes 8 or 16 audio tracks, not only 16, and writes the BT.709 colour labels; the checker compares its KAG size, colour, picture size, scan, chroma and bit depth. The track counts come from the MediaInfo sources and a vendor preset, not from the XDF01 document
* The `ard-hdf` profile writes the Active Format Descriptor, 0 (undefined) unless `-F` gives 4, 8 or 9; before, it was missing. raw2bmx and bmxtranswrap `--afd` take 0
* The tests of the delivery script compare the `ard-hdf` and `ard-xdf` files with the ARD ZDF profiles of MediaInfo 26.12 (`--MxfProfile`) when it is installed
* The Wave reader accepts RF64 and BW64 files whose `ds64` chunk has a table of chunk sizes or reserved bytes (EBU Tech 3306, ITU-R BS.2088), takes the size of a chunk from that table, and skips other chunks larger than 4 GB with a warning; before, only a 28-byte `ds64` chunk was accepted
* `mxf_smpte_check.py --profile`: two new columns of `profiles.tsv`, the MPEG-2 video bit rate (stated and measured; 50 Mbps for `rtve-hd`, `rtve-signed` and `rtve-promo`) and the Dolby E track layouts (`rtve-hd` 5-8 or 3-8, `rtve-uhd` 3-4). Tracks of the layout that are not marked, that carry PCM, or whose bursts are not aligned with the picture (SMPTE RDD 33) are errors. New test `bmx_cli_rtve_delivery` runs the checker on the files of the delivery script
* raw2bmx `-t imf --iab <name>`: writes an IMF IAB Track File per SMPTE ST 2067-201 (one clip-wrapped element `0D010301.16cc0Dnn`, container label `0D010301.021D0101`, ConformsToSpecifications, IAB Soundfield label, index offsets that count the KL). The rules of 5.6 are checked on every IAFrame while writing (new class `IMFIABConstraints`); a bitstream with AudioDataDLC is refused, not converted. `--track-mca-labels` has a new label `IAB` for the language, title, content and use class. The MXF reader reads the index offsets of these files. IAB Max Object Count and the IAB Channel SubDescriptors are not written. Guide in `docs/imf_audio_track_files.md`
* MXF reader: IAB is recognised by its descriptor, also when the Essence Container label is another one; before, a clip-wrapped file with a Wave label was read as PCM and lost its first 24 bytes without a message. In IAB files, a text object that is only in a File Package gives a warning. The IAB Channel SubDescriptor and IAB Max Object Count (SMPTE ST 2067-201) are in the data model, so files that carry them no longer give "Failed to de-reference" warnings
* raw2bmx `-t imf --iab`: Channel Count is 0 (not known) in the IAB Essence Descriptor; before, it was the channel count of the first Bed, as it still is with `-t op1a`
* `tools/smpte_check/mxf_iab.py`: ST 2067-201 rules `5.9` (Track Edit Rate equals the descriptor Sample Rate) and `5.7.1` (Index Edit Rate equals the Track Edit Rate)
* `tools/smpte_check/mxf_iab.py`: ST 2067-201 rules `5.7.2` (index Stream Offsets count the KL) and the rest of `5.6.3.2` (constant Bed configuration, no child elements); ST 2067-5 rule `2067-5:5.1.1` (index table present, with an entry for every IAFrame); `5.5` reports a file with more than one Generic Container element
* raw2bmx `--iab <name>`: wraps a raw Immersive Audio Bitstream (SMPTE ST 2098-2) frame by frame in OP-1A per SMPTE RDD 60 (element key `0D010301.16kk10nn`, container label `0D010301.021D0102`, IAB Essence Descriptor). Ported from Dolby's bmx fork (`DolbyLaboratories/repo-muxer`, BSD licence, files keep Dolby's copyright header) with a bounds-checked parser. Every IAFrame is checked while writing: one Preamble and one IAFrame per frame, constant FrameRate, SampleRate and BitDepth, FrameRate equal to the edit rate. Clip types other than op1a and imf, the AS-11 flavours of OP-1A and `--clip-wrap` are refused; this is not a D-Cinema (ST 429-18) Track File. `bmxparse iab` prints the IAFrame header values. bmxtranswrap does not pass an IAB track through. Tests: `bmx_cli_raw2bmx_iab`, IAB cases in `bmx_unit_essence_parser`
* `tools/smpte_check/mxf_iab.py`: SMPTE RDD 60 rules for frame-wrapped IAB (`rdd60:4.5.1`, `4.5.3`, `4.6`, `4.7`, `4.8`, `4.9`); a file with the RDD 60 label no longer gets the ST 2067-201 errors. Clause matrix in `docs/rdd60_clause_matrix.md`
* `profiles.tsv` has a colour column (`*`, `bt709`, `bt2020-hlg`): `mxf_smpte_check.py --profile` reports a picture descriptor without the Color Primaries, Transfer Characteristic and Coding Equations of that kind (xavc-hd, ard-hdf, rtve-hd: BT.709; rtve-uhd: BT.2020 with HLG). The other profiles state none
* `tools/smpte_check/mxf_iab.py`: ST 2067-201 and ST 429-18 structure and label checks (descriptor labels, one SubDescriptor, Soundfield label values, element key, ConformsToSpecifications) for IAB files; the ST 2098-2 bitstream is read too, down to Bed and Object metadata (frame header, element tree, PCM sizes, Bed channels, Object pan blocks, use cases, AudioDescription, nested BedRemap, MetaIDs, Max Object Count; audio samples are not decoded). Negative tests in `test/cli/smpte_iab_unit.py`.
* `mxf_smpte_check.py --cinema-profile NAME --cinema-table FILE`: compares an ST 429-18 file with a row of a cinema profile table (frame rate, sample rate, bit depth, KAG, Beds per frame, channels per Bed, MaxChannelCount, Immersive Audio Version). The table file is given on the command line. Tests in `test/cli/smpte_cinema_profile_unit.py`.
* `tools/smpte_check/mxf_st429_3.py`: ST 429-3 D-Cinema Track File constraints (partitions, KAG, index in the Footer, no interleaving or System Item, edit rate, essence kinds, Time Code segments, Package UID, DM Label), requested with `mxf_smpte_check.py --dcinema` and run for every ST 429-18 file. Negative tests in `test/cli/smpte_st429_3_unit.py`.
* `docs/st429-3_clause_matrix.md`, `docs/st429-18_clause_matrix.md`, `docs/st2067-201_clause_matrix.md`: clause matrices for the D-Cinema Track File and the IAB documents.
* Every `rep.error` and `rep.warn` of `tools/smpte_check` is reached by a negative test: byte-patch mutants (partition packs), in-memory unit tests of the structure, container, RDD 9, RDD 32, essence, codec, MCA, ST 2131, ST 2067-204, ST 429-6 and profile checks, and a coverage gate (`test/cli/smpte_check_coverage.py`) in `bmx_cli_smpte_conformance` that fails when a new check has no test
* `tools/smpte_check/mxf_st429_6.py`: SMPTE ST 429-6 Encrypted Triplets (structure, Cryptographic Context, labels; no decryption), with `docs/st429-6_clause_matrix.md`. The Source Key of a Triplet replaces the Triplet key in the ST 379-1 element checks. Local Sets with extension or private keys no longer give a false "no resolving Descriptor" (ST 377-1 9.5.4).
* `meta/dolby_e_delivery/profiles.tsv`: one table of delivery profiles (clip type, audio track count, edit rates, 24-bit PCM, KAG) read by `dolby_e_delivery.sh` and by `tools/smpte_check/mxf_smpte_check.py --profile NAME`. The script's track count, rate and 24-bit guards now come from the table; error texts read "PROFILE takes N audio tracks" and "PROFILE runs at R fps". The checker reports consistency with the profile, never a certificate.
* Added `tools/smpte_check/mxf_smpte_check.py`, a check of the MXF file structure against SMPTE ST 377-1:2019 (partition packs, byte counts, Primer Pack, Preface versions, Footer Partition, Random Index Pack), and the test `bmx_cli_smpte_conformance` that runs it on the OP-1A, RDD 9, D-10, AS-11 and AS-02 output. See docs/standards_layers.md
* Added `bmxloudness`, an EBU R 128 loudness meter (ITU-R BS.1770-4 integrated loudness, EBU Tech 3342 loudness range, true peak) for the optional EBU layer, built with `-DBMX_BUILD_EBU_R128=ON` (off by default) and tested against the EBU Tech 3341 and 3342 test cases
* Fixed two heap buffer over-reads in libMXF on malformed files and a memory leak in the picture descriptor helper, found by the new fuzz target
* CMake configures a clean clone by itself: it builds `expat` and `uriparser` from source when they are not installed and checks out `test/frame337` (`BMX_DOWNLOAD_MISSING`, on by default)
* Builds without a build type default to `Release`, the release builds use link time optimisation, and the uriparser fallback search uses the library it finds
* `bmxloudness` computes the true peak filter with Apple's Accelerate framework on macOS, where it is available
* Updated documentation for working with ADM (https://github.com/ebu/bmx/pull/33)
* Added docs/bmx_history covering the early history and development of BMX and libMXF
* Added raw2bmx `--aes3-non-audio <16|20|24>` to mark sound tracks as non-PCM data (e.g. SMPTE ST 337 Dolby E) in the AES3 channel status of OP-1A and RDD 9 files (https://github.com/JaumeAP/bmx/pull/1)
* bmxtranswrap keeps an input track's AES3 non-audio mark in OP-1A and RDD 9 output, and takes `--aes3-non-audio <16|20|24>` to mark every sound track; the MXF reader exposes the mark as `MXFSoundTrackInfo::aes3_non_audio`
* The AES3 non-audio channel status follows SMPTE ST 337 6.2 and EBU Tech 3250: byte 0 `0x83` when locked and `0xA3` when unlocked (`--locked false`; bit 5 follows the descriptor's Locked property, SMPTE ST 382 Table 5) (emphasis bits `000`), byte 2 `0x08`/`0x28`/`0x2C` for 16/20/24 bits, Channel Status Mode `3` (FIXED, SMPTE ST 382 Table 4), one entry per channel
* The group reader (bmxtranswrap `--group`) runs at the picture rate when the lower-rate members hold only frame-wrapped PCM sound at an integer fraction of it (e.g. 25 Hz sound with 50p video), splitting each sound frame; before, the clip took the sound rate and dropped the video
* Added raw2bmx `--sound-coding <ul>` to set the sound descriptor's Sound Essence Coding (SMPTE ST 382 7.2.1), e.g. the Dolby E label, in OP-1A files; RDD 9 clips do not write it (RDD 9 section 7) and bmxtranswrap does not copy it
* Added raw2bmx `--system-item` to write a CP system item in OP-1A files (SMPTE RDD 32 7.1)
* Added raw2bmx `--xavc-intra-cbg <size>` to write AVC High 10 / 4:2:2 Intra video as XAVC Intra CBG in OP-1A (SMPTE RDD 32 7.3.1.1, 7.4.2): frames padded with a filler data NAL unit (H.264 7.3.2.7; zero bytes when the gap is under 6 bytes) to the coded frame size, a CBE index with an empty Index Entry Array in the header partition, essence in the header partition; libMXF gains `forceWriteEmptyIndexEntryArray`. It also adds the ST 379-2 Container Constraints Sub Descriptor (SMPTE RDD 32 B.3), as `--st379-2` does, and the descriptor properties of RDD 32 Table B.1 (new OP-1A flavour `OP1A_XAVC_FLAVOUR`): Image Alignment Offset and Image End Offset 0, Reversed Byte Order false, the reference levels and Color Range of the component depth unless set, Locked true and Audio Ref Level 0 unless set, and the ST 382 Default Uncompressed Sound Coding for PCM sound without `--sound-coding`
* The OP-1A system item (raw2bmx and bmxtranswrap `--system-item`) sets the timecode's field mark on the second frame of each pair above 30 Hz, where its timecode runs at half the frame rate (SMPTE RDD 32 5.3.3); before, both frames of a pair carried the same timecode
* The OP-1A system item (`--system-item`) carries the Body UMID in its Package Metadata Set (SMPTE RDD 32 5.3.4): the material package UMID as an extended UMID with a zero Source Pack, CP tag `0x83`; the ARD ZDF HDF and XDF profiles keep the empty set
* OP-1A files written with `--aes-3` carry Channel Status Mode `1` (MINIMUM) and Fixed Channel Status Data (byte 0 `0x85`) on PCM AES3 descriptors, as RDD 9 files do (SMPTE RDD 32 Annex B)
* Added `meta/dolby_e_delivery/dolby_e_delivery.sh`, a Dolby E delivery script that wraps a video file and a WAVE of PCM and Dolby E tracks with raw2bmx, marking the Dolby E tracks with `--aes3-non-audio`: `hd` (RDD 9) and `uhd` (OP-1A) profiles, the word length of the marked tracks (`-b`), the start timecode (`-t`), and `-n` to print the raw2bmx command without running it
* The Dolby E delivery script's `uhd` profile uses `-t op1a --aes-3 --kag-size-512 --system-item` (SMPTE RDD 32 structure)
* The Dolby E delivery script has an `op1a-hd` profile (XDCAM HD422 in OP-1A without the RDD 9 track limit) and an `xavc-hd` profile (XAVC HD Intra class 100 in OP-1A with BT.709 colour labels, CBG coded frame size 559104 bytes from SMPTE RDD 32 Table C.2 unless `-g` gives another, 10 audio tracks, 25 or 50 fps)
* The Dolby E delivery script takes `-R` for the RTVE MXF settings: BT.709 colour labels for the HD profiles, BT.2020 primaries and HLG transfer for `uhd`, and a 24-bit WAVE
* The Dolby E delivery script reads the WAVE header and refuses a file that is not 48 kHz
* The Dolby E delivery script takes `-g SIZE` with the `uhd` profile to write XAVC Intra CBG (`raw2bmx --xavc-intra-cbg SIZE`)
* The Dolby E delivery script has an `audio` profile: a sound-only OP-1A file at the `-f` edit rate, Broadcast Wave elements for unmarked tracks and AES3 elements for marked ones, with `-s UL` for the marked tracks' Sound Essence Coding (`raw2bmx --sound-coding`); with `-e` the data rate must equal the edit rate
* CMake option `BMX_STRICT_WARNINGS` (on by default) builds bmx's own sources with `-Wshadow -Wconversion -Wsign-conversion`, and `BMX_WARNINGS_AS_ERRORS` (off by default) makes their warnings errors; the tree builds without warnings with Clang
* Added unit tests (`bmx_unit_tests`) and command-line tests (`test/cli`) for option bounds, parsers, bit buffers, essence parsers and the dump tools
* mxf2raw `-i` lists a sound track's `aes3_non_audio` word length and `sound_coding` label when its descriptor has them; the MXF reader exposes the label as `MXFSoundTrackInfo::sound_coding`
* Added the `test/frame337` submodule (DolbyLaboratories/frame337, BSD-3-Clause) and the `dolby_e_carriers` tests: Dolby's example Dolby E carriers at 23.976, 24, 25, 29.97 and 30 fps (20-bit) and 25 fps (16-bit) wrapped as a marked AES3 pair in OP-1A, RDD 9 and the delivery script's audio profile, each extracted pair equal to its carrier; the tests are skipped when the submodule is not checked out, and the build and test workflow checks it out
* Added raw2bmx `--opatom` to write an SMPTE ST 390 OP-Atom file with `-t op1a`: one clip-wrapped sound track, the OP-Atom label, the header metadata and the CBE index table in the header partition, the essence in one body partition, the index table repeated in the footer partition and the primary package set (ST 390 6, 8.2.4, 9.1); `OP1AFile` gains `OP1A_OP_ATOM_FLAVOUR`. The Avid OP-Atom writer (`-t avid`) is unchanged
* The timecode tracks of an OP-Atom file (`raw2bmx --opatom`) run at the timecode frame rate instead of the sound sample rate, with their duration and origin converted (ST 377-1 timecode component, rounded timecode base); before, a 2 s file at 25 fps showed a timecode duration of 96000 frames
* The Dolby E delivery script takes an `ed2` profile (Dolby Atmos over Dolby E): a 4-channel WAVE holding the AES1 and AES2 pairs becomes two OP-Atom files, `<name>_AES1.mxf` and `<name>_AES2.mxf`, each one 2-channel AES3 non-audio track with the Dolby E sound coding label (`raw2bmx -t op1a --opatom`). It wraps an already-encoded carrier; the ED2 payload is not public
* The Dolby E delivery script takes the profiles `ard-hdf` (ARD_ZDF_HDF01a/b: RDD 9 with `--ard-zdf-hdf`, MPEG-2 1080i/25, 8 or 16 tracks, BT.709) and `ard-xdf` (ARD_ZDF_XDF01: OP-1A with `--ard-zdf-xdf`, AVC High 4:2:2 1080p50, 16 PCM tracks; the XDF01 document was not available)
* The Dolby E delivery script takes an `as11-dpp` profile (AMWA AS-11 UK DPP HD: `as11op1a`, AVC-Intra Class 100 1080i/25, 4 or 16 PCM tracks, with the AS-11 Core, UK DPP and segmentation files given as `-A`, `-U` and `-S`)
* The Dolby E delivery script takes the profiles `rtve-hd` (RTVE technical specification of 07/07/2026, section 1: RDD 9 at 25 fps, exactly 8 tracks, 24 bits, BT.709, Dolby E at 20 bits in whole AES pairs among tracks 3-8) and `rtve-uhd` (section 2: the `uhd` structure at 50 fps, exactly 16 tracks with the Dolby Atmos 5.1.4 bed as PCM on 5-14, 24 bits, BT.2020 and HLG, Dolby E at 20 bits on tracks 3-4 only)
* `meta/dolby_e_delivery/profiles`: the MXF side of the RTVE HD and UHD masters (container, video, track count, marked tracks, `wrap` command)
* With `--ard-zdf-hdf`, AES3 non-audio tracks get the Dolby E channel status of ARD_ZDF_HDF01a v1.1: Channel Status Mode 2 STANDARD with one entry, `83 00 04` and CRCC `0x39`, for any word length; and `--sound-coding` is written in RDD 9 files with that profile, which lists the Dolby E label
* Updated dependency on URIParser to version 1.0.3, when built from source (`BMX_BUILD_URIPARSER_SOURCE`, and MSVC)
>

### Bug fixes

* `mxf_smpte_check.py` no longer refuses ED2 files (Dolby Atmos over Dolby E) for the guard band of SMPTE RDD 33: the metadata block that follows the Dolby E frame in the same burst was counted as part of the frame. A block is left out only when it is whole and its CRC is correct, and the report gives its size
* raw2bmx `--vc3` accepts the VC-3 thin rasters 1244, 1258, 1259 and 1260 with 1440 or 960 samples per line in the frame header, as SMPTE ST 2019-1 Table C.1 defines them; before, it took only headers with the full raster width and stopped with an error
* `mxf_smpte_check.py --profile` no longer refuses good files: interlaced video with the stored height of 544 lines that SMPTE RDD 9 sets, and 20-bit Dolby E, whose word length is now read from the AES3 channel status and not from Quantization Bits
* mxf2raw `--deint --ess-out` on an MGA or MGA S-ADM track with more than one channel failed with an exception; it now writes one file, as the other essence types that are not deinterleaved. No test: the repository has no MGA sample.
* Fixed links to SMPTE standards (https://github.com/ebu/bmx/pull/33)
* MPEG-2 Long GOP: a key frame temporal reference of 128 or more no longer turns negative in the index temporal offsets; the AS-02 and Avid writers check the previous temporal offset (Avid: the doubled offset fits the index entry and the segment)
* Memory safety: a use-after-free in the RDD 6 ST 2020 construction, an out-of-bounds read in `create_filename_from_pattern` with a partial variable name, an out-of-bounds sample sequence offset for negative positions, a null write position when a bit buffer is exactly full, a null source package with `--st379-2` and only timed text tracks, a leaked frame when frame info extraction throws, and undefined shifts with zero or 64 bits in the bit readers and the AVC and VC-2 parsers
* RDD 6: the checksum loop handles a 256-byte payload, and a sub-frame over 255 bytes is refused instead of writing a wrapped ST 2020 data count
* `convert_position_higher` divides signed, so negative positions convert correctly; `tolower`/`toupper`/`isspace`/`isprint` get bytes as `unsigned char`, which was undefined for bytes 0x80 and above
* raw2bmx and bmxtranswrap accept the seconds form of `--part` (`<N>s`), which was always refused, and raw2bmx detects an empty `--d10` input as D-10 (it tested the MPEG-2 Long GOP group)
* Parsers refuse malformed input: a JPEG XS component table shorter than Nc, JPEG 2000 SIZ offsets and tile sizes that break ITU-T T.800 A.5.1, VC-2 literals over 8 bytes, a WAVE `ds64` data size above `INT64_MAX`, AES3 channel numbers of 8 or more
* JPEG XS: the picture essence coding label and the fallback subsampling come from the codestream's profile code Ppih (ISO/IEC 21122-2 Table A.7, e.g. `0x3540` for Main 422.10); the Ppih code was taken as bmx's profile number, so every profile but Unrestricted got the Unrestricted label. Ppih codes without a label (Main 420.12, High 420.12, CHigh 444.12, MLS.12) keep the Unrestricted label
* `MPEG2LGMXFDescriptorHelper::Initialize` sets the essence index of the matched entry, so the frame layout comes from that entry instead of the first one
* The dump tools close their files and free their indexes on error paths and stop reading after an end of file or a read error
* The Dolby E delivery script refuses a data frame rate (`-e`) above 30: Dolby E has none (SMPTE RDD 33 Table 2). It used to accept `-e 50` with 50 fps video
* The Dolby E delivery script's `rtve-hd` and `rtve-uhd` profiles require the RTVE layouts: `-m 5-8` or `-m 3-8` for HD and `-m 3-4` for UHD (RTVE 1.3, 2.3), `-e 25` (Dolby E at the video rate; 25 in 50p for UHD), and the timecode from 00:00:00:00 (RTVE 1.1, 2.1). They used to accept any whole AES pairs among the allowed tracks, no marks, no `-e` and any start timecode
* Removed broken link to AVID OPAtom documentation
* A group with split sound (e.g. 25 Hz sound with 50p video) no longer drops every other picture when the sound file is listed first, and an odd start (`--start 1`) no longer stops bmxtranswrap with a `'frame' assertion failed` error: the group position no longer comes from the split sound member, and a read that starts inside a sound frame keeps its second half
* raw2bmx refuses `--xavc-intra-cbg` before writing anything unless the clip type is `op1a` and the video is AVC; with MPEG-2 video or no video the option used to be ignored without a message
* raw2bmx refuses `--xavc-intra-cbg` with `--body-part`: the CBG minimal partitions used to override it silently
* raw2bmx refuses `--aes3-non-audio` on an input that is not sound (picture or data) before writing anything: the mark used to be dropped without a message
* raw2bmx refuses `--opatom` and OP-1A `--clip-wrap` with `--single-pass` or `--file-md5` before writing anything: a clip-wrapped element needs a seek back that a single pass write cannot make, so the run used to fail after opening the file, with `OP-Atom single pass write requires a known duration` (even with `--dur`) or `File modification not supported when using the MXF checksum file`
* bmxtranswrap does not carry an input's AES3 non-audio mark into an AS-11 file (a warning says so; `--aes3-non-audio` still sets it), and refuses an output sound track that merges inputs with different marks unless `--aes3-non-audio` is given; before, the first input's mark labelled every merged channel
* `OP1AFile` refuses OP-Atom with an incompatible flavour before allocating anything, so the refusal no longer leaks the index table, the content package manager and the file
* The group reader's split sound frames: each part carries its own group position and its sound frame's track position (a part kept for the next read used to carry the position of the read that split it, and kept frames were restamped); a sound member whose sample sequence offset is not 0 is not split; the frames being split are freed if an exception interrupts the split
* The Dolby E delivery script refuses an argument that is not an option (for example an unquoted path with a space): it used to stop reading options there, so a later `-m 3-4 -b 20` was dropped and a file without marked tracks was written with exit code 0
* The Dolby E delivery script refuses a track number with a leading zero in `-m` (`05`, `05-08`). It used to pass the range check and then mark no such track, silently, and the shell could read it as octal
* The Dolby E delivery script's `hd` profile refuses `-f 24000/1001`: it accepted the rate, but the profile writes the MPEG-2 1080i picture type, which `raw2bmx` takes at 25 and 30000/1001 only, so the run ended in `Essence type ... @24000/1001 Hz not supported for clip type 'RDD9 MXF'`
* `raw2bmx` stops a clip-wrapped sound-only OP-Atom file exactly at `--dur`: a read of several samples is limited to the samples left, where it used to write a whole read (up to 1919 samples too many)
* The OP-1A and RDD 9 writers refuse the 128th track of one kind (picture, sound or data): a content package item holds at most 127 essence elements (SMPTE ST 379-1 5.1.2 to 5.1.5), and the track counter is eight bits, so the 256th track used to wrap
* bmxtranswrap and mxf2raw `--group` refuse files with incompatible edit rates with the error message and exit status 1; the group reader used to free the track readers twice after the message, which crashed the program
* bmxtranswrap and mxf2raw with several input files that cannot form a sequence (for example with a timecode discontinuity) stop with the error message and exit status 1; the sequence reader used to free the input readers twice, which crashed the program
* bmxtranswrap and mxf2raw read several inputs with essence in external files (AS-02 version files, for example), in a group or a sequence; the file index of the first reader was used after it was freed, which crashed the program
* bmxtranswrap with several input files and timed text, without `--group`, no longer crashes: files with the same Material Package keep the timed text, and timed text in more than one segment of a sequence is left out with a warning
 
* Malformed MXF files no longer hang, crash or use all the memory: packages, external files, Avid tagged values and partitions that refer back to themselves, a descriptor with several locators, a track whose data definition does not match its essence, and a zero or very slow edit rate end with a message. Found by fuzzing; test `bmx_cli_malformed_mxf`
* A WAVE file with a channel count of 0 is refused instead of crashing with a division by zero. Found by fuzzing
* raw2bmx and bmxtranswrap refuse a frame rate with a zero numerator or denominator (`-f 0`)
* The essence parsers ignore or refuse values that do not fit: the AVC frame rate, bit rate and picture order count sizes, the MPEG-2 frame rate extension and the JPEG XS marker sizes
* The memory leaks of the MXF and WAVE readers at a read error are fixed
* `mxf_smpte_check.py`: a Random Index Pack that is cut off, a malformed ConformsToSpecifications and an index segment of another essence stream are reported instead of stopping the checker or giving a wrong result; the encrypted container label is accepted only when the keys are hidden; results of SMPTE RDD 60 and ST 2067-5 carry their own title; an index table with a constant edit unit size reports the missing index entries
* The nightly fuzzing covers the essence parsers, mxf2raw, bmxtranswrap and raw2bmx, and no longer the MXF reader only

## v1.7

### Breaking changes

* None

### Features

* Add support for Linux arm64 and Linux riscv64 builds (https://github.com/ebu/bmx/pull/5) (https://github.com/ebu/bmx/pull/9)
* Add support for >260 Characters for Windows input/output paths (all executables) (https://github.com/ebu/bmx/pull/18)

### Bug fixes

* Fix for growing AVC/H.264 file descriptor (https://github.com/ebu/bmx/pull/7)
* Updated Cmake version requirements (https://github.com/ebu/bmx/pull/10)
* Updated dependency on URIParser to version 1.0.0
* Build fix for compilers supporting C++23 (https://github.com/ebu/bmx/pull/8)

## v1.6

### Breaking changes

* None

### Features

* Add bmxtranswrap `--strip-anc <filter>` option to set ANC data types to not pass through (https://github.com/bbc/bmx/pull/116)

### Bug fixes

* None

### Build changes

* None

## v1.5

### Breaking changes

* None

### Features

* Enable support for RDD 6 (Dolby E Audio Metadata) in RDD 9 (Sony XDCAM) files (https://github.com/bbc/bmx/pull/112)

### Bug fixes

* None

### Build changes

* None

## v1.4

### Breaking changes

* None

### Features

* Add support for the ARD ZDF XDF Multi Essence Location Style profile (https://github.com/bbc/bmx/pull/105)
* Detect more platform and architectures for the MXF Identification platform string (https://github.com/bbc/bmx/pull/84)
* Improve compliance of RDD 9 partition durations and sizes (https://github.com/bbc/bmx/pull/12)

### Bug fixes

* Fix a missing file execute permission on the libMXF run test file script (https://github.com/bbc/bmx/pull/109)

### Build changes

* None

## v1.3

### Breaking changes

* None

### Features

* Add basic support for ANC / VBI frame wrapped in KLV for input into raw2bmx (https://github.com/bbc/bmx/pull/102)
* Add a `--repeat-index` option for RDD 9 (https://github.com/bbc/bmx/pull/96)
* Add support for AVC separate fields (https://github.com/bbc/bmx/pull/94)
* Improve reading growing files (https://github.com/bbc/bmx/pull/90)
* Add a reference to the Conan packages in the README (https://github.com/bbc/bmx/pull/81)
* Add MCA notes for IMF ADM Track Files (https://github.com/bbc/bmx/pull/75)
* Remove a general sample rate check in File Descriptors that was overly restrictive (https://github.com/bbc/bmx/pull/72)
* Set the MXF Descriptor Aspect Ratio from the value parsed from the MPEG-2 video bitstream (https://github.com/bbc/bmx/pull/67)
* Include item and set key in low-level read error messages (https://github.com/bbc/bmx/pull/65)
* MXFDump dumps Generic Stream Partition Packs (https://github.com/bbc/bmx/pull/64)
* Tolerate Track Number not equalling 0x01 in Timed Text essence element keys (https://github.com/bbc/bmx/pull/62)
* Add a link to the [RDD 6 XML Creator](https://bbc.github.io/bmx/meta/rdd6_xml_creator/) (https://github.com/bbc/bmx/pull/61)
* Document adding UUIDs to IMF filenames (https://github.com/bbc/bmx/pull/59)
* Speed improvement for parsing DV, RDD 36 (ProRes), JPEG XS and VC3 formats by using bitstream information about the frame size (https://github.com/bbc/bmx/pull/54)
* Add support for JPEG XS video (https://github.com/bbc/bmx/pull/48)

### Bug fixes

* Fix failure to support variable size ANC / VBI alongside variable size video (https://github.com/bbc/bmx/pull/103)
* Enable precharge and postroll in AVC Long GOP and fix the system timecode when there is precharge (https://github.com/bbc/bmx/pull/100)
* Fix missing commandline output file arg in docs (https://github.com/bbc/bmx/pull/93)
* Handle EMU protection bytes in skipped PIC timing SEI payload in h264dump (https://github.com/bbc/bmx/pull/89)
* Fix various errors found using `-fsanitize` (https://github.com/bbc/bmx/pull/79)
* Fix index out of bounds error in MXFDump (https://github.com/bbc/bmx/pull/76)
* Accept the correct the name for the ProRes 4444 XQ commandline option, `--rdd36_4444_xq`, in addition to the old incorrect name `--rdd36_4444_hq` (https://github.com/bbc/bmx/pull/68/files)
* Set OP1a / RDD 9 default Index Table entry array element flag to 0x80 (random access) to match spec. This effects VC2, Timed Text, RDD 36 and data essence types. (https://github.com/bbc/bmx/pull/63)

### Build changes

* Treat implicit function declarations in C as errors (https://github.com/bbc/bmx/pull/78)
* Remove the fixed `-O2` compile flag (https://github.com/bbc/bmx/pull/73)
* Only set C++11 as a minimum requirement, allowing newer versions to be used (https://github.com/bbc/bmx/pull/71)
* Add a compatibility fix for building using C++20 (https://github.com/bbc/bmx/pull/69)

## v1.2

### Breaking changes

* None

### Features

* Add support for a templated output filename that can automatically follow IMF file naming conventions (https://github.com/bbc/bmx/pull/6)
* Various improvements to file access over HTTP (https://github.com/bbc/bmx/pull/9 and https://github.com/bbc/bmx/pull/15)
* Write app usage messages to stdout for less, and show a shortened usage on error (https://github.com/bbc/bmx/pull/20)
* Add precharge and rollout properties to the mxf2raw output (https://github.com/bbc/bmx/pull/26 and https://github.com/bbc/bmx/pull/41)
* Extract colormetry properties from AVC-Intra bitstreams (https://github.com/bbc/bmx/pull/29)
* Improve descriptor property guesses for RDD 36 / 44 (ProRes) (https://github.com/bbc/bmx/pull/32)
* Don't include the `manufacturer` attribute in RDD 6 XML output (https://github.com/bbc/bmx/pull/42)
* Add provisional support for ADM and other audio metadata RIFF chunks in MXF (https://github.com/bbc/bmx/pull/51)

### Bug fixes

* Various updates to improve compliance with RDD 36 / 44 (ProRes) (https://github.com/bbc/bmx/pull/25)
* Ensure all Index Table Segments have been written (in separate Partitions) before repeating in the Footer Partition (https://github.com/bbc/bmx/pull/31 and https://github.com/bbc/bmx/pull/35)
* Stricter commandline option processing to help avoid misinterpretation (https://github.com/bbc/bmx/pull/40)
* Increase the KLV Fill at the end of the Header Partition to ensure minimum requirements are met (https://github.com/bbc/bmx/pull/43)

### Build changes

* Fix the git version returned by bmx (https://github.com/bbc/bmx/pull/8)
* Fix the include path used for the uuid library (https://github.com/bbc/bmx/pull/19)
* Improve static library builds and add the git version code to the bmx libraries (https://github.com/bbc/bmx/pull/16)
* Add ARGS to the Dockerfile to allow customisation of cmake config options (https://github.com/bbc/bmx/pull/21)
* Move the libMXF and libMXF++ code into the bmx `deps/` folder and archive the repos (https://github.com/bbc/bmx/pull/27)
* Build improvements to support MacOS and different Windows runtime libraries (https://github.com/bbc/bmx/pull/46)
* Use gnuinstalldirs and don't limit pkg-config generation (https://github.com/bbc/bmx/pull/47 and https://github.com/bbc/bmx/pull/49)

## v1.1

### Breaking changes

* None

### Features

* Moved to cmake build system ([PR 3](https://github.com/bbc/bmx/pull/3))
  * Replaced absolute source file paths in log messages to relative file paths
  * Interpret forward slash as backward slash in Windows file URIs
  * Generate library version from git tag

### Bug fixes

* MPEG-2 LG 576i: fix coding equations and remove signal standard and transfer characteristic
* Fixed various build warnings and memory deallocs as part of cmake build change

## Snapshot 2022-08-31 (v0.1)

### Features

* Add IMF flavour for outputting SMPTE ST 2067-2 IMF Track Files
* Add various options to support IMF Track Files
* Support arbitrary audio durations (not video frame aligned) when transwrapping to audio-only files
* Support additional MCA label properties
* Add limited OP1a support for MPEG2 Long GOP 576i
* Add `--check-end-tolerance` bmxtranswrap option to allow for shorter duration

### Bug fixes

* Default to `singlemca` track layout for clip-wrapped audio
* Fix temporal offsets for AVC long GOPs (commit 8285326)
* Various index table fixes

## Snapshot 2021-07-07

### Features

* OP-1A: add support for JPEG 2000.
* D-10: handle KLV wrapped D-10 video originating from Quicktime.
* Add a Dockerfile for creating Docker images.
* AS-11: add and update labels for X1, X5, X6 and X9.
* raw2bmx: add support for pipes.
* OP1a: add support for IMSC 1 Timed Text.
* movdump: various updates and fixes.
* Avid: add support for AVC / H.264.
* bmxtranswrap/raw2bmx: add KAG size and AES-3 flavour options.

### Bug fixes

* Apply KAG after the Primer Pack.
* Avid: fix physical source track count for multichannel audio.

## Snapshot 2017-08-14

### Features

* Add support for SMPTE RDD-36 (ProRes) in OP-1A
* RDD-6: support frame rates other than 25 Hz
* AS-11: change header metadata fill size to 4 MB

### Bug fixes

* D-10: set Locked property to 'true' by default
* RDD-9: include all descriptor properties listed in RDD-9
* align generic stream partition to KAG

## Snapshot 2017-01-17

### Features

* AS-11: update specification labels following specification status updates
* AS-11: change 'Programme' to 'Program' in MCA label names
* AS-11: allow no Channel ID label property in audio tracks containing a single audio channel
* AS-11: add unused audio channel label
* VC-2: merge branch into master
* Avid/raw2bmx: support auxiliary timecode tracks
* reinstate legacy AVC-Intra label names for Ingex player
* bmxtimecode: replace --drop/non-drop with --output parameter
* AVC: map HLG label from AVC bitstream

### Bug fixes

* AVC-Intra: don't attempt to parse AVC when there is no SPS+PPS
* mxf2raw: fix incomplete BBC Archive data model
* movdump: fix printing >32-bit atom sizes for files truncated to <32-bit size

## Snapshot 2016-07-05

### Features

* raw2bmx supports same AS-11 functionality as bmxtranswrap
* add option to set / override various AVC MXF descriptor properties
* merged-in the AVC branch
* add embedded XML support to RDD-9/D-10
* add MCA label support to RDD-9
* add AS-11 X7 and X8 labels
* changed the meaning of the 'repeat' option in MCA labels definition file
* add audio channel assignment label support to RDD-9
* support track mapping to all clip types
* support silence channels and tracks in track mapping
* support drop frame timecode in AS-11 segmentation definition file
* add option to set MXF header metadata filler size
* added the bmxtimecode utility

### Bug fixes

* fix RP2057 scheme label version byte
* apps: remove bogus AS-10 "Unknown framework..." warning
* h264dump: fix dpb_output_delay property name

## Snapshot 2016-03-30

### Features

* preliminary support for AMWA AS-11 X1 to X4. The variants that don't use
  RP 2057 AVC-Intra, e.g. Long GOP, require the 'avc' branch.
* support for AMWA AS-10
* support for embedding XML / text objects (SMPTE RP 2057)
* support for multi-channel audio tracks and labels (SMPTE ST 377-4)
* support for reading non-seekable MXF streams containing AVC-Intra or D-10
* support for memory-mapped MXF file access in Visual C++ builds only
* bmxparse application showing raw essence properties extracted by the essence
  parser classes
* default Material Package Track Number is now 0. The AMWA AS-02 and AS-11 UK
  DPP flavours set it to a non-zero value
* removed frame rate restrictions from VC-3 (Avid DNxHD)
* apps: add options to disable tracks by type
* avid: always output display and sampled x/y offset properties
* mxf2raw: show display x/y offset if present in file

### Bug fixes

* mxf2raw: fix UL/UUID detection for the URN text representation
* h264dump: fix buffering period SEI parsing
* avid: include pre-charge in physical source package timecode calculation

### Notes

* raw2bmx is currently missing some of the AS-11 X1 to X4 functionality,
  including MCA labelling. The workaround it to wrap the raw essence first using
  raw2bmx and then re-wrap using bmxtranswrap.

## Snapshot 2015-06-03

### Features

* support AVC-Intra Class 200
* add RIP to D-10 flavour
* RDD-9 flavour supports ANC and VBI data, SMPTE ST 436
* add basic (not optimised) file access over HTTP (Linux only)
* RDD-6 XML: change linear level to dB levels and change dialnorm to a signed value
* add support for VC-3 1244, 1258, 1259 and 1260 compression schemes
* apps: add option to set Material Package Track Number to 0
* apps: change default flavour to OP-1A
* bmxtranswrap: option to copy across AS-11 descriptive metadata
* bmxtranswrap: support stdin as input
* raw2bmx: assume variable D-10 input frame sizes and add option to override
* raw2bmx: support multi-channel raw PCM inputs
* mxf2raw: default to showing information if no options are provided
* h264dump: show rbsp_stop_one_bit info
* movdump: add stbl soun output

### Bug fixes

* AS-11: fix Track ID clash between data track (e.g. ST 436) and DM tracks
* mxf2raw: fixed display x/y offset to be a 32-bit signed integer
* mxf2raw: fix --file-chksum-only output
* avoid recursive Source Clips references and check for duplicate Package identifiers
* MSVC: updates to support msbuild usage
* movdump: use _stati64 to fix large file support on Windows

## Snapshot 2014-11-25
