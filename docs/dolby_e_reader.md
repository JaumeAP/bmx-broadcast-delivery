# External Dolby E metadata reader

`mxf_smpte_check.py` finds the Dolby E bursts by itself, and with some delivery profiles it checks their place, word length and alignment. It does not decode the Dolby E frame, so it cannot read its metadata (SMPTE RDD 6). An external program can do that part. It is optional: without it the checker works the same and its report says that the metadata is not checked.

Set `DOLBY_E_READER` to the path of the program:

```sh
DOLBY_E_READER=/path/to/reader python3 tools/smpte_check/mxf_smpte_check.py FILE.mxf
```

Any program with this interface can be used.

## Interface

The checker runs the program once for each Dolby E pair, without arguments.

- Standard input: the samples of the pair as headerless PCM, two interleaved channels of 24-bit little endian samples at 48 kHz.
- Standard output: one JSON object in UTF-8, as below.
- Exit status: 0 for a report, 1 when the input has no valid Dolby E frame, any other value for a failure of the program.

| Field | Value |
|---|---|
| `version` | 1 |
| `frames` | Number of Dolby E frames |
| `damaged` | `frames`: number of frames with damaged metadata; `first`: the first one, when there is any |
| `timecode` | `first`: the first timecode as text, or null; `missing`: frames without timecode; `breaks`: number of discontinuities; `firstBreak`: frame of the first one, when there is any |
| `descriptions` | For each programme, the list of its description texts |
| `runCount` | Number of runs of frames with the same metadata |
| `runs` | The runs in order; the program may list only the first ones |

Frames are counted from 0. Each run has `firstFrame`, `frames`, `frameRate` (text, such as `25`), `programConfigName` (text, such as `5.1+2`) and `programmes`, a list with the AC-3 metadata of each programme. The checker reads these fields of a programme, with the names and codes of RDD 6: `bsmod`, `lfeon`, `xbsi1e`, `dmixmod`, `sur90on`, `compre` and `compr1`, and `dialnorm` when the profile asks for it. The fields `lfeon`, `xbsi1e`, `sur90on` and `compre` are booleans, the others are numbers. Other fields are ignored.

## Rules

The checker reads the pairs of consecutive tracks (1-2, 3-4 and so on) that are marked as non-audio and carry Dolby E, in frame-wrapped 24-bit mono sound. For every pair:

| Rule | Finding |
|---|---|
| No frame with damaged metadata (the audio is not checked) | Error |
| The frame rate of the metadata is that of the pictures, or half of it above 30 pictures per second (SMPTE RDD 19) | Error |
| Continuous timecode | Warning |

The report also lists the number of frames, the first timecode, the programme configuration, and the service type and RF profile of each programme.

## Profile column

The column "Dolby E metadata" of a profile table asks for more. It is a list of track pairs, each with its programme configuration and the needs that apply to it:

```
5-6=5.1+2:lfe:timecode,7-8=5.1+2
```

A pair without Dolby E is not judged by this column. Each difference is an error of the profile.

| Need | Meaning |
|---|---|
| `downmix-loro`, `downmix-ltrt` | Preferred stereo downmix of programme 1 |
| `phase-shift-off` | Surround Phase Shift of programme 1 disabled |
| `lfe` | LFE channel of programme 1 indicated |
| `rf-profile` | Every programme states a dynamic range profile for RF; the profile "none" is accepted |
| `timecode` | Every frame has a timecode |
| `text` | Every programme has a description text |
| `dialnorm-23` | The dialogue level of every programme is -23, 1 dB more or less (`dialnorm` 22 to 24) |

No profile in [profiles.tsv](../meta/dolby_e_delivery/profiles.tsv) uses the column. `DOLBY_E_PROFILES` names another table.
