#!/bin/sh
# Wraps a video elementary stream and a multichannel WAVE into an MXF file with raw2bmx, one mono track per WAVE
# channel in order, and marks the chosen tracks as AES3 non-audio (SMPTE ST 337 data such as Dolby E). What each
# track carries is up to the caller. Two video profiles and one sound-only profile:
#
#   hd       raw2bmx -t rdd9 (RDD 9, XDCAM HD422 in MXF OP1a) with MPEG-2 422P@HL 1080i video; RDD 9 takes 2, 4 or
#            8 audio tracks.
#   op1a-hd  raw2bmx -t op1a with MPEG-2 422P@HL 1080i video (XDCAM HD422 in MXF OP1a, not RDD 9): any number of
#            audio tracks, e.g. the 12 of the BSkyB tape layout.
#   uhd      raw2bmx -t op1a --aes-3 --kag-size-512 --system-item with AVC High 4:2:2 Intra video (the XAVC Intra
#            class; SMPTE RDD 32 structure). -g SIZE makes it XAVC Intra CBG (--xavc-intra-cbg SIZE).
#   xavc-hd  raw2bmx -t op1a with AVC High 4:2:2 Intra 1920x1080 video (XAVC HD Intra class 100) in OP1a, XAVC Intra CBG
#            with the 559104-byte coded frame size of 1920x1080 Class 100 at 25 and 50 fps (RDD 32 Table C.2); -g SIZE
#            overrides it.
#   ard-hdf  raw2bmx -t rdd9 --ard-zdf-hdf with MPEG-2 422P@HL 1080i/25 video: ARD_ZDF_HDF01a (8 audio tracks) or
#            HDF01b (16), PCM or Dolby E; marked tracks get the Dolby E Sound Essence Coding. The
#            Active Format Descriptor is always written (-F).
#   ard-xdf  raw2bmx -t op1a --ard-zdf-xdf with AVC High 4:2:2 (XAVC Long GOP) 1080p50 video: ARD_ZDF_XDF01, 8 or
#            16 PCM audio tracks. Not checked against the XDF01 document, which was not available: the track counts
#            come from the MediaInfo sources and a vendor preset.
#   as11-dpp raw2bmx -t as11op1a with AVC-Intra Class 100 1080i/25 video: AMWA AS-11 UK DPP HD, 4 or 16 PCM tracks,
#            with the AS-11 Core (-A), UK DPP (-U) and segmentation (-S) files raw2bmx reads.
#   as11-x1  raw2bmx -t as11op1a with AVC High 4:2:2 Long GOP 3840x2160 video at 25 or 50 fps: AMWA AS-11 X1 v1.0.0 (UHD
#            programmes for DPP broadcasters). One sound track per soundfield group, as the MCA labels file (-L) lists
#            them, with the DM_Programmes XML (-D), segmentation (-S), transfer characteristic (-T) and layout mode (-l).
#   rtve-hd  RTVE HD emission master (technical specification of 07/07/2026, section 1): hd at 25 fps with exactly 8
#            tracks, a 24-bit WAVE, BT.709 colour metadata, Dolby E (20 bits, 25 fps) on tracks 5-8 (Castilian) or
#            3-8 (co-official), and timecode from 00:00:00:00.
#   rtve-uhd RTVE UHD HDR emission master (section 2): uhd at 50 fps with exactly 16 tracks, a 24-bit WAVE, BT.2020
#            and HLG colour metadata, Dolby E (20 bits, 25 fps, 2:1) on tracks 3-4, and timecode from 00:00:00:00.
#            Tracks 5-14 carry the Dolby Atmos 5.1.4 bed as PCM. -G takes XAVC Long GOP 200 video, not XAVC Intra 300.
#   rtve-signed     RTVE signed video (section 24): hd at 25 fps with 2, 4 or 8 PCM tracks, the programme sound on 1 and 2.
#   rtve-promo      RTVE HD promos (12.1.1), .mxf trailers (28, 29), screening (35) and making of (36): as rtve-signed.
#   rtve-promo-uhd  RTVE UHD promos (12.1.2): uhd at 50 fps, XAVC Intra 300, with at least 2 PCM tracks.
#   rtve-com-hd     RTVE commercial master (section 31) in HD: op1a-hd at 25 fps with 16 PCM tracks.
#   rtve-com-uhd    RTVE commercial master in UHD: uhd at 50 fps with 16 PCM tracks; -G as rtve-uhd.
#   rtve-com-wav    RTVE commercial master, 5.1.4 soundtrack for dubbing (section 31): a WAVE file of 10 channels, 24 bits.
#   rtve-ad         RTVE audio description (section 23): a mono 16-bit Broadcast Wave file.
#   audio    raw2bmx -t op1a without video: frame-wrapped sound at the -f edit rate, unmarked tracks as Broadcast
#            Wave elements and marked tracks as AES3 elements. -s UL sets the marked tracks' Sound Essence Coding.
#   ed2      no video. Dolby Atmos over Dolby E (ED2): a 4-channel WAVE holding two AES3 non-audio pairs (AES1, AES2)
#            becomes two SMPTE ST 390 OP-Atom files, OUTPUT_AES1.mxf and OUTPUT_AES2.mxf, each with one 2-channel
#            non-audio sound track (raw2bmx -t op1a --opatom). The ED2 payload is not public: the script wraps a
#            carrier that is already encoded and does not encode it.
#
# See docs/dolby_e_delivery.md.
set -eu

