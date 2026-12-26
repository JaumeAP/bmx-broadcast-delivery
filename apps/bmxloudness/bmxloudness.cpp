/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

/*
 * bmxloudness: programme loudness of a 48 kHz PCM WAVE file, for the optional EBU layer
 * (EBU R 128). Measures, per ITU-R BS.1770-5 and EBU Tech 3341 / 3342:
 *   - integrated loudness (LUFS): K-weighting, 400 ms blocks with 75 % overlap,
 *     absolute gate -70 LUFS, relative gate -10 LU
 *   - loudness range (LU): 3 s short-term windows every 100 ms, absolute gate -70 LUFS,
 *     relative gate -20 LU, 10th to 95th percentile
 *   - maximum momentary (400 ms) and short-term (3 s) loudness (LUFS), not gated, every 10 ms
 *   - maximum true peak (dBTP): 4x oversampling with a windowed-sinc interpolator
 *     (BS.1770-5 Annex 2 allows any interpolator that meets its accuracy)
 *   - maximum sample peak (dBFS)
 *
 * The file is read in blocks of 100 ms, so the memory use does not depend on the length of
 * the file. Only the 100 ms mean square of each channel is kept for the gating.
 *
 * The input is a RIFF WAVE file with 16, 24 or 32 bit integer or 32 bit float PCM at 48 kHz,
 * e.g. written by bmxtranswrap -t wave. With --pcm it is integer PCM samples with no header, of any
 * length, from a file or from the standard input ("-").
 *
 * With --target, --tolerance and --max-tp, the exit status is 0 when the file meets the
 * target and 1 when it does not; 2 is an error.
 */

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#endif

#if defined(BMX_HAVE_ACCELERATE)
#include <Accelerate/Accelerate.h>
#endif

