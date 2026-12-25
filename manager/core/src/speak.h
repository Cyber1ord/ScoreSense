// The two people at the microphone: takes recorded pieces, opens them, and sets them one behind the other to one sound.
// A piece: 4 bytes how many samples (24,000 a second), then packets of 60 ms, each with its length in front (one byte; 255 = the next byte is added).
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
extern "C" {
#include "opus.h"
}
namespace pm {
class Mouth {
	OpusDecoder *d = nullptr;

public:
	static constexpr int RATE = 24000, PACK = 1440;
	int early = 0; // so many samples come before the first sound
	Mouth() {
		int e = 0;
		d = opus_decoder_create(RATE, 1, &e);
	}
	~Mouth() {
		if (d) opus_decoder_destroy(d);
	}
	Mouth(const Mouth &) = delete;
	std::vector<float> open(const uint8_t *p, size_t n) {
		std::vector<float> o;
		if (!d || n < 4) return o;
		const size_t len = size_t(p[0]) | size_t(p[1]) << 8 | size_t(p[2]) << 16 | size_t(p[3]) << 24;
		if (len > size_t(RATE) * 30) return o;
		opus_decoder_ctl(d, OPUS_RESET_STATE);
		o.reserve(len + size_t(early) + PACK);
		float b[PACK * 2];
		for (size_t i = 4; i < n && o.size() < len + size_t(early);) {
			size_t l = p[i++];
			if (l == 255 && i < n) l += p[i++];
			if (i + l > n) break;
			const int k = opus_decode_float(d, p + i, int32_t(l), b, PACK * 2, 0);
			i += l;
			if (k <= 0) break;
			o.insert(o.end(), b, b + k);
		}
		if (o.size() > size_t(early)) o.erase(o.begin(), o.begin() + early);
		o.resize(std::min(o.size(), len));
		return o;
	}
	// higher and quicker, or lower and slower
	static std::vector<float> tune(const std::vector<float> &x, double k) {
		if (std::fabs(k - 1) < .003 || x.size() < 8) return x;
		std::vector<float> o(size_t(double(x.size()) / k));
		for (size_t i = 0; i < o.size(); i++) {
			const double t = double(i) * k;
			const size_t j = size_t(t);
			const float f = float(t - double(j)), a = j ? x[j - 1] : 0, b = j < x.size() ? x[j] : 0, c = j + 1 < x.size() ? x[j + 1] : 0, e = j + 2 < x.size() ? x[j + 2] : 0;
			o[i] = b + .5f * f * (c - a + f * (2 * a - 5 * b + 4 * c - e + f * (3 * (b - c) + e - a)));
		}
		return o;
	}
};
} // namespace pm