usage() {
    cat <<'EOF'
usage: dolby_e_delivery.sh hd|op1a-hd|uhd|xavc-hd|ard-hdf|ard-xdf|rtve-hd|rtve-uhd -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f RATE [options]
       dolby_e_delivery.sh rtve-signed|rtve-promo|rtve-promo-uhd|rtve-com-hd|rtve-com-uhd -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f RATE [options]
       dolby_e_delivery.sh rtve-ad|rtve-com-wav -o OUTPUT.wav -a AUDIO.wav [-t TIMECODE] [-r RAW2BMX] [-n]
       dolby_e_delivery.sh as11-dpp -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f 25 -A CORE -U UKDPP -S SEGMENTS [options]
       dolby_e_delivery.sh as11-x1 -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f 25|50 -D XML -L LABELS -S SEGMENTS -T pq|hlg|sdr [options]
       dolby_e_delivery.sh audio -o OUTPUT.mxf -a AUDIO.wav -f RATE [options]
       dolby_e_delivery.sh ed2 -o OUTPUT.mxf -a AUDIO.wav -b BITS [-r RAW2BMX] [-n]

  hd|op1a-hd|uhd|xavc-hd|audio|ed2
                      ed2: no video; the 4-channel AUDIO.wav (channels 1-2 = AES1, 3-4 = AES2) is written as two
                      SMPTE ST 390 OP-Atom files, OUTPUT_AES1.mxf and OUTPUT_AES2.mxf (OUTPUT must end in .mxf),
                      each one 2-channel AES3 non-audio track with the Dolby E sound coding label; -b is required,
                      -v -f -m -e -s -g -t -R do not apply. The ED2 payload must already be encoded in the WAVE
                      hd: raw2bmx -t rdd9 with --mpeg2lg_422p_hl_1080i video (2, 4 or 8 audio tracks)
                      op1a-hd: raw2bmx -t op1a with --mpeg2lg_422p_hl_1080i video (any number of audio tracks)
                      uhd: raw2bmx -t op1a --aes-3 --kag-size-512 --system-item with --avc_high_422_intra video
                      xavc-hd: raw2bmx -t op1a with --avc_high_422_intra 1920x1080 video, CBG 559104 bytes unless -g;
                      10 audio tracks, 25 or 50 fps
                      ard-hdf: raw2bmx -t rdd9 --ard-zdf-hdf with --mpeg2lg_422p_hl_1080i video at 25 fps;
                      8 (HDF01a) or 16 (HDF01b) audio tracks; marked tracks are Dolby E
                      ard-xdf: raw2bmx -t op1a --ard-zdf-xdf with --avc_high_422 video at 50 fps; 8 or 16 PCM tracks
                      as11-dpp: raw2bmx -t as11op1a with --avci100_1080i video at 25 fps; 4 or 16 PCM tracks; no -m
                      as11-x1: raw2bmx -t as11op1a with --avc_high_422 3840x2160 video at 25 or 50 fps; PCM only, one
                      track per soundfield group of the -L file; BT.2020 colour with the -T transfer; no -m
                      rtve-hd: hd with RTVE 1 (07/07/2026): 25 fps, 8 tracks, 24 bits, BT.709; requires -m 5-8
                      (Castilian) or -m 3-8 (co-official), -b 20, -e 25; timecode 00:00:00:00
                      rtve-uhd: uhd with RTVE 2: 50 fps, 16 tracks (5-14 the Dolby Atmos 5.1.4 bed in PCM), 24 bits,
                      BT.2020 and HLG; requires -m 3-4, -b 20, -e 25; timecode 00:00:00:00
                      rtve-signed: hd with RTVE 24 (signed video): 25 fps, 2, 4 or 8 PCM tracks (1-2 the programme),
                      24 bits, BT.709; timecode 00:00:00:00; no -m
                      rtve-promo: hd with RTVE 12.1.1 (promos, .mxf trailers, screening, making of): as rtve-signed,
                      any timecode
                      rtve-promo-uhd: uhd with RTVE 12.1.2: 50 fps, XAVC Intra 300, 2 or more PCM tracks, 24 bits,
                      BT.2020 and HLG; no -m
                      rtve-com-hd: op1a-hd with RTVE 31 (commercial master): 25 fps, 16 PCM tracks, 24 bits, BT.709;
                      timecode 00:00:00:00; no -m
                      rtve-com-uhd: uhd with RTVE 31: 50 fps, 16 PCM tracks, 24 bits, BT.2020 and HLG; timecode
                      00:00:00:00; no -m
                      rtve-com-wav: raw2bmx -t wave, no video: 10 channels (5.1.4), 24 bits
                      rtve-ad: raw2bmx -t wave, no video: RTVE 23 (audio description), mono, 16 bits, with a bext chunk
                      audio: raw2bmx -t op1a with no video; Broadcast Wave elements, AES3 elements for marked tracks
  -o OUTPUT.mxf       output file (must not exist)
  -v VIDEO            raw video elementary stream for the profile (not with audio, ed2, rtve-ad and rtve-com-wav)
  -a AUDIO.wav        24-bit 48 kHz WAVE (16-bit for rtve-ad); channel N becomes track N
  -f RATE             video frame rate, or with audio the edit rate: num, num/den, 23976, 2997, 5994 (as raw2bmx -f
                      takes it) or a decimal such as 29.97 or 59.94
  -m TRACKS           tracks (1-based) to mark as AES3 non-audio: a comma-separated list of numbers and ranges,
                      e.g. 3,4 or 3-8 (default: none)
  -b BITS             word length for the non-audio channel status: 16, 20 or 24 (required with -m)
  -e RATE             frame rate of the data in the marked tracks (e.g. a Dolby E carrier); checked against -f:
                      the video must run at the same rate, or at twice it for 50, 59.94 or 60 video only (e.g. 25 in
                      25 or 50p, 30000/1001 in 29.97 or 59.94p, 24 in 24p); with audio the edit rate must equal it.
                      At most 30: Dolby E has no higher rate. Without -e nothing is checked
  -s UL               audio only: Sound Essence Coding of the marked tracks (raw2bmx --sound-coding, SMPTE ST 382
                      7.2.1), e.g. urn:smpte:ul:060e2b34.04010101.04020202.03021c00 for Dolby E (requires -m)
  -g SIZE             uhd, the RTVE UHD profiles and xavc-hd: XAVC Intra CBG (raw2bmx --xavc-intra-cbg, SMPTE RDD 32 7.3.1.1): every frame
                      padded to SIZE bytes, the coded frame size of the operating point (RDD 32 Tables C.2, C.3 for
                      uhd, e.g. 1250304 for 4K Class 300 or 1999872 for 4K Class 480). xavc-hd defaults to 559104
                      (1920x1080 Class 100 at 25 and 50 fps, Table C.2). Without -g the other profiles use VBE (Intra VBR).
                      The RTVE UHD profiles take only 1250304 (Class 300)
  -G                  rtve-uhd and rtve-com-uhd: VIDEO is XAVC Long GOP 200 (AVC High 4:2:2 Long GOP), not XAVC Intra
                      300 (RTVE 2.2)
  -A FILE             as11-dpp: AS-11 Core framework text file (raw2bmx --dm-file as11); ShimName must be UK DPP HD
  -U FILE             as11-dpp: UK DPP framework text file (raw2bmx --dm-file dpp)
  -S FILE             as11-dpp and as11-x1: segmentation text file (raw2bmx --seg)
  -F AFD              ard-hdf: Active Format Descriptor code of SMPTE ST 2016-1 (raw2bmx --afd): 0 undefined (default),
                      4 wider than 16:9, 8 full 16:9 frame or 9 4:3 centred
  -D FILE             as11-x1: descriptive metadata XML document with the root element Programmes_DM (UTF-8 without a
                      byte-order mark, at most 65535 bytes)
  -L FILE             as11-x1: MCA labels file (raw2bmx --track-mca-labels, docs/mca_labels_format.md). Each track has a
                      ch line with chan for every channel, one sg line with lang, and one or more gg lines. The tracks
                      take the channels of AUDIO.wav in order
  -T TRANSFER         as11-x1: transfer characteristic pq (ST 2084), hlg or sdr (BT.2020)
  -l MODE             as11-x1: audio layout mode 0 (default) or 1 (first track the stereo main programme: L R; second
                      track, if any, the 5.1 main programme: L R C LFE Ls Rs)
  -x FILE             op1a-hd: raw ST 436 ancillary data track (raw2bmx --anc, BSkyB SMPTE 436 track); needs -X
  -X BYTES            op1a-hd: size in bytes of every ancillary frame in FILE (raw2bmx --anc-const)
  -t TIMECODE         start timecode hh:mm:ss:ff (default 00:00:00:00, the only one for the RTVE masters and rtve-signed)
  -c CHANNELS         channel count of AUDIO.wav when its header cannot be read
  -r RAW2BMX          raw2bmx binary (default: raw2bmx on PATH)
  -n                  print the raw2bmx command instead of running it
  -R                  not with audio: RTVE MXF settings (RTVE technical specification of 07/07/2026, sections 1 and
                      2): colour metadata (hd: BT.709 primaries, coding equations and transfer; uhd: BT.2020
                      primaries and coding equations, HLG transfer) and a 24-bit WAVE. Timecode is 00:00:00:00
                      unless -t says otherwise. The rtve-* profiles apply these settings themselves and refuse -R
EOF
    exit 2
}