namespace
{

const double kPi = 3.14159265358979323846;
const double kAbsoluteGate = -70.0;
const size_t kTpPhases = 4;
const size_t kTpTapsPerPhase = 32;
const size_t kChunkFrames = 4800;   // 100 ms at 48 kHz
const size_t kMomentaChunks = 4;    // 400 ms
const size_t kShortTermChunks = 30; // 3 s
const size_t kStepFrames = 480;     // 10 ms, a divisor of kChunkFrames
const uint32_t kSampleRate = 48000;

// fseek and ftell take a long, which has 32 bits on Windows
int seek_file(FILE *file, int64_t offset, int origin)
{
#if defined(_WIN32)
    return _fseeki64(file, offset, origin);
#else
    return fseeko(file, (off_t)offset, origin);
#endif
}

int64_t tell_file(FILE *file)
{
#if defined(_WIN32)
    return _ftelli64(file);
#else
    return (int64_t)ftello(file);
#endif
}

struct WaveInfo
{
    uint32_t sample_rate = 0;
    uint16_t channels = 0;
    uint16_t bits = 0;
    uint16_t format = 0; // 1 PCM, 3 IEEE float
    uint64_t data_bytes = 0;
};

uint32_t le32(const unsigned char *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

uint16_t le16(const unsigned char *p)
{
    return (uint16_t)(p[0] | (p[1] << 8));
}

// Opens the file and parses the RIFF chunks. On success the file is positioned at the first
// sample of the data chunk, and data_bytes is limited to the bytes that are in the file.
bool open_wave(const char *filename, FILE **file, WaveInfo *info, std::string *error)
{
    *file = fopen(filename, "rb");
    if (!*file) {
        *error = "failed to open file";
        return false;
    }
    unsigned char header[12];
    if (fread(header, 1, 12, *file) != 12 || memcmp(header, "RIFF", 4) != 0 || memcmp(header + 8, "WAVE", 4) != 0) {
        *error = "not a RIFF WAVE file";
        return false;
    }
    bool have_fmt = false;
    unsigned char chunk[8];
    while (fread(chunk, 1, 8, *file) == 8) {
        uint32_t size = le32(chunk + 4);
        if (memcmp(chunk, "fmt ", 4) == 0) {
            if (size < 16 || size > 1024) {
                *error = "invalid fmt chunk";
                return false;
            }
            std::vector<unsigned char> fmt(size);
            if (fread(fmt.data(), 1, size, *file) != size) {
                *error = "truncated fmt chunk";
                return false;
            }
            info->format = le16(&fmt[0]);
            info->channels = le16(&fmt[2]);
            info->sample_rate = le32(&fmt[4]);
            info->bits = le16(&fmt[14]);
            if (info->format == 0xFFFE && size >= 26) { // WAVE_FORMAT_EXTENSIBLE: sub format GUID
                info->format = le16(&fmt[24]);
            }
            have_fmt = true;
            if (size & 1) {
                seek_file(*file, 1, SEEK_CUR);
            }
        } else if (memcmp(chunk, "data", 4) == 0) {
            if (!have_fmt) {
                break;
            }
            bool ok_format = (info->format == 1 && (info->bits == 16 || info->bits == 24 || info->bits == 32)) ||
                             (info->format == 3 && info->bits == 32);
            if (!ok_format || info->channels == 0) {
                *error = "unsupported sample format";
                return false;
            }
            // a data size beyond the end of the file is limited to the bytes that are there
            int64_t data_start = tell_file(*file);
            if (data_start < 0 || seek_file(*file, 0, SEEK_END) != 0) {
                *error = "cannot seek";
                return false;
            }
            int64_t file_end = tell_file(*file);
            uint64_t available = file_end > data_start ? (uint64_t)(file_end - data_start) : 0;
            info->data_bytes = std::min<uint64_t>(size, available);
            seek_file(*file, data_start, SEEK_SET);
            return true;
        } else {
            seek_file(*file, (int64_t)size + (size & 1), SEEK_CUR);
        }
    }
    *error = have_fmt ? "no data chunk" : "no fmt chunk";
    return false;
}

// Opens headerless PCM samples, "-" for the standard input. They end where the file ends.
bool open_pcm(const char *filename, uint16_t channels, uint16_t bits, FILE **file, WaveInfo *info, std::string *error)
{
    if (strcmp(filename, "-") == 0) {
#if defined(_WIN32)
        _setmode(_fileno(stdin), _O_BINARY);
#endif
        *file = stdin;
    } else {
        *file = fopen(filename, "rb");
    }
    if (!*file) {
        *error = "failed to open file";
        return false;
    }
    info->format = 1;
    info->channels = channels;
    info->bits = bits;
    info->sample_rate = kSampleRate;
    info->data_bytes = UINT64_MAX;
    return true;
}

// Reads up to max_frames complete frames as interleaved samples in -1.0..1.0. Returns the number
// of frames read, which is less than max_frames only at the end of the data.
size_t read_frames(FILE *file, const WaveInfo &info, uint64_t *data_bytes, size_t max_frames, std::vector<float> *out)
{
    const size_t bytes_per_sample = info.bits / 8;
    const size_t frame_bytes = bytes_per_sample * info.channels;
    size_t frames = (size_t)std::min<uint64_t>(max_frames, *data_bytes / frame_bytes);
    std::vector<unsigned char> raw(frames * frame_bytes);
    frames = fread(raw.data(), frame_bytes, frames, file);
    raw.resize(frames * frame_bytes);
    *data_bytes -= frames * frame_bytes;

    out->resize(frames * info.channels);
    for (size_t i = 0; i < frames * info.channels; i++) {
        const unsigned char *p = &raw[i * bytes_per_sample];
        float v;
        if (info.format == 3) {
            uint32_t u = le32(p);
            memcpy(&v, &u, sizeof(v));
        } else if (info.bits == 16) {
            v = (float)((int16_t)le16(p) / 32768.0);
        } else if (info.bits == 24) {
            int32_t s = (int32_t)(((uint32_t)p[0] << 8) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 24)) >> 8;
            v = (float)(s / 8388608.0);
        } else {
            v = (float)((int32_t)le32(p) / 2147483648.0);
        }
        (*out)[i] = v;
    }
    return frames;
}

// ITU-R BS.1770-5 Table 1 and Table 2: K-weighting filter coefficients at 48 kHz
struct Biquad
{
    double b0, b1, b2, a1, a2;
    double z1 = 0, z2 = 0;
    double process(double x)
    {
        double y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }
};

Biquad shelf_filter()
{
    Biquad f;
    f.b0 = 1.53512485958697;
    f.b1 = -2.69169618940638;
    f.b2 = 1.19839281085285;
    f.a1 = -1.69065929318241;
    f.a2 = 0.73248077421585;
    return f;
}

Biquad highpass_filter()
{
    Biquad f;
    f.b0 = 1.0;
    f.b1 = -2.0;
    f.b2 = 1.0;
    f.a1 = -1.99004745483398;
    f.a2 = 0.99007225036621;
    return f;
}

struct ChannelWeight
{
    double weight = 1.0;
    bool in_mix = true; // an LFE has weight 0 and is in the mix: it counts for the peaks
};

struct Channel : ChannelWeight
{
    Biquad shelf = shelf_filter();
    Biquad highpass = highpass_filter();
    std::vector<double> history = std::vector<double>(kTpTapsPerPhase, 0.0);
    size_t history_pos = 0;
    double chunk_sum_squares = 0;
};

double to_lufs(double mean_square)
{
    return -0.691 + 10.0 * log10(mean_square);
}

// Mean of the block powers that are above both the absolute gate and gate_lufs. Returns 0 when
// no block passes.
double mean_power_above(const std::vector<double> &powers, double gate_lufs)
{
    double sum = 0;
    size_t n = 0;
    for (double p : powers) {
        if (p > 0 && to_lufs(p) > kAbsoluteGate && to_lufs(p) > gate_lufs) {
            sum += p;
            n++;
        }
    }
    return n ? sum / (double)n : 0.0;
}

// Mean power of each window of n consecutive chunk powers, one window every chunk
std::vector<double> window_powers(const std::vector<double> &chunks, size_t n)
{
    std::vector<double> powers;
    if (chunks.size() < n) {
        return powers;
    }
    double sum = 0;
    for (size_t i = 0; i < n; i++) {
        sum += chunks[i];
    }
    powers.push_back(sum / (double)n);
    for (size_t i = n; i < chunks.size(); i++) {
        sum += chunks[i] - chunks[i - n];
        powers.push_back(sum / (double)n);
    }
    return powers;
}

double integrated_lufs(const std::vector<double> &chunks)
{
    std::vector<double> blocks = window_powers(chunks, kMomentaChunks);
    double absolute = mean_power_above(blocks, -HUGE_VAL);
    if (absolute <= 0) {
        return -HUGE_VAL;
    }
    double relative = mean_power_above(blocks, to_lufs(absolute) - 10.0);
    return relative > 0 ? to_lufs(relative) : -HUGE_VAL;
}

double loudness_range(const std::vector<double> &chunks)
{
    std::vector<double> short_term = window_powers(chunks, kShortTermChunks);
    double mean = mean_power_above(short_term, -HUGE_VAL);
    if (mean <= 0) {
        return 0.0;
    }
    double threshold = to_lufs(mean) - 20.0;
    std::vector<double> levels;
    for (double p : short_term) {
        if (p > 0 && to_lufs(p) >= kAbsoluteGate && to_lufs(p) >= threshold) {
            levels.push_back(to_lufs(p));
        }
    }
    if (levels.empty()) {
        return 0.0;
    }
    std::sort(levels.begin(), levels.end());
    size_t n = levels.size();
    double low = levels[(size_t)lround(0.10 * (double)(n - 1))];
    double high = levels[(size_t)lround(0.95 * (double)(n - 1))];
    return high - low;
}

// Maximum of the mean power of a window that slides in steps of 10 ms: the maximum momentary and short-term loudness
class SlidingMaximum
{
public:
    explicit SlidingMaximum(size_t steps) : mSteps(steps, 0.0) {}

