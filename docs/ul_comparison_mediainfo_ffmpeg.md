# Universal Labels: bmx compared with MediaInfo and FFmpeg

Read from the source of MediaInfoLib 26.10 (`File_Mxf.cpp`) and FFmpeg 9.1 (`libavformat/mxf.c`, `mxfdec.c`) and
from `deps/libMXF/mxf/mxf_labels_and_keys.h` and `mxf_types.h`. Nothing here was run against files: where a tool
"would not recognise" a label, that is read from its matching code. Limited to the sound essence coding labels, the
sound essence container labels, the ST 2086 properties and `signal_standard`.

## Sound essence coding

| Label | bmx | MediaInfo | FFmpeg |
|---|---|---|---|
| Uncompressed sound (`04.02.02.01.01`) | `ST382_UNC_SOUND` | "PCM" | its "uncompressed" label has `0x00` in byte 13, bmx's has `0x01`, so it is not matched by label |
| Undefined sound (`04.02.02.01.7f`) | `UNDEFINED_SOUND` | "PCM" | matched |
| Multi-channel audio (`04.02.02.01.02.01`) | `MGA_UNC_SOUND` | not named | not known |
| A-law (`04.02.02.02.03.01.01`) | `ALaw` | not checked | not checked |
| Dolby E (`04.02.02.03.02.1c`) | set with `--sound-coding` only | named (`0x1C`) | commented out (`mxf.c:81`) |
| AC-3, MPEG audio layers 1-3, AAC (SMPTE ST 381-4 and legacy ADTS), PCM_S16BE of Omneon, DV audio | no constant | named | named (AC-3, MPEG, AAC, PCM_S16BE) |

## Sound essence container

bmx has labels for BWF and AES3 (frame, clip, custom), A-law and MGA (frame, clip), and MultipleWrappings.
MediaInfo names only the "Frame" mapping of MGA, so MGA clip shows an empty wrapping. bmx has no constant for AAC
ADIF, ADTS and LATM, IAB (`0x1D`) and the MPEG elementary audio container that FFmpeg reads.

## Other

1. ST 2086 mastering display properties: bmx, FFmpeg and MediaInfo use the same ULs.
2. MaxCLL and MaxFALL: FFmpeg reads them with an Apple UL (`06.0e.2b.34.01.01.01.0e.0e.20.04.01.05.03.01.01` and
   `...01.02`); bmx has neither the UL nor the property.
3. `signal_standard` 0 to 7 (None, ITU601, ITU1358, SMPTE347M, SMPTE274M, SMPTE296M, SMPTE349M, SMPTE428-1) equals
   MediaInfo's list. FFmpeg handles 1 to 6.

Not compared: the video essence container labels and a full dump of every label in the header against MediaInfo's
table. MCA labels: see [mca_labels_format.md](./mca_labels_format.md).