fail() {
    echo "dolby_e_delivery.sh: $*" >&2
    exit 2
}

# A frame rate as "numerator denominator". The 1000/1001 rates may be written as raw2bmx's short forms
# (23976, 2997, 5994) or as decimals. Prints nothing for an invalid rate and always returns 0, so the caller checks
# the output and set -e keeps working (the function is not called in a condition).
rational() {
    case $1 in
        23976 | 23.976 | 23.98) echo "24000 1001" ;;
        2997 | 29.97) echo "30000 1001" ;;
        47.952 | 47.95) echo "48000 1001" ;;
        5994 | 59.94) echo "60000 1001" ;;
        */*)
            numerator=${1%/*}
            denominator=${1#*/}
            case "${numerator}${denominator}" in '' | *[!0-9]*) return 0 ;; *) ;; esac
            case "${numerator}" in 0?*) return 0 ;; *) ;; esac
            case "${denominator}" in '' | 0?*) return 0 ;; *) ;; esac
            [ "${denominator}" -eq 0 ] && return 0
            echo "${numerator} ${denominator}"
            ;;
        '' | *[!0-9]* | 0?*) ;;
        *) echo "$1 1" ;;
    esac
}

# One field of the shared profile table (meta/dolby_e_delivery/profiles.tsv, also read by the checker's --profile).
scriptPath=$0
case ${scriptPath} in
    */*) ;;
    *) scriptPath=$(command -v -- "$0" || echo ./"$0") ;;
esac
while [ -h "${scriptPath}" ]; do
    link=$(readlink "${scriptPath}")
    case ${link} in
        /*) scriptPath=${link} ;;
        *) scriptPath=${scriptPath%/*}/${link} ;;
    esac
done
scriptDir=$(dirname "${scriptPath}")
profilesFile=${DOLBY_E_PROFILES:-${scriptDir}/profiles.tsv}
profileField() {
    awk -F'\t' -v name="$1" -v column="$2" '{ sub(/\r$/, "") } $1 == name { print $column }' "${profilesFile}"
}
# "a,b,c" as "a, b or c", dropping "/1" from whole rates.
listText() {
    echo "$1" | sed -e 's#/1,#,#g' -e 's#/1$##' -e 's#,#, #g' -e 's#\(.*\), #\1 or #'
}
# Succeeds when $2 is in the comma separated list $1 or the list is "*".
inList() {
    case ,$1, in ,\*,) return 0 ;; *",$2,"*) return 0 ;; *) return 1 ;; esac
}

[ $# -ge 1 ] || usage
profile=$1
shift
case ${profile} in
    hd) clip=rdd9; videoOption=--mpeg2lg_422p_hl_1080i; clipOptions= ;;
    op1a-hd) clip=op1a; videoOption=--mpeg2lg_422p_hl_1080i; clipOptions= ;;
    # SMPTE RDD 32 (XAVC MXF): KAG 512, a CP system item and AES3 sound elements (7.1, Annex B).
    uhd) clip=op1a; videoOption=--avc_high_422_intra; clipOptions="--aes-3 --kag-size-512 --system-item" ;;
    xavc-hd) clip=op1a; videoOption=--avc_high_422_intra; clipOptions= ;;
    # ARD_ZDF_HDF01a/b v1.1: RDD 9 with the IRT profile settings (KAG 512, system item, body partitions).
    ard-hdf) clip=rdd9; videoOption=--mpeg2lg_422p_hl_1080i; clipOptions=--ard-zdf-hdf ;;
    # ARD_ZDF_XDF01: XAVC Long GOP 1080p50 in OP1a with the raw2bmx XDF profile.
    ard-xdf) clip=op1a; videoOption=--avc_high_422; clipOptions=--ard-zdf-xdf ;;
    # AMWA AS-11 UK DPP HD: OP1a, KAG 1, AVC-Intra Class 100 1080i/25 (50i), PCM, AS-11 Core, UK DPP and segmentation.
    as11-dpp) clip=as11op1a; videoOption=--avci100_1080i; clipOptions= ;;
    # AMWA AS-11 X1: OP1a, KAG 1, AVC High 4:2:2 Long GOP 2160p25 or 2160p50, one PCM track per soundfield group, embedded
    # XML and segmentation. Partitions of 60 seconds (1 to 10 minutes are allowed), each followed by its index table, and
    # at least 4,000,000 bytes of fill after the header metadata.
    as11-x1) clip=as11op1a; videoOption=--avc_high_422; clipOptions="--spec-id as11-x1 --head-fill 4000000 --part 60s" ;;
    # RTVE technical specification of 07/07/2026: section 1 (XDCAM HD422 in OP1a, 1080i/25) and section 2 (XAVC
    # Intra UHD, 50p), as hd and uhd.
    # The signed video (24) and the HD promos (12.1.1) are encoded as the HD master.
    rtve-hd | rtve-signed | rtve-promo) clip=rdd9; videoOption=--mpeg2lg_422p_hl_1080i; clipOptions= ;;
    # Commercial master (31): the video of the masters with 16 tracks, more than RDD 9 takes.
    rtve-com-hd) clip=op1a; videoOption=--mpeg2lg_422p_hl_1080i; clipOptions= ;;
    rtve-uhd | rtve-promo-uhd | rtve-com-uhd) clip=op1a; videoOption=--avc_high_422_intra; clipOptions="--aes-3 --kag-size-512 --system-item" ;;
    # RTVE sound files: a Broadcast Wave file.
    rtve-ad | rtve-com-wav) clip=wave; videoOption=; clipOptions= ;;
    # Sound only: OP-1A frame-wrapped at the -f edit rate, Broadcast Wave elements unless a track is marked.
    audio) clip=op1a; videoOption=; clipOptions= ;;
    # ED2: audio only, two OP-Atom files (SMPTE ST 390 allows one essence track per file); see the ed2 block below.
    ed2) clip=op1a; videoOption=; clipOptions= ;;
    -h | --help) usage ;;
    *) fail "profile must be hd, op1a-hd, uhd, xavc-hd, ard-hdf, ard-xdf, as11-dpp, as11-x1, rtve-hd, rtve-uhd, rtve-signed, rtve-promo," \
        "rtve-promo-uhd, rtve-com-hd, rtve-com-uhd, rtve-com-wav, rtve-ad, audio or ed2" ;;
esac
[ -r "${profilesFile}" ] || fail "no profile table: ${profilesFile}"
profileKnown=$(profileField "${profile}" 1)
[ -n "${profileKnown}" ] || fail "profile ${profile} is not in the profile table ${profilesFile}"

output=
video=
audio=
rate=
tracks=
bits=
dataRate=
soundCoding=
cbgSize=
longGop=0
timecode=
channels=
bitsPerSample=
raw2bmx=raw2bmx
dryRun=0
rtve=0
as11Core=
ukDpp=
segments=
activeFormat=
dmXml=
mcaLabels=
transfer=
layoutMode=
ancFile=
ancSize=
while getopts o:v:a:f:m:b:e:s:g:Gt:c:r:A:U:S:F:D:L:T:l:x:X:nhR option; do
    case ${option} in
        o) output=${OPTARG} ;;
        v) video=${OPTARG} ;;
        a) audio=${OPTARG} ;;
        f) rate=${OPTARG} ;;
        m) tracks=${OPTARG} ;;
        b) bits=${OPTARG} ;;
        e) dataRate=${OPTARG} ;;
        s) soundCoding=${OPTARG} ;;
        g) cbgSize=${OPTARG} ;;
        G) longGop=1 ;;
        t) timecode=${OPTARG} ;;
        c) channels=${OPTARG} ;;
        r) raw2bmx=${OPTARG} ;;
        A) as11Core=${OPTARG} ;;
        U) ukDpp=${OPTARG} ;;
        S) segments=${OPTARG} ;;
        F) activeFormat=${OPTARG} ;;
        D) dmXml=${OPTARG} ;;
        L) mcaLabels=${OPTARG} ;;
        T) transfer=${OPTARG} ;;
        l) layoutMode=${OPTARG} ;;
        x) ancFile=${OPTARG} ;;
        X) ancSize=${OPTARG} ;;
        n) dryRun=1 ;;
        R) rtve=1 ;;
        *) usage ;;
    esac
done
# getopts stops at the first argument that is not an option: whatever follows would be dropped without a message.
shift $((OPTIND - 1))
[ $# -eq 0 ] || fail "unexpected argument: $1 (options after it were not read; quote values that contain spaces)"
if [ "${profile}" = ed2 ]; then
    [ -n "${output}" ] && [ -n "${audio}" ] || usage
    [ -z "${video}${rate}${tracks}${dataRate}${soundCoding}${cbgSize}${timecode}${as11Core}${ukDpp}${segments}" ] &&
        [ -z "${activeFormat}${dmXml}${mcaLabels}${transfer}${layoutMode}" ] && [ "${rtve}" -eq 0 ] &&
        [ "${longGop}" -eq 0 ] || fail "ed2 takes no -v, -f, -m, -e, -s, -g, -G, -t, -A, -U, -S, -F, -D, -L, -T, -l or -R"
    case ${bits} in 16 | 20 | 24) ;; *) fail "ed2 needs -b 16, 20 or 24" ;; esac
    case ${output} in *.mxf) ;; *) fail "ed2 output must end in .mxf: ${output}" ;; esac
    outputBase=${output%.mxf}
    for companion in "${outputBase}_AES1.mxf" "${outputBase}_AES2.mxf"; do
        [ -e "${companion}" ] && fail "output exists: ${companion}"
    done
else
    timecode=${timecode:-00:00:00:00}
    # A sound file has no pictures: the rate only counts the frames of -t.
    [ "${clip}" != wave ] || rate=${rate:-25}
    [ -n "${output}" ] && [ -n "${audio}" ] && [ -n "${rate}" ] || usage
    [ -e "${output}" ] && fail "output exists: ${output}"
fi
if [ "${profile}" = ed2 ]; then
    :
elif [ "${profile}" = audio ]; then
    [ -z "${video}" ] || fail "-v does not apply to the audio profile"
    [ "${rtve}" -eq 0 ] || fail "-R applies only to the video profiles"
elif [ "${clip}" = wave ]; then
    [ -z "${video}${tracks}${soundCoding}" ] && [ "${rtve}" -eq 0 ] || fail "${profile} takes no -v, -m, -s or -R"
    case ${output} in *.wav) ;; *) fail "${profile} output must end in .wav: ${output}" ;; esac
else
    [ -n "${video}" ] || usage
    [ -f "${video}" ] || fail "no video file: ${video}"
    [ -z "${soundCoding}" ] || fail "-s applies only to the audio profile"
    case ${profile} in
        ard-hdf | ard-xdf) [ "${rtve}" -eq 0 ] || fail "-R does not apply to the ARD ZDF profiles" ;;
        # The RTVE profiles apply the -R settings themselves.
        rtve-*)
            [ "${rtve}" -eq 0 ] || fail "${profile} applies the RTVE settings itself: -R does not apply"
            rtve=1
            ;;
        *) ;;
    esac
    # RTVE 12.2 and 24 (PCM) and the two layouts of 31, which have no Dolby E.
    case ${profile} in
        ard-xdf | rtve-signed | rtve-promo | rtve-promo-uhd | rtve-com-hd | rtve-com-uhd)
            [ -z "${tracks}" ] || fail "${profile} carries PCM tracks only: -m does not apply"
            ;;
        *) ;;
    esac
fi
# XAVC Long GOP 200 (RTVE 2.2), by the choice of the RTVE executive producer. The UHD promos are XAVC Intra 300 (12.1.2).
if [ "${longGop}" -eq 1 ]; then
    case ${profile} in rtve-uhd | rtve-com-uhd) ;; *) fail "-G applies only to rtve-uhd and rtve-com-uhd" ;; esac
    [ -z "${cbgSize}" ] || fail "-g is for XAVC Intra: it does not apply with -G"
    videoOption=--avc_high_422
    # SMPTE RDD 32 B.3: the Container Constraints Sub Descriptor.
    clipOptions="${clipOptions} --st379-2"
fi
# AS-11 UK DPP HD: uncompressed PCM only (Dolby E metadata goes in VANC, not in a sound track), the AS-11 Core and
# UK DPP frameworks and the segmentation are required, and the shim is "UK DPP HD".
if [ "${profile}" = as11-dpp ]; then
    [ -z "${tracks}" ] || fail "as11-dpp carries PCM tracks only: -m does not apply"
    [ "${rtve}" -eq 0 ] || fail "-R does not apply to as11-dpp"
    [ -n "${as11Core}" ] && [ -n "${ukDpp}" ] && [ -n "${segments}" ] || fail "as11-dpp needs -A, -U and -S"
    for metadataFile in "${as11Core}" "${ukDpp}" "${segments}"; do
        [ -f "${metadataFile}" ] || fail "no metadata file: ${metadataFile}"
    done
    tr -d '\r' <"${as11Core}" | grep -q '^ShimName: *UK DPP HD *$' ||
        fail "${as11Core}: ShimName must be UK DPP HD (AMWA AS-11 UK DPP HD)"
elif [ -n "${as11Core}${ukDpp}" ]; then
    fail "-A and -U apply only to as11-dpp"
elif [ -n "${segments}" ] && [ "${profile}" != as11-x1 ]; then
    fail "-S applies only to as11-dpp and as11-x1"
fi
# AS-11 X1: PCM only, one embedded XML document (UTF-8 without a byte-order mark, in the header metadata, which holds up to
# 65535 bytes), one segmentation track, MCA labels on every sound track and a BT.2020 picture.
transferLabel=
if [ "${profile}" = as11-x1 ]; then
    [ -z "${tracks}" ] || fail "as11-x1 carries PCM tracks only: -m does not apply"
    [ "${rtve}" -eq 0 ] || fail "-R does not apply to as11-x1"
    [ -n "${dmXml}" ] && [ -n "${mcaLabels}" ] && [ -n "${segments}" ] && [ -n "${transfer}" ] ||
        fail "as11-x1 needs -D, -L, -S and -T"
    for metadataFile in "${dmXml}" "${mcaLabels}" "${segments}"; do
        [ -f "${metadataFile}" ] || fail "no metadata file: ${metadataFile}"
    done
    case ${transfer} in
        pq) transferLabel=st2084 ;;
        hlg) transferLabel=hlg ;;
        sdr) transferLabel=bt2020 ;;
        *) fail "-T takes pq, hlg or sdr" ;;
    esac
    layoutMode=${layoutMode:-0}
    case ${layoutMode} in 0 | 1) ;; *) fail "-l takes the audio layout mode 0 or 1 (AMWA AS-11 X1)" ;; esac
    dmXmlSize=$(wc -c <"${dmXml}" | tr -d ' ')
    [ "${dmXmlSize}" -le 65535 ] || fail "${dmXml} has ${dmXmlSize} bytes: at most 65535 fit in the header metadata"
    dmXmlStart=$(od -An -tx1 -N3 "${dmXml}" | tr -d ' ')
    [ "${dmXmlStart}" != efbbbf ] || fail "${dmXml} starts with a byte-order mark (AMWA AS-11 X1 does not allow it)"
    # The first start tag that is not a declaration or a comment is the root element.
    dmXmlRoot=$(tr '\r\n\t' '   ' <"${dmXml}" |
        sed -e 's/<!--[^>]*-->//g' -e 's/<[?!][^>]*>//g' -e 's/^[^<]*<\([^>]*\)>.*$/\1/')
    case ${dmXmlRoot%% *} in
        Programmes_DM | *:Programmes_DM) ;;
        *) fail "${dmXml}: the root element must be Programmes_DM (AMWA AS-11 X1)" ;;
    esac
    case ${dmXmlRoot} in
        *http://www.amwa.tv/projects/rules/01/block/DM_Programmes/[\"\']*) ;;
        *) fail "${dmXml}: the root element is not in the AMWA DM_Programmes namespace" ;;
    esac
elif [ -n "${dmXml}${mcaLabels}${transfer}${layoutMode}" ]; then
    fail "-D, -L, -T and -l apply only to as11-x1"
fi
# ARD_ZDF_HDF01a/b: the picture descriptor has an Active Format Descriptor, with one of four codes (MediaInfo sources).
if [ "${profile}" = ard-hdf ]; then
    activeFormat=${activeFormat:-0}
    case ${activeFormat} in 0 | 4 | 8 | 9) ;; *) fail "-F takes 0, 4, 8 or 9 (ARD_ZDF_HDF01)" ;; esac
elif [ -n "${activeFormat}" ]; then
    fail "-F applies only to ard-hdf"
fi
if [ -n "${soundCoding}" ]; then
    [ -n "${tracks}" ] || fail "-s applies only with -m"
    case ${soundCoding} in urn:smpte:ul:*) ;; *) fail "-s takes a label such as urn:smpte:ul:060e2b34.04010101.04020202.03021c00" ;; esac
fi
[ -f "${audio}" ] || fail "no audio file: ${audio}"
if [ "${profile}" = ed2 ]; then
    :
elif [ -n "${tracks}" ]; then
    case ${bits} in 16 | 20 | 24) ;; *) fail "-m needs -b 16, 20 or 24" ;; esac
elif [ -n "${bits}" ]; then
    fail "-b applies only with -m"
fi
# xavc-hd: 1920x1080 Class 100 at 25 or 50 fps is 559,104 bytes (SMPTE RDD 32:2017 Table C.2, PDF page 24); -g overrides
if [ "${profile}" = xavc-hd ] && [ -z "${cbgSize}" ]; then
    cbgSize=559104
fi
if [ -n "${cbgSize}" ]; then
    case ${profile} in
        uhd | xavc-hd) ;;
        rtve-uhd | rtve-promo-uhd | rtve-com-uhd)
            # RTVE 2.2 and 12.1.2 name Class 300 (SMPTE RDD 32 Table C.3).
            [ "${cbgSize}" = 1250304 ] || fail "${profile} is XAVC Intra 300: -g takes only 1250304"
            ;;
        *) fail "-g applies only to the uhd, xavc-hd, rtve-uhd, rtve-promo-uhd and rtve-com-uhd profiles" ;;
    esac
    case ${cbgSize} in '' | *[!0-9]* | 0*) fail "-g takes a size in bytes, e.g. 1250304" ;; *) ;; esac
    clipOptions="${clipOptions} --xavc-intra-cbg ${cbgSize}"
fi
# BSkyB SMPTE 436 track (op1a-hd): raw ancillary frames of a constant size, as raw2bmx --anc needs them.
if [ -n "${ancFile}${ancSize}" ]; then
    [ "${profile}" = op1a-hd ] || fail "-x and -X apply only to the op1a-hd profile"
    [ -n "${ancFile}" ] && [ -n "${ancSize}" ] || fail "-x needs -X (the ancillary frame size in bytes), and -X needs -x"
    [ -f "${ancFile}" ] || fail "no ancillary file: ${ancFile}"
    case ${ancSize} in '' | *[!0-9]* | 0*) fail "-X takes a size in bytes, e.g. 24" ;; *) ;; esac
fi

# The video rate, passed to raw2bmx as num/den; the data rate must equal it or be half of it.
if [ "${profile}" != ed2 ]; then
    videoRational=$(rational "${rate}")
    [ -n "${videoRational}" ] || fail "invalid frame rate: ${rate}"
    videoNumerator=${videoRational% *}
    videoDenominator=${videoRational#* }
    rate="${videoNumerator}/${videoDenominator}"
    # RDD 9 Annex C lists HD422 1920x1080 at 23.98p, 25p, 29.97p, 50i and 59.94i, but the hd profile writes the 1080i
    # picture type, which raw2bmx takes at 25 and 30000/1001 only (a 23.98p file would need the 1080p type).
    # ARD_ZDF_HDF01a/b 1080i/25, ARD_ZDF_XDF01 1080p50, AS-11 UK DPP 1080i/25, X1 2160p25 and p50, RTVE 1.2 1080i/25, RTVE 2.1 2160p50.
    profileRates=$(profileField "${profile}" 4)
    ratesText=$(listText "${profileRates}")
    # inList only runs a case statement, so set -e being off inside it (SC2310) changes nothing.
    # shellcheck disable=SC2310
    inList "${profileRates}" "${rate}" || fail "${profile} runs at ${ratesText} fps, not ${rate}"
    if [ -n "${dataRate}" ]; then
        [ -n "${tracks}" ] || fail "-e applies only with -m"
        dataRational=$(rational "${dataRate}")
        [ -n "${dataRational}" ] || fail "invalid data frame rate: ${dataRate}"
        # SMPTE RDD 33 Table 2: Dolby E runs at 23.976, 24, 25, 29.97 or 30 frames per second, never above 30.
        [ "${dataRational% *}" -le $((30 * ${dataRational#* })) ] ||
            fail "data at ${dataRate}: Dolby E has no frame rate above 30 (SMPTE RDD 33 Table 2)"
        left=$((videoNumerator * ${dataRational#* }))
        right=$((${dataRational% *} * videoDenominator))
        # Without video the edit rate is the data's own.
        [ "${profile}" != audio ] || [ "${left}" -eq "${right}" ] ||
            fail "data at ${dataRate} does not fit the edit rate ${rate}: the audio profile needs the same rate"
        [ "${left}" -eq "${right}" ] || [ "${left}" -eq $((2 * right)) ] ||
            fail "data at ${dataRate} does not fit video at ${rate}: the video must run at the same rate or twice it"
        # Twice the data rate is defined for 50, 59.94 and 60 video only (SMPTE RDD 33 Table 4, RDD 19); no Dolby or
        # SMPTE document allows it at 48p or 47.952p.
        if [ "${left}" -ne "${right}" ]; then
            case $((videoNumerator * 1001 / videoDenominator)) in
                50050 | 60000 | 60060) ;;
                *) fail "data at ${dataRate} in video at ${rate}:" \
                    "twice the data rate is defined for 50, 59.94 and 60 video only" ;;
            esac
        fi
    fi
fi

# 24-bit audio: RTVE (-R) and the broadcaster profiles op1a-hd (BSkyB), xavc-hd (TV 2 Denmark) and ard-hdf
# (ARD_ZDF_HDF01a quantization bits 24) state it; ard-xdf follows ard-hdf.
# The column is 0 (any), 1 (24 bits) or 16.
needBits=$(profileField "${profile}" 5)
[ "${needBits}" != 1 ] && [ "${rtve}" -eq 0 ] || needBits=24

# WAVE header, found by walking the chunk headers of a RIFF, RF64 or BW64 file: the fmt chunk gives the channel count
# (unless -c), the sample rate and the word length. Every profile takes 48 kHz audio (AES3 channel status 0x85 is 48 kHz).
magic=$(dd if="${audio}" bs=1 count=4 2>/dev/null)
case ${magic} in RIFF | RF64 | BW64) ;; *) fail "${audio} is not a WAVE file" ;; esac
size=$(wc -c <"${audio}" | tr -d ' ')
at=12
sampleRate=
while [ $((at + 8)) -le "${size}" ]; do
    name=$(dd if="${audio}" bs=1 skip="${at}" count=4 2>/dev/null)
    length=$(od -An -tu4 -j$((at + 4)) -N4 "${audio}" | tr -d ' ')
    if [ "${name}" = "fmt " ]; then
        [ -n "${channels}" ] || channels=$(od -An -tu2 -j$((at + 10)) -N2 "${audio}" | tr -d ' ')
        sampleRate=$(od -An -tu4 -j$((at + 12)) -N4 "${audio}" | tr -d ' ')
        bitsPerSample=$(od -An -tu2 -j$((at + 22)) -N2 "${audio}" | tr -d ' ')
        break
    fi
    at=$((at + 8 + length + length % 2))
done
[ -n "${channels}" ] || fail "cannot read the channel count of ${audio}; give it with -c"
[ "${sampleRate}" = 48000 ] || fail "${audio} must be 48 kHz; it is ${sampleRate:-unknown} Hz"
if [ "${needBits}" -ne 0 ]; then
    [ "${bitsPerSample}" = "${needBits}" ] || fail "${profile} needs a ${needBits}-bit WAVE; ${audio} has ${bitsPerSample:-no fmt chunk} bits"
fi
case ${channels} in '' | *[!0-9]* | 0) fail "invalid channel count: ${channels}" ;; *) ;; esac
# Audio track counts: RDD 9 takes 2, 4 or 8; ARD_ZDF_HDF01a 8 and HDF01b 16, ARD_ZDF_XDF01 8 or 16; AS-11 UK DPP 4 or 16;
# RTVE 1.3 "a structure of 8 audios, even if some are empty" and 2.3 16; TV 2 Denmark 5.2 10.
if [ "${profile}" != ed2 ]; then
    profileChannels=$(profileField "${profile}" 3)
    channelsText=$(listText "${profileChannels}")
    # "N+" is at least N tracks. inList only runs a case statement, so set -e being off inside it (SC2310) changes nothing.
    # shellcheck disable=SC2310
    case ${profileChannels} in
        *+) [ "${channels}" -ge "${profileChannels%+}" ] ;;
        *) inList "${profileChannels}" "${channels}" ;;
    esac ||
        fail "${profile} takes ${channelsText} audio tracks, not ${channels}"
fi
# ED2: two AES3 pairs, AES1 (channels 1-2) and AES2 (channels 3-4). The data words must fit the WAVE word length.
if [ "${profile}" = ed2 ]; then
    [ "${channels}" -eq 4 ] || fail "ed2 takes a 4-channel WAVE (AES1 and AES2 pairs), not ${channels} channels"
    [ "${bitsPerSample}" -ge "${bits}" ] || fail "ed2 -b ${bits} does not fit the ${bitsPerSample}-bit WAVE ${audio}"
fi
# The marked tracks: each must exist and appear once.
marked=" "
for item in $(echo "${tracks}" | tr ',' ' '); do
    case ${item} in
        *-*) first=${item%-*}; last=${item#*-} ;;
        *) first=${item}; last=${item} ;;
    esac
    # Each end is plain decimal digits without a leading zero: "05" would pass the range test but never match the
    # marked list below, and the shell would read it as octal in arithmetic.
    for number in "${first}" "${last}"; do
        case ${number} in
            '' | *[!0-9]* | 0*) fail "-m takes track numbers and ranges such as 3,4 or 3-8" ;;
            *) ;;
        esac
    done
    [ "${first}" -ge 1 ] && [ "${first}" -le "${last}" ] && [ "${last}" -le "${channels}" ] ||
        fail "tracks ${item} are not in a ${channels}-channel file"
    track=${first}
    while [ "${track}" -le "${last}" ]; do
        case ${marked} in *" ${track} "*) fail "track ${track} given twice" ;; *) ;; esac
        marked="${marked}${track} "
        track=$((track + 1))
    done
done
# RTVE: Dolby E at 20 bits in whole AES pairs, in one of the layouts the specification gives. HD (1.3): tracks 1-2 are
# the Castilian Lt/Rt in PCM; Dolby E takes AES 3-4 (5-8, the Castilian layout) or AES 2-4 (3-8, with the co-official
# 2+2+2+2 on 3-4). UHD (2.3): Dolby E on 3-4 only; 1-2, the Dolby Atmos 5.1.4 bed on 5-14 and the audio description
# on 15-16 are PCM. The timecode starts at 0:00:00:00 (1.1, 2.1).
# The commercial master follows the video rules of the masters (31), and the signed video starts where its master does (24).
case ${profile} in
    rtve-hd | rtve-uhd | rtve-com-hd | rtve-com-uhd | rtve-signed)
        [ "${timecode}" = 00:00:00:00 ] ||
            fail "${profile}: the timecode starts at 00:00:00:00 (RTVE 1.1, 2.1), not ${timecode}"
        ;;
    *) ;;
esac
case ${profile} in
    rtve-hd | rtve-uhd)
        # The marked tracks as positional parameters, to count them; the raw2bmx command line is built later with set --.
        # shellcheck disable=SC2086
        set -- ${marked}
        lowest=3
        highest=4
        if [ "${profile}" = rtve-hd ]; then
            highest=8
            case $# in
                4) lowest=5 ;;
                6) lowest=3 ;;
                *) fail "rtve-hd: Dolby E goes on tracks 5-8 (Castilian) or 3-8 (co-official 2+2+2+2) (RTVE 1.3);" \
                    "give -m 5-8 or -m 3-8" ;;
            esac
        else
            [ $# -eq 2 ] || fail "rtve-uhd: Dolby E goes on tracks 3-4 (RTVE 2.3); give -m 3-4"
        fi
        [ "${bits}" = 20 ] || fail "${profile}: Dolby E is 20 bits (RTVE 1.3, 2.3); give -b 20"
        # RTVE 1.3, 2.3: Dolby E at the frame rate of the video, aligned. HD: 25 in 25. UHD: Dolby E has no 50 fps
        # rate (SMPTE RDD 33 Table 2), so it runs at 25 in 50p, one Dolby E frame per two pictures (RDD 33 Table 4).
        rtveDataRational=$(rational "${dataRate}")
        [ -n "${rtveDataRational}" ] && [ "${rtveDataRational% *}" -eq $((25 * ${rtveDataRational#* })) ] ||
            fail "${profile}: Dolby E runs at 25 frames per second (RTVE 1.3, 2.3); give -e 25"
        for track in ${marked}; do
            [ "${track}" -ge "${lowest}" ] && [ "${track}" -le "${highest}" ] ||
                fail "${profile}: Dolby E goes only on tracks ${lowest}-${highest}, not on track ${track}"
        done
        ;;
    *) ;;
esac

# The WAVE is given twice: plain, then after --aes3-non-audio. Channels are numbered across the inputs, so channel
# c of the second copy is channels + c. Each track takes its channel from the copy it calls for.
map=
channel=0
while [ "${channel}" -lt "${channels}" ]; do
    source=${channel}
    case ${marked} in *" $((channel + 1)) "*) source=$((channels + channel)) ;; *) ;; esac
    map="${map}${map:+;}${source}"
    channel=$((channel + 1))
done

# AS-11 X1: one track per soundfield group, so the tracks come from the labels file: a track takes as many channels as it
# has ch lines. awk prints the track map, or "error" and the rule that the file breaks. The rules: a chan from 0 without
# gaps for each channel, one soundfield group with a spoken language, one or more groups of soundfield groups repeated on
# every track, and no spoken language on channels and groups of groups. In layout mode 1 the first track is L R and the
# second L R C LFE Ls Rs.
if [ "${profile}" = as11-x1 ]; then
    map=$(tr -d '\r' <"${mcaLabels}" | awk -v total="${channels}" -v mode="${layoutMode}" '
        function bad(text) { if (!failed) print "error " text; failed = 1; exit 1 }
        function finish(    i, order, list) {
            if (track < 0) return
            if (count == 0) bad("track " track " has no channel labels")
            for (i = 0; i < count; i++) {
                if (!(i in names)) bad("track " track ": chan must number its " count " channels from 0")
                order = order (i ? " " : "") names[i]
                list = list (i ? "," : "") (next_channel + i)
            }
            if (groups != 1) bad("track " track " has " groups " soundfield groups (sg), 1 needed")
            if (sets < 1) bad("track " track " has no group of soundfield groups (gg)")
            if (mode == 1 && track == 0 && !(order == "chL chR" && group == "sgST"))
                bad("layout mode 1: track 0 must be sgST with chL chR")
            if (mode == 1 && track == 1 && !(order == "chL chR chC chLFE chLs chRs" && group == "sg51"))
                bad("layout mode 1: track 1 must be sg51 with chL chR chC chLFE chLs chRs")
            next_channel += count
            map = map (map == "" ? "" : ";") list
        }
        BEGIN { track = -1; next_channel = 0 }
        {
            gsub(/\\./, "")
            gsub(/"[^"]*"/, "q")
            gsub(/\047[^\047]*\047/, "q")
            sub(/#.*/, "")
            gsub(/[ \t]/, "")
        }
        $0 == "" { next }
        /^[0-9]+$/ {
            finish()
            if ($0 + 0 != track + 1) bad("track index " $0 ", " (track + 1) " expected")
            track = $0 + 0; count = 0; groups = 0; sets = 0; group = ""
            split("", names)
            next
        }
        {
            if (track < 0) bad("a label comes before the first track index")
            symbol = $0
            sub(/,.*/, "", symbol)
            properties = tolower($0) ","
            gsub(/_/, "", properties)
            language = properties ~ /,(lang|rfc5646spokenlanguage)=[^,]/
            if (properties ~ /,repeat=(false|0|no),/) bad("track " track ": every track carries its groups, repeat=false is not allowed")
            if (symbol ~ /^ch/) {
                if (language) bad("track " track ": the language goes on the sg line, not on " symbol)
                if (!match(properties, /,chan=[0-9]+,/)) bad("track " track ": " symbol " has no chan")
                number = substr(properties, RSTART + 6, RLENGTH - 7) + 0
                if (number in names) bad("track " track ": chan " number " given twice")
                names[number] = symbol
                count++
            } else if (symbol ~ /^gg/) {
                if (language) bad("track " track ": the language goes on the sg line, not on " symbol)
                sets++
            } else {
                if (!language) bad("track " track ": " symbol " has no lang")
                group = symbol
                groups++
            }
        }
        END {
            if (failed) exit 1
            finish()
            if (track < 0) bad("no tracks")
            if (next_channel != total) bad("the labels are for " next_channel " channels, the WAVE has " total)
            print map
        }') || fail "${mcaLabels}: ${map#error }"