    void add(double power)
    {
        mSteps[mCount % mSteps.size()] = power;
        mCount++;
        if (mCount < mSteps.size()) {
            return; // the window is not full
        }
        // summed again every time: a running sum would keep the rounding of louder parts
        double sum = 0;
        for (double p : mSteps) {
            sum += p;
        }
        mMaximum = std::max(mMaximum, sum / (double)mSteps.size());
    }

    double lufs() const { return mMaximum > 0 ? to_lufs(mMaximum) : -HUGE_VAL; }

private:
    std::vector<double> mSteps;
    size_t mCount = 0;
    double mMaximum = 0;
};

// Kaiser-windowed sinc interpolator, kTpPhases phases of kTpTapsPerPhase taps
std::vector<std::vector<double>> true_peak_filter()
{
    const size_t total = kTpPhases * kTpTapsPerPhase;
    const double beta = 8.0;
    auto bessel_i0 = [](double x) {
        double sum = 1, term = 1;
        for (int k = 1; k < 50; k++) {
            term *= (x / (2.0 * k)) * (x / (2.0 * k));
            sum += term;
        }
        return sum;
    };
    std::vector<std::vector<double>> phases(kTpPhases, std::vector<double>(kTpTapsPerPhase));
    // centred on sample total/2: the phase with a zero fractional delay passes the input samples through
    double center = (double)total / 2.0;
    for (size_t n = 0; n < total; n++) {
        double offset = (double)n - center;
        double t = offset / (double)kTpPhases;
        double sinc = (std::fabs(t) < 1e-12) ? 1.0 : sin(kPi * t) / (kPi * t);
        double r = offset / center;
        double window = bessel_i0(beta * sqrt(std::max(0.0, 1.0 - r * r))) / bessel_i0(beta);
        phases[n % kTpPhases][n / kTpPhases] = sinc * window;
    }
    return phases;
}

// Adds x to the channel's history and returns the largest absolute interpolated sample for it
double true_peak_update(Channel *ch, double x, const std::vector<std::vector<double>> &phases)
{
    const size_t n = ch->history.size();
    ch->history[ch->history_pos] = x;
    ch->history_pos = (ch->history_pos + 1) % n;
    double peak = 0;
    for (const std::vector<double> &phase : phases) {
        double sum = 0;
#if defined(BMX_HAVE_ACCELERATE)
        // the history is circular: newest to oldest runs down from history_pos - 1, then down from n - 1
        const vDSP_Length head = (vDSP_Length)ch->history_pos;
        double tail_sum = 0;
        if (head > 0) {
            vDSP_dotprD(&phase[0], 1, &ch->history[head - 1], -1, &sum, head);
        }
        vDSP_dotprD(&phase[head], 1, &ch->history[n - 1], -1, &tail_sum, (vDSP_Length)n - head);
        sum += tail_sum;
#else
        for (size_t k = 0; k < phase.size(); k++) {
            sum += phase[k] * ch->history[(ch->history_pos + n - 1 - k) % n];
        }
#endif
        peak = std::max(peak, fabs(sum));
    }
    return peak;
}

double to_db(double v)
{
    return v > 0 ? 20.0 * log10(v) : -HUGE_VAL;
}

void print_lufs(const char *name, double value)
{
    if (std::isfinite(value)) {
        printf("%s: %.1f\n", name, value);
    } else {
        printf("%s: -inf\n", name);
    }
}

struct Options
{
    std::vector<ChannelWeight> weights;
    uint16_t pcm_channels = 0; // with --pcm
    uint16_t pcm_bits = 0;
    bool have_target = false;
    bool have_max_tp = false;
    double target = 0;
    double tolerance = 1.0;
    bool have_tolerance = false;
    double max_tp = 0;
    const char *filename = nullptr;
};

void usage(const char *cmd)
{
    fprintf(
        stderr,
        "Usage: %s [options] <file.wav>\n"
        "       %s [options] --pcm <channels>,<bits> <file>|-\n"
        "Measures EBU R 128 programme loudness of 48 kHz PCM sound.\n"
        "Options:\n"
        "  --weights <w1,w2,...>  Channel weights (BS.1770-5 Table 3): 1.0 for L, R, C; 1.41 for Ls, Rs; lfe for LFE, "
        "which counts\n"
        "                         for the true peak only; 0 for channels outside the mix.\n"
        "                         Default 1.0 for every channel\n"
        "  --pcm <channels>,<bits>\n"
        "                         The input is little endian integer PCM at 48 kHz with no header, '-' for the "
        "standard "
        "input\n"
        "  --target <LUFS>        Integrated loudness target, e.g. -23\n"
        "  --tolerance <LU>       Allowed deviation from the target, with --target only. Default 1.0\n"
        "  --max-tp <dBTP>        Maximum permitted true peak, e.g. -1\n",
        cmd, cmd);
}

// Returns false, after printing the problem, when the command line is not valid
bool parse_options(int argc, const char **argv, Options *opt)
{
    for (int i = 1; i < argc; i++) {
        std::string arg = argv[i];
        bool has_value = i + 1 < argc;
        if (arg == "-h" || arg == "--help") {
            usage(argv[0]);
            exit(0);
        } else if (arg == "--weights" && has_value) {
            std::string list = argv[++i];
            size_t pos = 0;
            while (true) {
                size_t comma = list.find(',', pos);
                std::string item = list.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
                ChannelWeight channel;
                if (item == "lfe") {
                    channel.weight = 0;
                } else {
                    char *end;
                    channel.weight = strtod(item.c_str(), &end);
                    channel.in_mix = channel.weight > 0;
                    if (item.empty() || *end || !std::isfinite(channel.weight) || channel.weight < 0) {
                        fprintf(stderr, "Invalid --weights value '%s'\n", list.c_str());
                        return false;
                    }
                }
                opt->weights.push_back(channel);
                if (comma == std::string::npos) {
                    break;
                }
                pos = comma + 1;
            }
        } else if ((arg == "--target" || arg == "--tolerance" || arg == "--max-tp") && has_value) {
            char *end;
            double v = strtod(argv[++i], &end);
            if (argv[i][0] == '\0' || *end || !std::isfinite(v) || (arg == "--tolerance" && v < 0)) {
                fprintf(stderr, "Invalid %s value '%s'\n", arg.c_str(), argv[i]);
                return false;
            }
            if (arg == "--target") {
                opt->target = v;
                opt->have_target = true;
            } else if (arg == "--tolerance") {
                opt->tolerance = v;
                opt->have_tolerance = true;
            } else {
                opt->max_tp = v;
                opt->have_max_tp = true;
            }
        } else if (arg == "--pcm" && has_value) {
            unsigned channels, bits;
            char extra;
            if (sscanf(argv[++i], "%u,%u%c", &channels, &bits, &extra) != 2 || channels < 1 || channels > 256 ||
                (bits != 16 && bits != 24 && bits != 32)) {
                fprintf(stderr, "Invalid --pcm value '%s'\n", argv[i]);
                return false;
            }
            opt->pcm_channels = (uint16_t)channels;
            opt->pcm_bits = (uint16_t)bits;
        } else if ((arg == "-" || arg[0] != '-') && !opt->filename) {
            opt->filename = argv[i];
        } else {
            fprintf(stderr, "Unknown or incomplete option '%s'\n", argv[i]);
            return false;
        }
    }
    if (!opt->filename) {
        fprintf(stderr, "No input file\n");
        return false;
    }
    if (strcmp(opt->filename, "-") == 0 && !opt->pcm_channels) {
        fprintf(stderr, "The standard input needs --pcm\n");
        return false;
    }
    if (opt->have_tolerance && !opt->have_target) {
        fprintf(stderr, "--tolerance needs --target\n");
        return false;
    }
    return true;
}

} // namespace

