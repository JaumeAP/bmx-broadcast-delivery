/*
 * Copyright (C) 2026, Jaume Puig. All rights reserved.
 *
 * No licence is granted. Without the prior written permission of the copyright
 * holder, no one may use, copy, modify, merge, publish, distribute, sublicense
 * or sell this file or any part of it.
 */

/*
 * bmxloudness: programme loudness of a 48 kHz PCM WAVE file, for the optional EBU layer
 * (EBU R 128). Measures, per ITU-R BS.1770-4 and EBU Tech 3341 / 3342:
 *   - integrated loudness (LUFS): K-weighting, 400 ms blocks with 75 % overlap,
 *     absolute gate -70 LUFS, relative gate -10 LU
 *   - loudness range (LU): 3 s short-term windows every 100 ms, absolute gate -70 LUFS,
 *     relative gate -20 LU, 10th to 95th percentile
 *   - maximum true peak (dBTP): 4x oversampling with a windowed-sinc interpolator
 *     (BS.1770-4 Annex 2 allows any interpolator that meets its accuracy)
 *   - maximum sample peak (dBFS)
 *
 * The input is a RIFF WAVE file with 16, 24 or 32 bit integer or 32 bit float PCM at 48 kHz,
 * e.g. written by raw2bmx -t wave or mxf2raw.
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

namespace
{

const double kPi = 3.14159265358979323846;
const double kAbsoluteGate = -70.0;
const double kTpPhases = 4;
const int kTpTapsPerPhase = 32;

struct WaveData
{
    uint32_t sample_rate = 0;
    uint16_t channels = 0;
    uint16_t bits = 0;
    uint16_t format = 0;        // 1 PCM, 3 IEEE float
    std::vector<float> samples; // interleaved, -1.0..1.0
};

uint32_t le32(const unsigned char *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

uint16_t le16(const unsigned char *p)
{
    return (uint16_t)(p[0] | (p[1] << 8));
}

bool read_wave(const char *filename, WaveData *wave, std::string *error)
{
    FILE *file = fopen(filename, "rb");
    if (!file) {
        *error = "failed to open file";
        return false;
    }
    unsigned char header[12];
    if (fread(header, 1, 12, file) != 12 || memcmp(header, "RIFF", 4) != 0 || memcmp(header + 8, "WAVE", 4) != 0) {
        fclose(file);
        *error = "not a RIFF WAVE file";
        return false;
    }
    bool have_fmt = false;
    bool have_data = false;
    unsigned char chunk[8];
    while (!have_data && fread(chunk, 1, 8, file) == 8) {
        uint32_t size = le32(chunk + 4);
        if (memcmp(chunk, "fmt ", 4) == 0) {
            std::vector<unsigned char> fmt(size);
            if (size < 16 || fread(fmt.data(), 1, size, file) != size) {
                break;
            }
            wave->format = le16(&fmt[0]);
            wave->channels = le16(&fmt[2]);
            wave->sample_rate = le32(&fmt[4]);
            wave->bits = le16(&fmt[14]);
            if (wave->format == 0xFFFE && size >= 26) { // WAVE_FORMAT_EXTENSIBLE: sub format GUID
                wave->format = le16(&fmt[24]);
            }
            have_fmt = true;
            if (size & 1) {
                fseek(file, 1, SEEK_CUR);
            }
        } else if (memcmp(chunk, "data", 4) == 0) {
            if (!have_fmt) {
                break;
            }
            uint32_t bytes_per_sample = wave->bits / 8;
            bool ok_format = (wave->format == 1 && (wave->bits == 16 || wave->bits == 24 || wave->bits == 32)) ||
                             (wave->format == 3 && wave->bits == 32);
            if (!ok_format || wave->channels == 0) {
                fclose(file);
                *error = "unsupported sample format";
                return false;
            }
            // a data size beyond the end of the file is limited to the bytes that are there
            long data_start = ftell(file);
            if (data_start >= 0 && fseek(file, 0, SEEK_END) == 0) {
                long file_end = ftell(file);
                if (file_end >= data_start && (unsigned long)(file_end - data_start) < size) {
                    size = (uint32_t)(file_end - data_start);
                }
                fseek(file, data_start, SEEK_SET);
            }
            std::vector<unsigned char> data(size);
            size_t got = fread(data.data(), 1, size, file); // a file cut short is measured up to its end
            size_t count = got / bytes_per_sample;
            count -= count % wave->channels;
            wave->samples.resize(count);
            for (size_t i = 0; i < count; i++) {
                const unsigned char *p = &data[i * bytes_per_sample];
                if (wave->format == 3) {
                    uint32_t u = le32(p);
                    float f;
                    memcpy(&f, &u, sizeof(f));
                    wave->samples[i] = f;
                } else if (wave->bits == 16) {
                    wave->samples[i] = (float)((int16_t)le16(p) / 32768.0);
                } else if (wave->bits == 24) {
                    int32_t v = (int32_t)(((uint32_t)p[0] << 8) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 24)) >> 8;
                    wave->samples[i] = (float)(v / 8388608.0);
                } else {
                    wave->samples[i] = (float)((int32_t)le32(p) / 2147483648.0);
                }
            }
            have_data = true;
        } else {
            fseek(file, (long)(size + (size & 1)), SEEK_CUR);
        }
    }
    fclose(file);
    if (!have_data) {
        *error = "no fmt or data chunk";
        return false;
    }
    return true;
}

// ITU-R BS.1770-4 Table 1 and Table 2: K-weighting filter coefficients at 48 kHz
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

double to_lufs(double mean_square)
{
    return -0.691 + 10.0 * log10(mean_square);
}

// Mean square power, weighted over the channels, of each block of block_len samples starting every step samples
std::vector<double> block_powers(const std::vector<std::vector<double>> &squared, const std::vector<double> &weights,
                                 size_t block_len, size_t step)
{
    std::vector<double> powers;
    size_t frames = squared.empty() ? 0 : squared[0].size();
    if (frames < block_len) {
        return powers;
    }
    // prefix sums per channel
    std::vector<std::vector<double>> prefix(squared.size());
    for (size_t c = 0; c < squared.size(); c++) {
        prefix[c].resize(frames + 1, 0.0);
        for (size_t i = 0; i < frames; i++) {
            prefix[c][i + 1] = prefix[c][i] + squared[c][i];
        }
    }
    for (size_t start = 0; start + block_len <= frames; start += step) {
        double sum = 0;
        for (size_t c = 0; c < squared.size(); c++) {
            sum += weights[c] * (prefix[c][start + block_len] - prefix[c][start]) / (double)block_len;
        }
        powers.push_back(sum);
    }
    return powers;
}

double gated_mean_lufs(const std::vector<double> &powers, double relative_gate)
{
    double sum = 0;
    size_t n = 0;
    for (double p : powers) {
        if (p > 0 && to_lufs(p) > kAbsoluteGate) {
            sum += p;
            n++;
        }
    }
    if (n == 0) {
        return -HUGE_VAL;
    }
    double threshold = to_lufs(sum / (double)n) + relative_gate;
    sum = 0;
    n = 0;
    for (double p : powers) {
        if (p > 0 && to_lufs(p) > kAbsoluteGate && to_lufs(p) > threshold) {
            sum += p;
            n++;
        }
    }
    return n ? to_lufs(sum / (double)n) : -HUGE_VAL;
}

double loudness_range(const std::vector<double> &short_term_powers)
{
    std::vector<double> levels;
    for (double p : short_term_powers) {
        if (p > 0 && to_lufs(p) > kAbsoluteGate) {
            levels.push_back(to_lufs(p));
        }
    }
    if (levels.empty()) {
        return 0.0;
    }
    double sum = 0;
    for (double l : levels) {
        sum += pow(10.0, (l + 0.691) / 10.0);
    }
    double threshold = to_lufs(sum / (double)levels.size()) - 20.0;
    std::vector<double> gated;
    for (double l : levels) {
        if (l > threshold) {
            gated.push_back(l);
        }
    }
    if (gated.empty()) {
        return 0.0;
    }
    std::sort(gated.begin(), gated.end());
    size_t n = gated.size();
    double low = gated[(size_t)lround(0.10 * (double)(n - 1))];
    double high = gated[(size_t)lround(0.95 * (double)(n - 1))];
    return high - low;
}

// Kaiser-windowed sinc interpolator, kTpPhases phases of kTpTapsPerPhase taps
std::vector<std::vector<double>> true_peak_filter()
{
    const int total = (int)kTpPhases * kTpTapsPerPhase;
    const double beta = 8.0;
    auto bessel_i0 = [](double x) {
        double sum = 1, term = 1;
        for (int k = 1; k < 50; k++) {
            term *= (x / (2.0 * k)) * (x / (2.0 * k));
            sum += term;
        }
        return sum;
    };
    std::vector<std::vector<double>> phases((size_t)kTpPhases, std::vector<double>((size_t)kTpTapsPerPhase));
    double center = (total - 1) / 2.0;
    for (int n = 0; n < total; n++) {
        double t = (n - center) / kTpPhases;
        double sinc = (t == 0) ? 1.0 : sin(kPi * t) / (kPi * t);
        double r = (n - center) / center;
        double window = bessel_i0(beta * sqrt(std::max(0.0, 1.0 - r * r))) / bessel_i0(beta);
        phases[(size_t)(n % (int)kTpPhases)][(size_t)(n / (int)kTpPhases)] = sinc * window;
    }
    return phases;
}

double to_db(double v)
{
    return v > 0 ? 20.0 * log10(v) : -HUGE_VAL;
}

void usage(const char *cmd)
{
    fprintf(
        stderr,
        "Usage: %s [options] <file.wav>\n"
        "Measures EBU R 128 programme loudness of a 48 kHz PCM WAVE file.\n"
        "Options:\n"
        "  --weights <w1,w2,...>  Channel weights (BS.1770-4 Table 3): 1.0 for L, R, C; 1.41 for Ls, Rs; 0 for LFE and "
        "channels outside the mix.\n"
        "                         Default 1.0 for every channel\n"
        "  --target <LUFS>        Integrated loudness target, e.g. -23\n"
        "  --tolerance <LU>       Allowed deviation from the target. Default 1.0 (EBU R 128: +/-1 LU for live, +/-0.5 "
        "LU otherwise)\n"
        "  --max-tp <dBTP>        Maximum permitted true peak, e.g. -1\n",
        cmd);
}

} // namespace

int main(int argc, const char **argv)
{
    std::vector<double> weights;
    bool have_target = false, have_max_tp = false;
    double target = 0, tolerance = 1.0, max_tp = 0;
    const char *filename = nullptr;
    for (int i = 1; i < argc; i++) {
        std::string arg = argv[i];
        bool has_value = i + 1 < argc;
        if (arg == "-h" || arg == "--help") {
            usage(argv[0]);
            return 0;
        } else if (arg == "--weights" && has_value) {
            std::string list = argv[++i];
            size_t pos = 0;
            while (pos <= list.size()) {
                size_t comma = list.find(',', pos);
                std::string item = list.substr(pos, comma == std::string::npos ? std::string::npos : comma - pos);
                char *end;
                double w = strtod(item.c_str(), &end);
                if (item.empty() || *end || w < 0) {
                    fprintf(stderr, "Invalid --weights value '%s'\n", argv[i]);
                    return 2;
                }
                weights.push_back(w);
                if (comma == std::string::npos) {
                    break;
                }
                pos = comma + 1;
            }
        } else if ((arg == "--target" || arg == "--tolerance" || arg == "--max-tp") && has_value) {
            char *end;
            double v = strtod(argv[++i], &end);
            if (*end || !std::isfinite(v) || (arg == "--tolerance" && v < 0)) {
                fprintf(stderr, "Invalid %s value '%s'\n", arg.c_str(), argv[i]);
                return 2;
            }
            if (arg == "--target") {
                target = v;
                have_target = true;
            } else if (arg == "--tolerance") {
                tolerance = v;
            } else {
                max_tp = v;
                have_max_tp = true;
            }
        } else if (arg[0] != '-' && !filename) {
            filename = argv[i];
        } else {
            usage(argv[0]);
            return 2;
        }
    }
    if (!filename) {
        usage(argv[0]);
        return 2;
    }

    WaveData wave;
    std::string error;
    if (!read_wave(filename, &wave, &error)) {
        fprintf(stderr, "%s: %s\n", filename, error.c_str());
        return 2;
    }
    if (wave.sample_rate != 48000) {
        fprintf(stderr, "%s: sample rate %u Hz, only 48000 Hz is supported\n", filename, wave.sample_rate);
        return 2;
    }
    if (weights.empty()) {
        weights.assign(wave.channels, 1.0);
    } else if (weights.size() != wave.channels) {
        fprintf(stderr, "%zu weights given for %u channels\n", weights.size(), wave.channels);
        return 2;
    }

    size_t frames = wave.samples.size() / wave.channels;
    std::vector<std::vector<double>> squared(wave.channels, std::vector<double>(frames));
    std::vector<std::vector<double>> tp_phases = true_peak_filter();
    double sample_peak = 0, true_peak = 0;
    for (size_t c = 0; c < wave.channels; c++) {
        if (weights[c] == 0.0) {
            continue; // not part of the programme mix: no loudness and no peak
        }
        Biquad shelf = shelf_filter();
        Biquad highpass = highpass_filter();
        std::vector<double> history((size_t)kTpTapsPerPhase, 0.0);
        size_t hpos = 0;
        for (size_t i = 0; i < frames + (size_t)kTpTapsPerPhase; i++) {
            double x = i < frames ? static_cast<double>(wave.samples[i * wave.channels + c]) : 0.0;
            if (i < frames) {
                double y = highpass.process(shelf.process(x));
                squared[c][i] = y * y;
                sample_peak = std::max(sample_peak, fabs(x));
            }
            history[hpos] = x;
            hpos = (hpos + 1) % history.size();
            for (const std::vector<double> &phase : tp_phases) {
                double sum = 0;
                for (size_t k = 0; k < phase.size(); k++) {
                    sum += phase[k] * history[(hpos + history.size() - 1 - k) % history.size()];
                }
                true_peak = std::max(true_peak, fabs(sum));
            }
        }
    }
    true_peak = std::max(true_peak, sample_peak);

    double integrated = gated_mean_lufs(block_powers(squared, weights, 19200, 4800), -10.0);
    double lra = loudness_range(block_powers(squared, weights, 144000, 4800));

    printf("file: %s\n", filename);
    printf("channels: %u\n", wave.channels);
    printf("duration_seconds: %.3f\n", (double)frames / 48000.0);
    if (std::isfinite(integrated)) {
        printf("integrated_lufs: %.1f\n", integrated);
    } else {
        printf("integrated_lufs: -inf\n");
    }
    printf("loudness_range_lu: %.1f\n", lra);
    printf("true_peak_dbtp: %.1f\n", to_db(true_peak));
    printf("sample_peak_dbfs: %.1f\n", to_db(sample_peak));

    int ret = 0;
    if (have_target) {
        bool ok = std::isfinite(integrated) && fabs(integrated - target) <= tolerance + 1e-9;
        printf("loudness_target: %s (%.1f +/- %.1f LU)\n", ok ? "pass" : "fail", target, tolerance);
        if (!ok) {
            ret = 1;
        }
    }
    if (have_max_tp) {
        bool ok = to_db(true_peak) <= max_tp + 1e-9;
        printf("true_peak_limit: %s (%.1f dBTP)\n", ok ? "pass" : "fail", max_tp);
        if (!ok) {
            ret = 1;
        }
    }
    return ret;
}