fi

# Colour metadata. BT.709 for xavc-hd (TV 2 Denmark 5.2) and, with -R, for hd and op1a-hd (RTVE 1.2). With -R, uhd
# takes BT.2020 primaries and HLG transfer (RTVE 2.1). Without -R, uhd and the HD profiles pass no colour options; raw2bmx
# may still map some from the stream (an MPEG-2 hd file gets BT.709 transfer and coding equations, no primaries).
videoColour=
case ${profile} in
    uhd | rtve-uhd | rtve-promo-uhd | rtve-com-uhd) [ "${rtve}" -eq 0 ] || videoColour="--color-prim bt2020 --coding-eq bt2020 --transfer-ch hlg" ;;
    # ARD_ZDF_HDF01a: transfer characteristic ITU-R BT.709.
    xavc-hd) videoColour="--color-prim bt709 --coding-eq bt709 --transfer-ch bt709" ;;
    ard-hdf) videoColour="--color-prim bt709 --coding-eq bt709 --transfer-ch bt709 --afd ${activeFormat}" ;;
    # AS-11 X1: BT.2020 with 10-bit narrow range levels.
    as11-x1)
        videoColour="--color-prim bt2020 --coding-eq bt2020 --transfer-ch ${transferLabel}"
        videoColour="${videoColour} --black-level 64 --white-level 940 --color-range 897"
        ;;
    # ARD_ZDF_XDF01: ITU-R BT.709 (MediaInfo sources).
    ard-xdf) videoColour="--color-prim bt709 --coding-eq bt709 --transfer-ch bt709" ;;
    *) [ "${rtve}" -eq 0 ] || videoColour="--color-prim bt709 --coding-eq bt709 --transfer-ch bt709" ;;