int main(int argc, const char **argv)
{
    Options opt;
    if (argc < 2) {
        usage(argv[0]);
        return 2;
    }
    if (!parse_options(argc, argv, &opt)) {
        usage(argv[0]);
        return 2;
    }

    FILE *file = nullptr;
    WaveInfo info;
    std::string error;
    bool opened;
    if (opt.pcm_channels) {
        opened = open_pcm(opt.filename, opt.pcm_channels, opt.pcm_bits, &file, &info, &error);
    } else {
        opened = open_wave(opt.filename, &file, &info, &error);
    }
    if (!opened) {
        fprintf(stderr, "%s: %s\n", opt.filename, error.c_str());
        if (file) {
            fclose(file);
        }
        return 2;
    }
    if (info.sample_rate != kSampleRate) {
        fprintf(stderr, "%s: sample rate %u Hz, only 48000 Hz is supported\n", opt.filename, info.sample_rate);
        fclose(file);
        return 2;
    }
    if (opt.weights.empty()) {
        opt.weights.resize(info.channels);
    } else if (opt.weights.size() != info.channels) {
        fprintf(stderr, "%zu weights given for %u channels\n", opt.weights.size(), info.channels);
        fclose(file);
        return 2;
    }

    std::vector<Channel> channels(info.channels);
    bool any_weight = false;
    for (size_t c = 0; c < channels.size(); c++) {
        static_cast<ChannelWeight &>(channels[c]) = opt.weights[c];
        any_weight = any_weight || opt.weights[c].weight > 0;
    }
    if (!any_weight) {
        fprintf(stderr, "%s: all channel weights are 0\n", opt.filename);
        fclose(file);
        return 2;
    }

    const std::vector<std::vector<double>> tp_phases = true_peak_filter();
    double sample_peak = 0, true_peak = 0;
    size_t frames_total = 0;
    std::vector<double> chunk_loudness; // weighted mean square per complete 100 ms chunk
    SlidingMaximum momentary(kMomentaChunks * kChunkFrames / kStepFrames);
    SlidingMaximum short_term(kShortTermChunks * kChunkFrames / kStepFrames);
    double step_sum = 0; // weighted sum of squares of the current 10 ms
    std::vector<float> buffer;
    uint64_t data_bytes = info.data_bytes;

    while (true) {
        size_t frames = read_frames(file, info, &data_bytes, kChunkFrames, &buffer);
        for (size_t f = 0; f < frames; f++) {
            for (size_t c = 0; c < channels.size(); c++) {
                Channel &ch = channels[c];
                if (!ch.in_mix) {
                    continue; // not part of the programme mix: no loudness and no peak
                }
                double x = static_cast<double>(buffer[f * channels.size() + c]);
                if (!std::isfinite(x)) {
                    fprintf(stderr, "%s: non-finite sample at frame %zu\n", opt.filename, frames_total + f);
                    exit(2);
                }
                sample_peak = std::max(sample_peak, fabs(x));
                double y = ch.highpass.process(ch.shelf.process(x));
                ch.chunk_sum_squares += y * y;
                step_sum += ch.weight * y * y;
                true_peak = std::max(true_peak, true_peak_update(&ch, x, tp_phases));
            }
            if ((f + 1) % kStepFrames == 0) {
                momentary.add(step_sum / (double)kStepFrames);
                short_term.add(step_sum / (double)kStepFrames);
                step_sum = 0;
            }
        }
        frames_total += frames;
        if (frames == kChunkFrames) {
            double loudness = 0;
            for (const Channel &ch : channels) {
                loudness += ch.weight * ch.chunk_sum_squares / (double)kChunkFrames;
            }
            chunk_loudness.push_back(loudness);
            for (Channel &ch : channels) {
                ch.chunk_sum_squares = 0;
            }
        }
        if (frames < kChunkFrames) {
            break;
        }
    }
    const bool read_failed = ferror(file) != 0;
    fclose(file);
    if (read_failed) {
        fprintf(stderr, "%s: read error\n", opt.filename);
        return 2;
    }

    // the interpolator needs the last samples to pass through it
    for (Channel &ch : channels) {
        if (!ch.in_mix) {
            continue;
        }
        for (size_t k = 0; k < kTpTapsPerPhase; k++) {
            true_peak = std::max(true_peak, true_peak_update(&ch, 0.0, tp_phases));
        }
    }
    true_peak = std::max(true_peak, sample_peak);

    double integrated = integrated_lufs(chunk_loudness);
    double lra = loudness_range(chunk_loudness);

    printf("file: %s\n", opt.filename);
    printf("channels: %u\n", info.channels);
    printf("duration_seconds: %.3f\n", (double)frames_total / kSampleRate);
    print_lufs("integrated_lufs", integrated);
    print_lufs("max_momentary_lufs", momentary.lufs());
    print_lufs("max_short_term_lufs", short_term.lufs());
    printf("loudness_range_lu: %.1f\n", lra);
    printf("true_peak_dbtp: %.1f\n", to_db(true_peak));
    printf("sample_peak_dbfs: %.1f\n", to_db(sample_peak));

    int ret = 0;
    if (opt.have_target) {
        bool ok = std::isfinite(integrated) && fabs(integrated - opt.target) <= opt.tolerance + 1e-9;
        printf("loudness_target: %s (%.1f +/- %.1f LU)\n", ok ? "pass" : "fail", opt.target, opt.tolerance);
        if (!ok) {
            ret = 1;
        }
    }
    if (opt.have_max_tp) {
        bool ok = to_db(true_peak) <= opt.max_tp + 1e-9;
        printf("true_peak_limit: %s (%.1f dBTP)\n", ok ? "pass" : "fail", opt.max_tp);
        if (!ok) {
            ret = 1;
        }
    }
    return ret;
}