esac

# ED2: one OP-Atom file per AES pair. The WAVE is passed once; --track-map takes channels 0,1 (AES1) or 2,3 (AES2) as
# the single 2-channel track. Dolby E sound coding label: SMPTE ST 382 7.2.1 (the one raw2bmx documents for Dolby E).
if [ "${profile}" = ed2 ]; then
    dolbyECoding=urn:smpte:ul:060e2b34.04010101.04020202.03021c00
    pair=1
    for pairChannels in 0,1 2,3; do
        set -- "${raw2bmx}" -t "${clip}" --opatom -o "${outputBase}_AES${pair}.mxf" --track-map "${pairChannels}" \
            --aes3-non-audio "${bits}" --sound-coding "${dolbyECoding}" --wave "${audio}"
        if [ "${dryRun}" -eq 1 ]; then
            printf '%s\n' "$*"
        else
            "$@"
        fi
        pair=$((pair + 1))
    done
    exit 0
fi

# RTVE sound files: every channel in one WAVE file, with the bext chunk that raw2bmx writes (EBU Tech 3285).
if [ "${clip}" = wave ]; then
    set -- "${raw2bmx}" -t wave -f "${rate}" -y "${timecode}" -o "${output}" --wave "${audio}"
    if [ "${dryRun}" -eq 1 ]; then
        printf '%s\n' "$*"
    else
        "$@"
    fi
    exit 0
fi

# clipOptions and videoColour are unquoted on purpose: each holds whole options separated by spaces.
# shellcheck disable=SC2086
set -- "${raw2bmx}" -t "${clip}" ${clipOptions} -f "${rate}" -y "${timecode}" -o "${output}" --track-map "${map}"
if [ "${profile}" = as11-dpp ]; then
    set -- "$@" --dm-file as11 "${as11Core}" --dm-file dpp "${ukDpp}" --seg "${segments}"
fi
if [ "${profile}" = as11-x1 ]; then
    set -- "$@" --seg "${segments}" --xml-scheme-id as11 --embed-xml "${dmXml}" \
        --audio-layout "as11-mode-${layoutMode}" --track-mca-labels as11 "${mcaLabels}"
fi
if [ -n "${videoOption}" ]; then
    # shellcheck disable=SC2086
    set -- "$@" ${videoColour} "${videoOption}" "${video}"
fi
if [ -n "${ancFile}" ]; then
    set -- "$@" --anc-const "${ancSize}" --anc "${ancFile}"
fi
set -- "$@" --wave "${audio}"
if [ "${marked}" != " " ]; then
    set -- "$@" --aes3-non-audio "${bits}"
    # ARD_ZDF_HDF01a lists the Dolby E label for Dolby E tracks.
    [ "${profile}" != ard-hdf ] || soundCoding=urn:smpte:ul:060e2b34.04010101.04020202.03021c00
    if [ -n "${soundCoding}" ]; then
        set -- "$@" --sound-coding "${soundCoding}"
    fi
    set -- "$@" --wave "${audio}"
fi
if [ "${dryRun}" -eq 1 ]; then
    printf '%s\n' "$*"
else
    "$@"
fi
