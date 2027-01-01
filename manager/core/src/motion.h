// Movement: every player looks for the recorded moment that fits where he is going, and flows from one to the next.
// The same as scoresense/sim/motion.js, word for word in C++. Numbers are worked out in double and kept in float, as there.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace pm {

constexpr int NB = 22, FPS = 30, NF = 27, HB = 8;
constexpr double PI = 3.14159265358979323846;
inline const int PAR[NB] = {-1, 0, 1, 2, 3, 4, 3, 6, 7, 8, 3, 10, 11, 12, 0, 14, 15, 16, 0, 18, 19, 20};
inline const int SWAP[NB] = {0, 1, 2, 3, 4, 5, 10, 11, 12, 13, 6, 7, 8, 9, 18, 19, 20, 21, 14, 15, 16, 17};

struct Dice {
	uint32_t a = 1;
	double operator()() {
		a += 0x6D2B79F5u;
		uint32_t t = (a ^ (a >> 15)) * (1u | a);
		t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
		return (t ^ (t >> 14)) / 4294967296.0;
	}
};

inline double neg(double x) { return 1 / (1 + x + .48 * x * x + .235 * x * x * x); }
inline double damp(double h) { return 2.77258872 / (h + 1e-5); }
inline double wrap(double a) {
	while (a > PI) a -= 2 * PI;
	while (a < -PI) a += 2 * PI;
	return a;
}
inline double cl(double v, double a, double b) { return v < a ? a : v > b ? b : v; }
inline double sgn(double v) { return v > 0 ? 1 : v < 0 ? -1 : 0; }

// ---- turns (w, x, y, z) and vectors
inline void qm(float *o, const float *a, const float *b) {
	const double aw = a[0], ax = a[1], ay = a[2], az = a[3], bw = b[0], bx = b[1], by = b[2], bz = b[3];
	o[0] = float(aw * bw - ax * bx - ay * by - az * bz);
	o[1] = float(aw * bx + ax * bw + ay * bz - az * by);
	o[2] = float(aw * by - ax * bz + ay * bw + az * bx);
	o[3] = float(aw * bz + ax * by - ay * bx + az * bw);
}
inline void qc(float *o, const float *a, const float *b) { // inverse(a) * b
	const double aw = a[0], ax = -double(a[1]), ay = -double(a[2]), az = -double(a[3]), bw = b[0], bx = b[1], by = b[2], bz = b[3];
	o[0] = float(aw * bw - ax * bx - ay * by - az * bz);
	o[1] = float(aw * bx + ax * bw + ay * bz - az * by);
	o[2] = float(aw * by - ax * bz + ay * bw + az * bx);
	o[3] = float(aw * bz + ax * by - ay * bx + az * bw);
}
inline void qv(float *o, const float *q, double x, double y, double z) {
	const double w = q[0], a = q[1], b = q[2], c = q[3], tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
	o[0] = float(x + w * tx + b * tz - c * ty);
	o[1] = float(y + w * ty + c * tx - a * tz);
	o[2] = float(z + w * tz + a * ty - b * tx);
}
inline void qn(float *q) {
	const double a = q[0], b = q[1], c = q[2], d = q[3], l = 1 / std::sqrt(a * a + b * b + c * c + d * d);
	q[0] = float(a * l);
	q[1] = float(b * l);
	q[2] = float(c * l);
	q[3] = float(d * l);
}
inline double qdot(const float *a, const float *b) { return double(a[0]) * b[0] + double(a[1]) * b[1] + double(a[2]) * b[2] + double(a[3]) * b[3]; }
inline void logq(float *o, const float *q) {
	const double s = q[0] < 0 ? -1 : 1, x = q[1], y = q[2], z = q[3], l = std::sqrt(x * x + y * y + z * z);
	if (l < 1e-6) {
		o[0] = o[1] = o[2] = 0;
		return;
	}
	const double a = 2 * std::atan2(l, s * q[0]) * s / l;
	o[0] = float(x * a);
	o[1] = float(y * a);
	o[2] = float(z * a);
}
inline void expq(float *q, double x, double y, double z) {
	const double a = std::sqrt(x * x + y * y + z * z);
	if (a < 1e-6) {
		q[0] = 1;
		q[1] = float(x / 2);
		q[2] = float(y / 2);
		q[3] = float(z / 2);
		return;
	}
	const double s = std::sin(a / 2) / a;
	q[0] = float(std::cos(a / 2));
	q[1] = float(x * s);
	q[2] = float(y * s);
	q[3] = float(z * s);
}

struct Clip {
	std::string n, k; // name and kind: run, go, kick, head, dive, slide, fall, mood
	int a = 0, l = 0, hit = -1, foot = 0;
	double dir = 0, ball[2] = {0, 0};
	double v = 0, T = 0, s = 0; // run: speed, seconds of a double step, metres a foot stands. kick: speed, 0 pass 1 drive 2 from standing. head: speed, 0, how high the ball is
	int end() const { return a + l; }
};

// ---- every recorded movement, one after the other
struct Moves {
	int n = 0;
	std::vector<Clip> list;
	std::vector<float> q, h, r, F, lo, hi;
	std::vector<uint8_t> con, ok, bc, bg;
	std::vector<int16_t> clip;
	std::vector<int32_t> bs;
	float off[NB * 3] = {}, bind[NB][3] = {}, mean[NF] = {}, w[NF] = {};
	std::vector<const Clip *> kick, dive, slide, head; // dive = every save of the keeper: ball = where he meets it (from his hips), v = metres to his left, s = how high, T = 1 if he stays on his feet
	const Clip *rise[2] = {nullptr, nullptr}, *hop = nullptr; // up from the grass, with empty hands and with the ball
	std::vector<std::vector<const Clip *>> run; // for every way of running the double steps from a jog to a sprint

	const Clip *find(const char *name) const {
		for (const Clip &c : list)
			if (c.n == name) return &c;
		return nullptr;
	}

	// in some recordings a foot flips over and back within a few pictures. There it is led from the last good picture to the next good one;
	// and the ground speed of the steps is freed from its tremble
	void mend() {
		auto turn = [](const float *u, const float *v) { return 2 * std::acos(std::min(1.0, std::fabs(qdot(u, v)))); };
		for (const Clip &c : list) {
			const bool ring = c.k == "run";
			if (!ring && c.k != "go") continue;
			for (const int b : {15, 16, 17, 19, 20, 21}) {
				auto at = [&](int i) { return &q[size_t(c.a + (i % c.l + c.l) % c.l) * 88 + b * 4]; };
				for (int i = 1; i < (ring ? c.l + 1 : c.l - 1); i++) {
					if (turn(at(i - 1), at(i)) < .40) continue;
					for (int j = i + 1; j < i + 13 && (ring || j < c.l); j++) {
						if (turn(at(j - 1), at(j)) < .40 || turn(at(i - 1), at(j)) > .16 * (j - i + 1) + .15) continue;
						float A[4], Z[4];
						std::memcpy(A, at(i - 1), 16);
						std::memcpy(Z, at(j), 16);
						const double m = qdot(A, Z) < 0 ? -1 : 1;
						for (int k = i; k < j; k++) {
							const double u = double(k - i + 1) / (j - i + 1);
							float *o = at(k);
							for (int e = 0; e < 4; e++) o[e] = float(A[e] * (1 - u) + Z[e] * m * u);
							qn(o);
						}
						i = j;
						break;
					}
				}
			}
			if (ring || c.l < 8) continue;
			static constexpr double K[4] = {4, 3, 2, 1};
			for (int e = 0; e < 2; e++) {
				std::vector<float> o(size_t(c.l));
				for (int i = 0; i < c.l; i++) {
					double sum = 0, w_ = 0;
					for (int j = -3; j <= 3; j++) {
						if (i + j < 0 || i + j >= c.l) continue;
						sum += K[std::abs(j)] * r[size_t(c.a + i + j) * 3 + e];
						w_ += K[std::abs(j)];
					}
					o[size_t(i)] = float(sum / w_);
				}
				for (int i = 0; i < c.l; i++) r[size_t(c.a + i) * 3 + e] = o[size_t(i)];
			}
		}
	}
	bool load(const uint8_t *d, size_t len) {
		const uint8_t *p = d;
		auto i32 = [&] { int32_t v; std::memcpy(&v, p, 4); p += 4; return v; };
		auto f32 = [&] { float v; std::memcpy(&v, p, 4); p += 4; return v; };
		if (len < 12 || i32() != 0x324d4d50) return false; // "PMM2"
		n = i32();
		const int nc = i32();
		for (auto &b : bind)
			for (float &v : b) v = f32();
		list.clear();
		for (int i = 0; i < nc; i++) {
			char s[33] = {}, k[9] = {};
			std::memcpy(s, p, 32);
			p += 32;
			std::memcpy(k, p, 8);
			p += 8;
			Clip c;
			c.n = s;
			c.k = k;
			c.a = i32();
			c.l = i32();
			c.hit = i32();
			double v[6];
			std::memcpy(v, p, 48);
			p += 48;
			c.dir = v[0];
			c.ball[0] = v[1];
			c.ball[1] = v[2];
			c.v = v[3];
			c.T = v[4];
			c.s = v[5];
			list.push_back(c);
		}
		constexpr int W = 67;
		std::vector<int16_t> sq(size_t(n) * W), sh(size_t(n) * 3), sr(size_t(n) * 3);
		auto take = [&](void *to, size_t bytes) { std::memcpy(to, p, bytes); p += bytes; };
		take(sq.data(), sq.size() * 2);
		take(sh.data(), sh.size() * 2);
		take(sr.data(), sr.size() * 2);
		con.resize(n);
		take(con.data(), n);
		if (size_t(p - d) > len) return false;
		q.resize(size_t(n) * 88);
		h.resize(size_t(n) * 3);
		r.resize(size_t(n) * 3);
		for (int i = 0; i < n; i++) {
			for (int k = 0; k < 4; k++) q[i * 88 + k] = float(sq[i * W + k] / 32767.0);
			qn(&q[i * 88]);
			for (int b = 1; b < NB; b++) {
				const int o = i * W + 4 + (b - 1) * 3, t = i * 88 + b * 4;
				const double x = sq[o] / 32767.0, y = sq[o + 1] / 32767.0, z = sq[o + 2] / 32767.0;
				q[t] = float(std::sqrt(std::max(0.0, 1 - x * x - y * y - z * z)));
				q[t + 1] = float(x);
				q[t + 2] = float(y);
				q[t + 3] = float(z);
			}
			for (int k = 0; k < 3; k++) {
				h[i * 3 + k] = float(sh[i * 3 + k] / 16000.0);
				r[i * 3 + k] = float(sr[i * 3 + k] / (k < 2 ? 3000.0 : 1500.0));
			}
		}
		for (int b = 1; b < NB; b++)
			for (int k = 0; k < 3; k++) off[b * 3 + k] = float(double(bind[b][k]) - double(bind[PAR[b]][k]));
		clip.assign(n, 0);
		for (size_t i = 0; i < list.size(); i++) {
			std::fill(clip.begin() + list[i].a, clip.begin() + list[i].end(), int16_t(i));
			if (list[i].k == "kick") kick.push_back(&list[i]);
			if (list[i].k == "dive") dive.push_back(&list[i]);
			if (list[i].k == "slide") slide.push_back(&list[i]);
			if (list[i].k == "rise") rise[list[i].n == "rise_ball"] = &list[i];
			if (list[i].k == "hop") hop = &list[i];
			if (list[i].k == "head") head.push_back(&list[i]);
			if (list[i].k == "run") {
				const size_t w_ = size_t(list[i].n[4] - '0');
				if (run.size() <= w_) run.resize(w_ + 1);
				run[w_].push_back(&list[i]);
			}
		}
		mend();
		features();
		for (Clip &e : list)
			if (e.k == "kick") {
				double f[4];
				toes(e.a + e.hit, f);
				const double d0 = std::hypot(f[0] - e.ball[0], f[1] - e.ball[1]), d1 = std::hypot(f[2] - e.ball[0], f[3] - e.ball[1]);
				e.foot = d0 < d1 ? 1 : 0;
			}
		return true;
	}

private:
	void toes(int i, double *o) const {
		int w_ = 0;
		for (int s : {14, 18}) {
			float Q[24], P[3];
			double x = h[i * 3], z = h[i * 3 + 2];
			std::memcpy(Q, &q[i * 88], 16);
			int c = 0;
			for (int b = s; b < s + 4; b++) {
				qv(P, Q + c, off[b * 3], off[b * 3 + 1], off[b * 3 + 2]);
				x += P[0];
				z += P[2];
				qm(Q + c + 4, Q + c, &q[i * 88 + b * 4]);
				c += 4;
			}
			o[w_++] = x;
			o[w_++] = z;
		}
	}
	void feet(int i, float *o) const {
		int w_ = 0;
		for (int s : {14, 18}) {
			float Q[20], P[3];
			double x = h[i * 3], y = h[i * 3 + 1], z = h[i * 3 + 2];
			std::memcpy(Q, &q[i * 88], 16);
			int c = 0;
			for (int b = s; b < s + 3; b++) {
				qv(P, Q + c, off[b * 3], off[b * 3 + 1], off[b * 3 + 2]);
				x += P[0];
				y += P[1];
				z += P[2];
				qm(Q + c + 4, Q + c, &q[i * 88 + b * 4]);
				c += 4;
			}
			o[w_++] = float(x);
			o[w_++] = float(y);
			o[w_++] = float(z);
		}
	}
	// what the search compares: feet and hips now, and the path and facing for the next second
	void features() {
		constexpr int T3[3] = {10, 20, 30};
		F.assign(size_t(n) * 2 * NF, 0);
		std::vector<float> f(size_t(n) * 6);
		for (int i = 0; i < n; i++) feet(i, &f[i * 6]);
		for (const Clip &e : list) {
			if (e.k != "go") continue;
			const int a = e.a, z = e.end();
			for (int i = a; i < z; i++) {
				const size_t o = size_t(i) * NF;
				const int p = std::max(a, i - 1), t = std::min(z - 1, i + 1);
				const double d = double(FPS) / (t - p);
				for (int k = 0; k < 6; k++) {
					F[o + k] = f[i * 6 + k];
					F[o + 6 + k] = float((double(f[t * 6 + k]) - double(f[p * 6 + k])) * d);
				}
				for (int s = 0; s < 2; s++) {
					const double x = f[i * 6 + s * 3], zz = f[i * 6 + s * 3 + 2], w_ = r[i * 3 + 2];
					F[o + 6 + s * 3] = float(double(F[o + 6 + s * 3]) + (double(r[i * 3]) + w_ * zz));
					F[o + 8 + s * 3] = float(double(F[o + 8 + s * 3]) + (double(r[i * 3 + 1]) - w_ * x));
				}
				F[o + 12] = float(double(r[i * 3]) + (double(h[t * 3]) - double(h[p * 3])) * d);
				F[o + 13] = float((double(h[t * 3 + 1]) - double(h[p * 3 + 1])) * d);
				F[o + 14] = float(double(r[i * 3 + 1]) + (double(h[t * 3 + 2]) - double(h[p * 3 + 2])) * d);
				double x = 0, y = 0, g = 0;
				int j = i, k = 0;
				for (int u = 1; u <= 30; u++) {
					const double c = std::cos(g), s = std::sin(g), l = j < z - 1 ? 1 : std::pow(.93, u);
					x += (r[j * 3] * c + r[j * 3 + 1] * s) / FPS;
					y += (-double(r[j * 3]) * s + r[j * 3 + 1] * c) / FPS;
					g += r[j * 3 + 2] * l / FPS;
					if (j < z - 1) j++;
					if (k < 3 && u == T3[k]) {
						F[o + 15 + k * 2] = float(x);
						F[o + 16 + k * 2] = float(y);
						F[o + 21 + k * 2] = float(std::sin(g));
						F[o + 22 + k * 2] = float(std::cos(g));
						k++;
					}
				}
			}
		}
		for (const Clip &e : list) {
			const bool ring = e.k == "run";
			if (!ring && e.k != "kick" && e.k != "head") continue;
			for (int i = e.a; i < e.end(); i++) {
				const size_t o = size_t(i) * NF;
				const int p = ring ? e.a + (i - e.a + e.l - 1) % e.l : std::max(e.a, i - 1), t = ring ? e.a + (i - e.a + 1) % e.l : std::min(e.end() - 1, i + 1);
				const double d = ring ? e.l / e.T / 2 : double(FPS) / (t - p);
				for (int k = 0; k < 6; k++) {
					F[o + k] = f[i * 6 + k];
					F[o + 6 + k] = float((double(f[t * 6 + k]) - double(f[p * 6 + k])) * d);
				}
				for (int s = 0; s < 2; s++) {
					F[o + 6 + s * 3] = float(double(F[o + 6 + s * 3]) + r[i * 3] + double(r[i * 3 + 2]) * f[i * 6 + s * 3 + 2]);
					F[o + 8 + s * 3] = float(double(F[o + 8 + s * 3]) + r[i * 3 + 1] - double(r[i * 3 + 2]) * f[i * 6 + s * 3]);
				}
				F[o + 12] = float(r[i * 3]);
				F[o + 13] = float((double(h[t * 3 + 1]) - double(h[p * 3 + 1])) * d);
				F[o + 14] = float(r[i * 3 + 1]);
			}
		}
		// the mirrored half: left and right change places
		for (int i = 0; i < n; i++) {
			const size_t a = size_t(i) * NF, b = size_t(n + i) * NF;
			for (int s = 0; s < 2; s++)
				for (int k = 0; k < 3; k++) {
					const float g = k == 0 ? -1.f : 1.f;
					F[b + s * 3 + k] = g * F[a + (1 - s) * 3 + k];
					F[b + 6 + s * 3 + k] = g * F[a + 6 + (1 - s) * 3 + k];
				}
			F[b + 12] = -F[a + 12];
			F[b + 13] = F[a + 13];
			F[b + 14] = F[a + 14];
			for (int k = 15; k < 27; k += 2) {
				F[b + k] = -F[a + k];
				F[b + k + 1] = F[a + k + 1];
			}
		}
		ok.assign(n, 0);
		int cnt = 0;
		for (const Clip &e : list)
			if (e.k == "go")
				for (int i = e.a; i < e.end() - HB; i++)
					if (!(con[i] & 4)) {
						ok[i] = 1;
						cnt++;
					}
		// even weights: each group is divided by its own spread
		const double G[7][3] = {{0, 3, .75}, {3, 6, .75}, {6, 9, 1}, {9, 12, 1}, {12, 15, 1}, {15, 21, 1.15}, {21, 27, 1.6}};
		for (const auto &g : G) {
			const int a = int(g[0]), b = int(g[1]);
			double sd = 0;
			for (int k = a; k < b; k++) {
				double m = 0, v = 0;
				for (int i = 0; i < n; i++)
					if (ok[i]) m += F[size_t(i) * NF + k];
				m /= cnt;
				for (int i = 0; i < n; i++)
					if (ok[i]) v += (F[size_t(i) * NF + k] - m) * (F[size_t(i) * NF + k] - m);
				mean[k] = float(m);
				sd += std::sqrt(v / cnt) / (b - a);
			}
			for (int k = a; k < b; k++) w[k] = float(g[2] / sd);
		}
		for (int k : {0, 3, 6, 9, 12, 15, 17, 19, 21, 23, 25}) mean[k] = 0;
		for (size_t i = 0; i < size_t(n) * 2; i++)
			for (int k = 0; k < NF; k++) F[i * NF + k] = float((double(F[i * NF + k]) - double(mean[k])) * double(w[k]));
		// boxes around every 16 moments, so most of them can be passed over at once
		for (int m = 0; m < 2; m++)
			for (const Clip &e : list)
				if (e.k == "go")
					for (int i = e.a; i < e.end() - HB;) {
						if (!ok[i]) {
							i++;
							continue;
						}
						int c = 1;
						while (c < 16 && i + c < e.end() - HB && ok[i + c]) c++;
						bs.push_back(m * n + i);
						bc.push_back(uint8_t(c));
						bg.push_back(con[i] & 8 ? 1 : 0);
						i += c;
					}
		lo.resize(bs.size() * 12);
		hi.resize(bs.size() * 12);
		for (size_t b = 0; b < bs.size(); b++)
			for (int k = 0; k < 12; k++) {
				float l = 1e9f, u = -1e9f;
				for (int i = bs[b]; i < bs[b] + bc[b]; i++) {
					const float v = F[size_t(i) * NF + 15 + k];
					l = std::min(l, v);
					u = std::max(u, v);
				}
				lo[b * 12 + k] = l;
				hi[b * 12 + k] = u;
			}
	}

public:
	std::pair<int, double> search(const float *Q, int best, double cost, bool low) const {
		for (size_t b = 0; b < bs.size(); b++) {
			if (!low && bg[b]) continue;
			double c = 0;
			const float *L = &lo[b * 12], *H = &hi[b * 12];
			for (int k = 0; k < 12; k++) {
				const double v = Q[15 + k], l = L[k], u = H[k], d = v < l ? l - v : v > u ? v - u : 0;
				c += d * d;
			}
			if (c >= cost) continue;
			const int s = bs[b], e = s + bc[b];
			for (int i = s; i < e; i++) {
				double x = 0;
				const float *f = &F[size_t(i) * NF];
				for (int k = 15; k < 27; k++) {
					const double d = double(Q[k]) - double(f[k]);
					x += d * d;
				}
				if (x >= cost) continue;
				for (int k = 0; k < 15; k++) {
					const double d = double(Q[k]) - double(f[k]);
					x += d * d;
				}
				if (x < cost) {
					cost = x;
					best = i;
				}
			}
		}
		return {best, cost};
	}

	// ---- how a footballer runs at this speed. The recorded men jog well, but at a sprint they lift their knees and swing their arms like joggers.
	// Every recorded double step is measured once; what is missing is added to it, so each man keeps his own way of running
	struct Form { double trunk = 0, knee = 0, fold = 0, arm = 1, mid[2] = {0, 0}; }; // radians to add; arm: times as far around its middle
	mutable std::vector<std::vector<Form>> form;
	static double want(const double (&t)[4], double v) { // wanted at 3, 4.6, 6.5 and 8.7 metres a second
		static constexpr double at[4] = {3, 4.6, 6.5, 8.7};
		int i = v < at[1] ? 0 : v < at[2] ? 1 : 2;
		return t[i] + (t[i + 1] - t[i]) * cl((v - at[i]) / (at[i + 1] - at[i]), 0, 1);
	}
	void limb(const float *Q, int top, int mid_, int low_, double &a, double &b) const { // angles of upper and lower part, forward = more, seen from the side
		float W[4], t[4], v3[3];
		int way[NB], n_ = 0;
		for (int j = mid_; j >= 0; j = PAR[j]) way[n_++] = j;
		std::memcpy(W, Q, 16);
		for (int k = n_ - 2; k >= 0; k--) {
			qm(t, W, Q + way[k] * 4);
			if (way[k] == mid_) { // W is still the upper part
				qv(v3, W, D_(mid_, 0), D_(mid_, 1), D_(mid_, 2));
				a = std::atan2(v3[2], -v3[1]);
				qv(v3, t, D_(low_, 0), D_(low_, 1), D_(low_, 2));
				b = std::atan2(v3[2], -v3[1]);
			}
			std::memcpy(W, t, 16);
		}
		(void)top;
	}
	double D_(int j, int c) const { return off[j * 3 + c]; }
	void measure() const {
		form.resize(run.size());
		for (size_t s = 0; s < run.size(); s++)
			for (const Clip *e : run[s]) {
				double tr = 0, up = -9, fold = -9, lo[2] = {9, 9}, hi[2] = {-9, -9};
				for (int i = e->a; i < e->end(); i++) {
					const float *Q = &q[size_t(i) * 88];
					float W[4], t[4], v3[3];
					double x = 0, y = 0;
					std::memcpy(W, Q, 16);
					for (int j = 1; j < 5; j++) {
						qv(v3, W, D_(j, 0), D_(j, 1), D_(j, 2));
						y += v3[1];
						x += v3[2];
						qm(t, W, Q + j * 4);
						std::memcpy(W, t, 16);
					}
					tr += std::atan2(x, y) / e->l;
					for (int sd = 0; sd < 2; sd++) {
						double a_, b_;
						limb(Q, 14 + sd * 4, 15 + sd * 4, 16 + sd * 4, a_, b_);
						up = std::max(up, a_);
						fold = std::max(fold, wrap(a_ - b_));
						limb(Q, 7 + sd * 4, 8 + sd * 4, 9 + sd * 4, a_, b_);
						lo[sd] = std::min(lo[sd], a_);
						hi[sd] = std::max(hi[sd], a_);
					}
				}
				static constexpr double G = PI / 180, TR[4] = {10, 13, 16, 17}, UP[4] = {38, 52, 69, 78}, FO[4] = {96, 114, 130, 136}, AR[4] = {58, 78, 98, 112};
				Form F;
				F.trunk = cl(.8 * (want(TR, e->v) * G - tr), -.04, .14);
				F.knee = cl(.85 * (want(UP, e->v) * G - up), -.05, .35);
				F.fold = cl(.8 * (want(FO, e->v) * G - fold), -.10, .35);
				F.arm = cl(1 + .8 * (want(AR, e->v) * G / std::max(.3, ((hi[0] - lo[0]) + (hi[1] - lo[1])) / 2) - 1), .85, 1.6);
				for (int sd = 0; sd < 2; sd++) F.mid[sd] = (lo[sd] + hi[sd]) / 2;
				form[s].push_back(F);
			}
	}
	static void about(float *Q, const float *W, int j, double a) { // turns part j, and all that hangs on it, by a around the line from hip to hip. W = the turn of the part before it
		const float r_[4] = {float(std::cos(a / 2)), float(std::sin(a / 2)), 0, 0};
		float t[4], u[4];
		qm(t, r_, W);
		qm(u, t, Q + j * 4);
		qc(Q + j * 4, W, u);
		qn(Q + j * 4);
	}
	void better(int style, size_t i, double u, double v, double ph, float *Q, float *H) const {
		if (form.empty()) measure();
		const Form &A = form[style][i], &B = form[style][i + 1];
		auto mix = [&](double a, double b) { return a + (b - a) * u; };
		const double much = cl((v - 1.8) / 1.0, 0, 1), lean_ = mix(A.trunk, B.trunk) * much, kn = mix(A.knee, B.knee) * much, fo = mix(A.fold, B.fold) * much, ar = 1 + (mix(A.arm, B.arm) - 1) * much;
		auto hump = [](double x, double at, double wide) { // 1 at `at`, 0 further away than `wide`, around the double step
			double d = x - at;
			d -= std::round(d);
			d = std::fabs(d) / wide;
			return d < 1 ? .5 + .5 * std::cos(PI * d) : 0;
		};
		float W[4], t[4];
		// the legs first: they hang on the hips, which stay as they are
		for (int sd = 0; sd < 2; sd++) {
			const double x = ph + (sd ? .5 : 0);
			const int st = 14 + sd * 4;
			about(Q, Q, st, -kn * hump(x, .71, .24));
			qm(W, Q, Q + st * 4);
			about(Q, W, st + 1, fo * hump(x, .55, .26));
			// the foot has pushed off: at once the heel comes up and the thigh comes through. In the recordings, made slower than a match is played,
			// the leg trails behind him far too long
			{
				static constexpr int NK = 10;
				static constexpr double AT[NK] = {.165, .22, .28, .34, .40, .46, .52, .58, .64, .70}, TH[NK] = {-22, -24, -20, -10, 4, 20, 36, 51, 63, 69}, KN[NK] = {.14, .24, .44, .65, .82, .94, 1, .98, .90, .78};
				const double y = x - std::floor(x);
				if (y > AT[0] && y < AT[NK - 1]) {
					int k = 0;
					while (k + 2 < NK && y > AT[k + 1]) k++;
					const double g = (y - AT[k]) / (AT[k + 1] - AT[k]), up_ = cl((y - AT[0]) / .07, 0, 1), dn_ = cl((AT[NK - 1] - y) / .14, 0, 1), fast = cl((v - 2.6) / 4.2, 0, 1);
					const double w = (.30 + .55 * fast) * up_ * up_ * (3 - 2 * up_) * dn_ * dn_ * (3 - 2 * dn_) * much;
					static constexpr double UP_[4] = {38, 52, 69, 78}, FO_[4] = {96, 114, 130, 136};
					const double th_ = (TH[k] + (TH[k + 1] - TH[k]) * g) * PI / 180, peak = want(UP_, v) / 69, kn_ = (KN[k] + (KN[k + 1] - KN[k]) * g) * want(FO_, v) * PI / 180;
					double a_, b_;
					limb(Q, st, st + 1, st + 2, a_, b_);
					const double d = w * ((th_ > 0 ? th_ * peak : th_) - a_), e = w * (kn_ - wrap(a_ - b_));
					about(Q, Q, st, -d);
					qm(W, Q, Q + st * 4);
					about(Q, W, st + 1, e);
				}
			}
		}
		// from the hips he leans forward, and his neck brings his eyes up again
		std::memcpy(W, Q, 16);
		for (int j = 1; j < 5; j++) {
			about(Q, W, j, j < 4 ? lean_ * (j == 1 ? .5 : .25) : -lean_ * .75);
			qm(t, W, Q + j * 4);
			std::memcpy(W, t, 16);
			if (j == 3)
				for (int sd = 0; sd < 2; sd++) { // the arms hang on the chest: they swing around their own middle, not around the new lean
					const int c_ = 6 + sd * 4;
					float C[4];
					qm(C, W, Q + c_ * 4);
					double a_, b_;
					limb(Q, c_ + 1, c_ + 2, c_ + 3, a_, b_);
					const double m_ = mix(A.mid[sd], B.mid[sd]), more = cl((a_ + lean_ - m_) * (ar - 1), -.5, .5);
					about(Q, C, c_ + 1, -more - lean_ * .7);
					// his elbows stay bent, the more the faster he runs
					const double least = (62 + 22 * cl((v - 3) / 4, 0, 1)) * PI / 180, bent = wrap(b_ - a_), miss = least - bent;
					if (miss > -.35) {
						const double soft_ = miss > .35 ? miss : (miss + .35) * (miss + .35) / 1.4; // no corner where it begins
						qm(C, W, Q + c_ * 4);
						qm(t, C, Q + (c_ + 1) * 4);
						about(Q, t, c_ + 2, -cl(soft_, 0, 1.35) * much);
					}
				}
		}
		// he springs: lowest over the standing foot, highest between two steps
		H[1] += float((.010 + .006 * hump(v / 10, .5, .4)) * much * std::cos(4 * PI * (ph - .31)));
	}
	// one picture of a run: which man's way of running, how fast, how far through the double step (0 to 1; at 0 the left foot is under him)
	void stride(int style, double v, double ph, float *Q, float *H) const {
		const auto &S = run[style];
		size_t i = 0;
		while (i + 2 < S.size() && v > S[i + 1]->v) i++;
		const double u = cl((v - S[i]->v) / (S[i + 1]->v - S[i]->v), 0, 1);
		const int n_ = S[i]->l;
		double t = (ph - std::floor(ph)) * n_;
		int k = int(t);
		const double w_ = t - k;
		k %= n_;
		const int k1 = (k + 1) % n_;
		const size_t at[4] = {size_t(S[i]->a + k), size_t(S[i]->a + k1), size_t(S[i + 1]->a + k), size_t(S[i + 1]->a + k1)};
		const double g[4] = {(1 - u) * (1 - w_), (1 - u) * w_, u * (1 - w_), u * w_};
		for (int b = 0; b < NB; b++) {
			double o[4] = {0, 0, 0, 0};
			const float *A = &q[at[0] * 88 + b * 4];
			for (int j = 0; j < 4; j++) {
				const float *B = &q[at[j] * 88 + b * 4];
				const double m = qdot(A, B) < 0 ? -g[j] : g[j];
				for (int c = 0; c < 4; c++) o[c] += B[c] * m;
			}
			for (int c = 0; c < 4; c++) Q[b * 4 + c] = float(o[c]);
			qn(Q + b * 4);
		}
		for (int c = 0; c < 3; c++) {
			double o = 0;
			for (int j = 0; j < 4; j++) o += h[at[j] * 3 + c] * g[j];
			H[c] = float(o);
		}
		better(style, i, u, v, ph, Q, H);
	}
	// the clock of a run: seconds of a double step, and how long a foot stands
	std::pair<double, double> clock(int style, double v) const {
		const auto &S = run[style];
		const Clip &a = *S[0];
		double T, s;
		if (v < a.v) {
			T = a.T * (1 + .25 * (a.v - v));
			s = a.s * std::sqrt(std::max(.2, v / a.v));
		} else {
			size_t i = 0;
			while (i + 2 < S.size() && v > S[i + 1]->v) i++;
			const double u = cl((v - S[i]->v) / (S[i + 1]->v - S[i]->v), 0, 1);
			T = S[i]->T * (1 - u) + S[i + 1]->T * u;
			s = S[i]->s * (1 - u) + S[i + 1]->s * u;
		}
		return {T, std::min(s / std::max(v, .8), T / 2 - .05)};
	}
	static constexpr double DOWN = -.06, LEAVE = .165; // the left foot comes down and leaves at these points of a double step, the right one half a double step later
	double pace(int style, double v, double ph) const { // double steps a second, slower or faster while a foot stands
		const auto [T, tc] = clock(style, v);
		constexpr double C = LEAVE - DOWN, w_ = .03;
		double x = (ph - DOWN) * 2;
		x = (x - std::floor(x)) / 2;
		const double on = C / tc, off_ = (.5 - C) / (T / 2 - tc);
		auto st = [](double a, double b, double y) {
			const double u = cl((y - a) / (b - a), 0, 1);
			return u * u * (3 - 2 * u);
		};
		return off_ + (on - off_) * st(0, w_, x) * (1 - st(C - w_ / 2, C + w_ / 2, x));
	}
	static int stands(double ph) { // 1 = the left foot is on the ground, 2 = the right one
		auto in = [](double x) { return x - std::floor(x) <= LEAVE - DOWN; };
		return (in(ph - DOWN) ? 1 : 0) | (in(ph + .5 - DOWN) ? 2 : 0);
	}

	// one recorded moment (also between two pictures, also mirrored)
	void pose(double f, int mir, int z, float *Q, float *H) const {
		int i = int(std::floor(f));
		double u = f - i;
		if (i >= z - 1) {
			i = z - 1;
			u = 0;
		}
		const float *A = &q[size_t(i) * 88], *B = u > 0 ? A + 88 : A;
		for (int k = 0; k < NB; k++) {
			const int p = (mir ? SWAP[k] : k) * 4, o = k * 4;
			double w_ = A[p], x = A[p + 1], y = A[p + 2], zz = A[p + 3];
			if (u > 0) {
				const double bw = B[p], bx = B[p + 1], by = B[p + 2], bz = B[p + 3], s = w_ * bw + x * bx + y * by + zz * bz < 0 ? -u : u, t = 1 - u;
				w_ = w_ * t + bw * s;
				x = x * t + bx * s;
				y = y * t + by * s;
				zz = zz * t + bz * s;
				const double l = 1 / std::sqrt(w_ * w_ + x * x + y * y + zz * zz);
				w_ *= l;
				x *= l;
				y *= l;
				zz *= l;
			}
			Q[o] = float(w_);
			Q[o + 1] = float(x);
			Q[o + 2] = float(mir ? -y : y);
			Q[o + 3] = float(mir ? -zz : zz);
		}
		const int j = u > 0 ? i + 1 : i;
		for (int k = 0; k < 3; k++) H[k] = float(double(h[i * 3 + k]) * (1 - u) + double(h[j * 3 + k]) * u);
		if (mir) H[0] = -H[0];
	}
};

// how far a piece carries the player: shift and turn between two of its pictures, seen from the start
inline std::array<double, 3> carry(const Moves &D, const Clip &e, int a, int b, int mir, double turn) {
	double x = 0, z = 0, y = 0;
	const double sg = mir ? -1 : 1;
	const int n = b - a;
	for (int i = 0; i < n; i++) {
		const int j = (e.a + a + i) * 3;
		const double u = double(i) / n, yy = y + turn * (u * u * (3 - 2 * u)), c = std::cos(yy), s = std::sin(yy), vx = D.r[j] * sg, vz = D.r[j + 1];
		x += (vx * c + vz * s) / FPS;
		z += (-vx * s + vz * c) / FPS;
		y += D.r[j + 2] * sg / FPS;
	}
	return {x, z, y + turn};
}

enum Arms : uint8_t { A_NONE, A_OUT, A_UP, A_ONE, A_CARD, A_HOLD, A_SET, A_OVER, A_THROW, A_CATCH, A_BACK, A_BOWL, A_WALL, A_SPOT, A_SHOULDER, A_ROUND, A_WAIST, A_SHOW, A_LIFT, A_HUG, A_EAR, A_CHEST, A_FOLD, A_SKY, A_RAISE, A_WIDE, A_FISTS };
struct ArmPose {
	bool on[2];
	double d[2][2][3];
};
inline const ArmPose ARM[] = {
	{{false, false}, {}},
	{{true, true}, {{{1, .12, -.1}, {1, .2, .1}}, {{-1, .12, -.1}, {-1, .2, .1}}}},
	{{true, true}, {{{.55, 1, .1}, {.25, 1, .1}}, {{-.55, 1, .1}, {-.25, 1, .1}}}},
	{{false, true}, {{{0, 0, 0}, {0, 0, 0}}, {{-.3, 1, .2}, {-.05, 1, .15}}}},
	{{false, true}, {{{0, 0, 0}, {0, 0, 0}}, {{-.35, .9, .35}, {-.05, 1, .25}}}},
	{{true, true}, {{{.42, -.9, .35}, {-.42, .10, 1}}, {{-.42, -.9, .35}, {.42, .10, 1}}}},
	{{true, true}, {{{.46, -.88, -.02}, {.22, -.36, .9}}, {{-.46, -.88, -.02}, {-.22, -.36, .9}}}}, // the keeper waits for the shot
	{{true, true}, {{{.42, .9, .12}, {-.42, .35, -.85}}, {{-.42, .9, .12}, {.42, .35, -.85}}}},
	{{true, true}, {{{.3, .62, .72}, {-.12, .25, .96}}, {{-.3, .62, .72}, {.12, .25, .96}}}},
	{{true, true}, {{{.4, -.1, .9}, {-.35, .15, .93}}, {{-.4, -.1, .9}, {.35, .15, .93}}}},
	{{true, true}, {{{.6, -.2, .8}, {.2, .1, .98}}, {{-.8, .35, -.5}, {-.35, .85, -.4}}}},
	{{true, true}, {{{.7, -.7, .1}, {.3, -.5, .8}}, {{-.3, .75, .6}, {.02, .45, .9}}}},
	{{true, true}, {{{.26, -.95, .12}, {-.42, -.78, .46}}, {{-.26, -.95, .12}, {.42, -.78, .46}}}}, // in the wall, hands in front of him
	{{false, true}, {{{0, 0, 0}, {0, 0, 0}}, {{-.25, -.25, .94}, {-.08, -.34, .94}}}}, // the referee points to the spot
	{{true, true}, {{{.97, .10, -.05}, {.96, .12, -.22}}, {{-.97, .10, -.05}, {-.96, .12, -.22}}}}, // arm in arm in the middle circle
	{{true, false}, {{{.82, .02, -.50}, {.88, -.26, .34}}, {{0, 0, 0}, {0, 0, 0}}}}, // his left arm around the shoulders of the man beside him
	{{false, true}, {{{0, 0, 0}, {0, 0, 0}}, {{-.70, -.55, -.46}, {-.93, -.20, .10}}}}, // and that man's right arm around his back
	{{true, true}, {{{.40, -.80, .45}, {.02, .30, .95}}, {{-.40, -.80, .45}, {-.02, .30, .95}}}}, // the cup in front of his chest
	{{true, true}, {{{.22, .95, .22}, {.04, 1, .10}}, {{-.22, .95, .22}, {-.04, 1, .10}}}}, // and up with it
	{{true, true}, {{{.62, -.02, .78}, {-.10, .06, .99}}, {{-.62, -.02, .78}, {.10, .06, .99}}}}, // both arms around the man before him
	{{true, true}, {{{.72, -.66, .10}, {.80, -.40, .40}}, {{-.88, .10, .30}, {.60, .78, -.10}}}}, // a hand behind his ear: he cannot hear them
	{{false, true}, {{{0, 0, 0}, {0, 0, 0}}, {{-.50, -.74, .38}, {.80, .36, .44}}}}, // his fist on the badge
	{{true, true}, {{{.40, -.84, .36}, {-.90, .10, .40}}, {{-.40, -.84, .36}, {.90, .26, .42}}}}, // arms folded
	{{true, true}, {{{.34, .92, .20}, {.06, 1, .04}}, {{-.34, .92, .20}, {-.06, 1, .04}}}}, // both fingers to the sky
	{{true, true}, {{{.58, -.72, .38}, {.62, .20, .76}}, {{-.58, -.72, .38}, {-.62, .20, .76}}}}, // louder, says he to the stand: hands low, then up
	{{true, true}, {{{.80, -.42, -.30}, {.90, -.12, -.10}}, {{-.80, -.42, -.30}, {-.90, -.12, -.10}}}}, // wide and low, his chest out
	{{true, true}, {{{.44, -.60, .60}, {.04, .74, .64}}, {{-.44, -.60, .60}, {-.04, .74, .64}}}}}; // both fists before him

struct Mover;
// what a man looks at: the ball, another man, or a place in front of somebody
struct Look {
	enum { NONE, POINT, MAN } kind = NONE;
	const double *px = nullptr, *py = nullptr, *pz = nullptr;
	const Mover *m = nullptr;
	double far = 0, y = 0;
	bool up = false;
};

struct Play {
	int mir = 0, from = 0, to = 0, hit = -1;
	double wd = 0, wt = .4, wx = 0, wz = 0, gain = 1, rate = 1;
	bool still = false;
	std::function<void()> hitf;
};

struct Act {
	const Clip *e = nullptr;
	int mir = 0;
	double to = 0, wd = 0, wx = 0, wz = 0, wt = .4, t = 0, ox = 0, oz = 0;
	int hit = -1;
	bool still = false;
	std::function<void()> hitf;
};

struct Mover {
	const Moves *D = nullptr;
	Dice *dice = nullptr;
	bool run = false; // he runs: his steps are made to measure, not taken from a recording
	int style = 0;
	float lean[4] = {1, 0, 0, 0};
	double real[2] = {0, 0}, rest_[2] = {0, 0}; // how fast he really moved in the last step, and what of it still fades after a change
	double ph = 0, rv = 3, since = 0, quick = 1, pitch = 0, roll = 0, twist = 0, drive = 0, lastdt = -1; // where he is in his double step, the speed it shows, how long already
	float foot[6] = {}, was[6] = {}; // where his feet are and where they were a picture ago, in the stadium
	double x = 0, z = 0, yaw = 0, sx = 0, sz = 0, syaw = 0, vx = 0, vz = 0, ax = 0, az = 0, sw = 0, gx = 0, gz = 0, gyaw = 0, f = 0, t = 0, rate = 1, agile = .24;
	int mir = 0;
	const Clip *clip = nullptr;
	float or_[66] = {}, ov[66] = {}, oh[6] = {}, q[88] = {}, h[3] = {};
	std::optional<Act> act;
	Look look;
	double lyaw = 0, lpit = 0, armk = 0;
	Arms arms = A_NONE, armw = A_NONE;
	float armn[16] = {};
	bool low = false;
	double ready = 0, set = 0, sway = 0; // how much he waits for a shot, knees bent: wished, and how it is now
	struct Lock {
		bool on = false;
		double x = 0, z = 0, ox = 0, oz = 0, tx = 0, ty = 0, tz = 0, gy = 0, flat = 0, roll = 0; // roll: how far the heel is up
	} lk[2];
	struct Soft {
		const Clip *e;
		double gain, t;
		int at, leg;
	};
	std::optional<Soft> soft;
	struct Touch {
		double x, y, z, t, d, at;
		int sd;
	};
	std::optional<Touch> tch;

	void init(const Moves &d, Dice &r) {
		D = &d;
		dice = &r;
		t = r() * .2;
		style = int(r() * double(d.run.size()));
		quick = .97 + .06 * r();
		start(d.find("m_idle_neutral_01")->a + std::floor(r() * 200), 0);
	}
	int end() const { return clip->end(); }
	void start(double f_, int m) {
		f = f_;
		mir = m;
		clip = &D->list[D->clip[int(std::floor(f_))]];
	}
	// the wish: a speed over the ground and a direction to face
	void want(double x_, double z_, double face) {
		gx = x_;
		gz = z_;
		if (!std::isnan(face)) gyaw = face;
	}
	std::array<double, 8> path(double dt) const {
		const double y = damp(agile) / 2, e = neg(y * dt);
		auto px = [&](double g, double x_, double v, double a, double *o) {
			const double j0 = v - g, j1 = a + j0 * y;
			o[0] = e * ((-j1) / (y * y) + (-j0 - j1 * dt) / y) + j1 / (y * y) + j0 / y + g * dt + x_;
			o[1] = e * (j0 + j1 * dt) + g;
			o[2] = e * (a - j1 * y * dt);
		};
		std::array<double, 8> r;
		px(gx, sx, vx, ax, &r[0]);
		px(gz, sz, vz, az, &r[3]);
		const double goal = run ? syaw : gyaw, yy = damp(.24) / 2, d = wrap(syaw - goal), j = sw + d * yy, ey = neg(yy * dt);
		r[6] = goal + ey * (d + j * dt);
		r[7] = ey * (sw - j * yy * dt);
		return r;
	}
	// the recorded moment, and for a soft kick the leg, the back and the arms held closer to the moment the ball is met
	void base(double f_, int m, int z_, float *Q, float *H) const {
		D->pose(f_, m, z_, Q, H);
		if (!soft) return;
		static const int S14[12] = {1, 2, 3, 6, 7, 8, 10, 11, 12, 14, 15, 16}, S18[12] = {1, 2, 3, 6, 7, 8, 10, 11, 12, 18, 19, 20};
		const double g = 1 - (1 - soft->gain) * std::min(1.0, soft->t / .12);
		float Qk[88], Hk[3];
		D->pose(soft->e->a + soft->at, m, z_, Qk, Hk);
		for (int b : soft->leg == 14 ? S14 : S18) {
			float *o = Q + b * 4, *k = Qk + b * 4;
			const double d = qdot(k, o) < 0 ? -g : g;
			for (int i = 0; i < 4; i++) o[i] = float(double(k[i]) * (1 - g) + double(o[i]) * d);
			qn(o);
		}
	}
	// what he would do without the fading rest of the last change: now, or a little later
	void source(double ahead, float *Q, float *H) const {
		if (run) {
			D->stride(style, rv, ph + D->pace(style, rv, ph) * quick * ahead, Q, H);
			return;
		}
		base(std::min(f + ahead * FPS, end() - 1.0), mir, end(), Q, H);
	}
	// change to another movement without a jump: carry the difference over and let it fade
	void source_speed(double *o) const { // how fast the present movement carries him
		if (run) {
			o[0] = vx;
			o[1] = vz;
			return;
		}
		const int i = int(std::min(std::floor(f), double(end() - 1))) * 3;
		const double c = std::cos(yaw), s = std::sin(yaw), ux = D->r[i] * (mir ? -1 : 1) * rate, uz = D->r[i + 1] * rate;
		o[0] = ux * c + uz * s;
		o[1] = -ux * s + uz * c;
	}
	template <class C>
	void change(C to) {
		constexpr double e = 1.0 / FPS;
		float Qa[88], Qb[88], Qs[88], Ha[3], Hb[3], Hs[3], V[66], hv[3], q4[4], r4[4];
		auto speed = [&](const float *A, const float *B, float *o) {
			for (int b = 0; b < NB; b++) {
				qc(q4, A + b * 4, B + b * 4);
				if (q4[0] < 0)
					for (float &v : q4) v = -v;
				logq(o + b * 3, q4);
				for (int k = 0; k < 3; k++) o[b * 3 + k] *= FPS;
			}
		};
		source(0, Qa, Ha);
		source(e, Qs, Hs);
		speed(Qa, Qs, V);
		for (int k = 0; k < 3; k++) hv[k] = float((double(Hs[k]) - double(Ha[k])) * FPS);
		to();
		float U[66];
		source(0, Qb, Hb);
		source(e, Qs, Hs);
		speed(Qb, Qs, U);
		for (int k = 0; k < 3; k++) {
			oh[k] = float(double(oh[k]) + double(Ha[k]) - double(Hb[k]));
			oh[3 + k] = float(double(oh[3 + k]) + double(hv[k]) - (double(Hs[k]) - double(Hb[k])) * FPS);
		}
		for (int b = 0; b < NB; b++) {
			const int o = b * 3;
			expq(q4, or_[o], or_[o + 1], or_[o + 2]);
			qm(r4, Qa + b * 4, q4);
			qc(q4, Qb + b * 4, r4);
			logq(or_ + o, q4);
			for (int k = 0; k < 3; k++) ov[o + k] = float(double(ov[o + k]) + (double(V[o + k]) - double(U[o + k])));
		}
		double now[2];
		source_speed(now);
		for (int k = 0; k < 2; k++) rest_[k] = lastdt > 0 && !act ? cl(real[k] - now[k], -2.5, 2.5) : 0;
	}
	void go(double f_, int m) {
		change([&] {
			run = false;
			start(f_, m);
			soft.reset();
		});
		since = 0;
	}
	// he breaks into a run: on the foot that suits his legs now
	void sprint() {
		float Q[NF];
		feetNow(Q);
		const double sp = std::hypot(vx, vz);
		const auto &S = D->run[style];
		const Clip *e = S[0];
		for (const Clip *c : S)
			if (std::fabs(c->v - sp) < std::fabs(e->v - sp)) e = c;
		int best = 0;
		double c = 1e9;
		for (int i = 0; i < e->l; i++) {
			const float *f_ = &D->F[size_t(e->a + i) * NF];
			double x_ = 0;
			for (int k = 0; k < 12; k++) {
				const double d = double(Q[k]) - double(f_[k]);
				x_ += d * d;
			}
			if (x_ < c) {
				c = x_;
				best = i;
			}
		}
		change([&] {
			run = true;
			soft.reset();
			rv = sp;
			ph = double(best) / e->l;
			rate = 1;
		});
		since = 0;
		syaw = yaw;
	}
	int stands() const { // which feet are on the ground: 1 left, 2 right, seen from him
		if (run) return Moves::stands(ph);
		const int c = D->con[int(std::min(std::floor(f), double(end() - 1)))];
		return mir ? ((c & 1) << 1) | ((c >> 1) & 1) | (c & 252) : c;
	}
	void feetNow(float *Q) const {
		for (int k = 0; k < 15; k++) Q[k] = 0;
		float W[20], v3[3];
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4;
			std::memcpy(W, q, 16);
			double X = h[0], Y = h[1], Z = h[2];
			int o = 0;
			for (int b = st; b < st + 3; b++) {
				qv(v3, W + o, D->off[b * 3], D->off[b * 3 + 1], D->off[b * 3 + 2]);
				X += v3[0];
				Y += v3[1];
				Z += v3[2];
				qm(W + o + 4, W + o, q + b * 4);
				o += 4;
			}
			Q[sd * 3] = float(X);
			Q[sd * 3 + 1] = float(Y);
			Q[sd * 3 + 2] = float(Z);
		}
		const double c = std::cos(yaw), s = std::sin(yaw);
		Q[12] = float(vx * c - vz * s);
		Q[14] = float(vx * s + vz * c);
		for (int sd = 0; sd < 2; sd++) { // how fast his feet go: from the last two pictures
			double u[3] = {vx, 0, vz};
			if (lastdt > 0)
				for (int k = 0; k < 3; k++) u[k] = double(foot[sd * 3 + k]) - was[sd * 3 + k];
			if (lastdt > 0)
				for (double &k : u) k = cl(k / lastdt, -16, 16);
			Q[6 + sd * 3] = float(u[0] * c - u[2] * s);
			Q[7 + sd * 3] = float(u[1]);
			Q[8 + sd * 3] = float(u[0] * s + u[2] * c);
		}
		for (int k = 0; k < 15; k++) Q[k] = float((double(Q[k]) - double(D->mean[k])) * double(D->w[k]));
	}
	void seek(bool force) {
		float Q[NF];
		const int n = D->n, i = int(std::min(std::floor(f), double(end() - 1))) + (mir ? n : 0);
		double cost = 1e9;
		int cur = -1;
		if (!force && !run && clip->k == "go" && f < end() - HB && D->ok[i % n] && (low || !(D->con[i % n] & 8))) cur = i;
		if (!run && clip->k == "go")
			for (int k = 0; k < 15; k++) Q[k] = D->F[size_t(i) * NF + k];
		else
			feetNow(Q);
		const double c = std::cos(yaw), s = std::sin(yaw);
		constexpr int T3[3] = {10, 20, 30};
		for (int k = 0; k < 3; k++) {
			const auto p = path(double(T3[k]) / FPS);
			const double dx = p[0] - x, dz = p[3] - z, g = p[6] - yaw;
			Q[15 + k * 2] = float(dx * c - dz * s);
			Q[16 + k * 2] = float(dx * s + dz * c);
			Q[21 + k * 2] = float(std::sin(g));
			Q[22 + k * 2] = float(std::cos(g));
		}
		for (int k = 15; k < 27; k++) Q[k] = float((double(Q[k]) - double(D->mean[k])) * double(D->w[k]));
		if (cur >= 0) {
			cost = 0;
			for (int k = 0; k < NF; k++) {
				const double d = double(Q[k]) - double(D->F[size_t(cur) * NF + k]);
				cost += d * d;
			}
			cost *= .92;
		}
		const auto [b, bc] = D->search(Q, cur, cost, low);
		if (b >= 0 && b != cur) {
			const int m = b >= n ? 1 : 0, g = b - (m ? n : 0);
			if (force || m != mir || std::fabs(g - f) > 5) go(g, m);
		}
	}
	// a piece played on demand (kick, dive, fall, header, cheer). wd, wx, wz = extra turn and shift spread over its first part
	void play(const Clip &e, const Play &o) {
		const double v0x = vx, v0z = vz;
		go(e.a + o.from, o.mir ? 1 : 0);
		Act a;
		a.e = &e;
		a.mir = o.mir;
		a.to = e.a + (o.to ? o.to : e.l) - 1.5;
		a.wd = o.wd;
		a.wx = o.wx;
		a.wz = o.wz;
		a.wt = o.wt ? o.wt : .4;
		a.hit = o.hit;
		a.hitf = o.hitf;
		a.still = o.still;
		rate = o.rate;
		if (o.gain < 1) soft = Soft{&e, o.gain, 0, o.hit, (e.foot == 1) != (o.mir != 0) ? 14 : 18};
		const int j = (e.a + o.from) * 3;
		const double c = std::cos(yaw), s = std::sin(yaw), sg = o.mir ? -1 : 1, cx = D->r[j] * sg * rate, cz = D->r[j + 1] * rate;
		a.ox = o.still ? 0 : v0x - (cx * c + cz * s);
		a.oz = o.still ? 0 : v0z - (-cx * s + cz * c);
		act = std::move(a);
	}
	void stop() {
		if (!act) return;
		act.reset();
		rate = 1;
		sx = x;
		sz = z;
		syaw = yaw;
		sw = 0;
		if (std::hypot(vx, vz) > 2.7)
			sprint();
		else
			seek(true);
	}
	// walk or run? Walking, starting, stopping and turning come from the recordings, the run is made of measured steps
	void gait() {
		const double sp = std::hypot(vx, vz), dir = std::atan2(vx, vz), off = std::fabs(wrap(dir - yaw)), face = std::fabs(wrap(gyaw - dir));
		// whoever has just begun to run or to walk stays with it for a moment, unless he has to sprint or stands still
		if (run != ran) {
			ran = run;
			kept = 0;
		}
		if (run) {
			if (since > .2 && (sp < 1.75 || off > 1.2 || (kept > .9 && (sp < 2.15 || (face > 1.7 && sp < 2.6))))) seek(true);
		} else if (since > .15 && (kept > .9 || std::hypot(gx, gz) > 4.4) && sp > 2.7 && off < .75 && std::hypot(gx, gz) > 2.4 && (face < 1.2 || sp > 4.2))
			sprint();
	}
	void running(double dt) {
		const auto p = path(dt);
		sx = p[0];
		vx = p[1];
		ax = p[2];
		sz = p[3];
		vz = p[4];
		az = p[5];
		const double sp = std::hypot(vx, vz), dir = std::atan2(vx, vz), v2 = std::max(1.0, sp * sp);
		// the hips point where he runs, a little towards what he watches, and turn as quickly as his way bends
		const double turn = cl((vz * ax - vx * az) / v2, -5, 5), lim = cl(.34 - sp * .075, .0, .14), goal = dir + cl(wrap(gyaw - dir), -lim, lim);
		yaw += turn * dt + wrap(goal - yaw) * (1 - std::exp(-dt * 8));
		syaw = yaw;
		sw = turn;
		x += vx * dt;
		z += vz * dt;
		const double ex = sx - x, ez = sz - z, l = std::hypot(ex, ez);
		if (l > 1e-6) {
			const double m = std::min(l * (1 - neg(damp(.14) * dt)), .5 * sp * dt) * std::min(1.0, since / .25); // softly after a change
			x += ex / l * m;
			z += ez / l * m;
		}
		rv += (sp - rv) * (1 - std::exp(-dt * 10));
		ph += D->pace(style, rv, ph) * quick * dt;
		if (ph > 1) ph -= std::floor(ph);
		rate = 1;
	}
	static inline double SOFT = 24, HARD = 16;
	bool ran = false; // did he run a moment ago, and for how long has it been so
	double kept = 9, halted = 0;
	void step(double dt) {
		since += dt;
		kept += dt;
		if (!act) gait();
		const double x0 = x, z0 = z;
		if (!act) {
			const double e = std::exp(-dt * 11);
			x += rest_[0] * dt;
			z += rest_[1] * dt;
			rest_[0] *= e;
			rest_[1] *= e;
		} else
			rest_[0] = rest_[1] = 0;
		if (run) {
			running(dt);
			real[0] = (x - x0) / dt;
			real[1] = (z - z0) / dt;
			shape(dt);
			return;
		}
		const int i = int(std::min(std::floor(f), double(end() - 1)));
		const double sg = mir ? -1 : 1, n = rate * dt;
		const std::vector<float> &r = D->r;
		double ux = r[i * 3] * sg, uz = r[i * 3 + 1], w = r[i * 3 + 2] * sg;
		if (!act && i + 1 < end()) { // between two pictures of the recording
			const double u = cl(f - i, 0, 1);
			ux += (r[i * 3 + 3] * sg - ux) * u;
			uz += (r[i * 3 + 4] - uz) * u;
			w += (r[i * 3 + 5] * sg - w) * u;
		}
		if (act) {
			Act &a = *act;
			const double c = std::cos(yaw), s = std::sin(yaw);
			if (a.still) ux = uz = w = 0;
			const double px = x, pz = z;
			x += (ux * c + uz * s) * n;
			z += (-ux * s + uz * c) * n;
			yaw += w * n;
			x += a.ox * dt;
			z += a.oz * dt;
			const double od = std::exp(-9 * dt);
			a.ox *= od;
			a.oz *= od;
			if (a.t < a.wt) {
				const double u0 = a.t / a.wt, u1 = std::min(1.0, (a.t + dt) / a.wt), d = u1 * u1 * (3 - 2 * u1) - u0 * u0 * (3 - 2 * u0);
				yaw += a.wd * d;
				x += a.wx * d;
				z += a.wz * d;
			}
			a.t += dt;
			if (soft) soft->t = a.t;
			f += FPS * n;
			vx = (x - px) / dt;
			vz = (z - pz) / dt;
			ax = az = 0;
			sx = x;
			sz = z;
			syaw = yaw;
			sw = w;
			gyaw = yaw;
			const double to = a.to;
			if (a.hit >= 0 && f >= a.e->a + a.hit) {
				a.hit = -1;
				auto hf = a.hitf;
				if (hf) hf();
			}
			if (f >= to) stop();
		} else {
			const auto p = path(dt);
			sx = p[0];
			vx = p[1];
			ax = p[2];
			sz = p[3];
			vz = p[4];
			az = p[5];
			syaw = p[6];
			sw = p[7];
			t -= dt;
			// he stands: after a moment in one of the calm pieces, and there he stays until he has to go somewhere or to turn
			const bool idle = clip->n.compare(0, 6, "m_idle") == 0 && clip->n.compare(0, 11, "m_idle_look") != 0, halts = gx == 0 && gz == 0 && std::hypot(vx, vz) < (idle ? .25 : .12) && std::fabs(wrap(gyaw - yaw)) < (idle ? .6 : .35);
			halted = halts ? halted + dt : 0;
			if (halts && ((!idle && halted > .12) || (idle && f >= end() - 4))) {
				static const char *HOW[3] = {"m_idle_neutral_01", "m_idle_breathe_01", "m_idle_neutral_03"};
				const Clip *e = D->find(HOW[style % 3]);
				if (e) go(e->a + std::floor((*dice)() * std::max(1, e->l - 40)), idle ? mir : int((*dice)() * 2));
			}
			const bool rest = halts && (idle || halted > .12);
			const int cn = D->con[i];
			const bool mv = f >= end() - 2 || (cn & 4) || (!low && (cn & 8));
			if (!rest && (t <= 0 || mv)) {
				t = .16 + (*dice)() * .06;
				seek(mv);
			}
			// recorded speed against wished speed: play a little faster or slower so the feet keep up
			const double sp = std::hypot(vx, vz), rs = std::hypot(double(r[i * 3]), double(r[i * 3 + 1]));
			rate += (std::max(.82, std::min(1.28, rs > .6 && sp > .5 ? sp / rs : 1)) - rate) * std::min(1.0, dt * 6);
			const double c = std::cos(yaw), s = std::sin(yaw);
			x += (ux * c + uz * s) * n;
			z += (-ux * s + uz * c) * n;
			yaw += w * n;
			f += FPS * n;
			// stay with the wished path, softly
			double ex = sx - x, ez = sz - z, k = 1 - neg(damp(.14) * dt), l = std::hypot(ex, ez);
			k *= std::min(1.0, .15 + since / .25);
			const double mx = std::max(.06, .55 * std::max(sp, rs)) * dt, m = l * k;
			if (m > mx) k *= mx / m;
			x += ex * k;
			z += ez * k;
			ex = sx - x;
			ez = sz - z;
			l = std::hypot(ex, ez);
			if (l > .22) {
				x += ex * (1 - .22 / l);
				z += ez * (1 - .22 / l);
			}
			const double ey = wrap(syaw - yaw);
			yaw += ey * (1 - neg(damp(.2) * dt));
			// a body has weight: how fast it really moves changes gradually, whatever the pieces and the way ask for
			if (lastdt > 0) {
				double dx = (x - x0) / dt - real[0], dz = (z - z0) / dt - real[1];
				const double l2_ = std::hypot(dx, dz), give = std::min(1 - std::exp(-dt * SOFT), l2_ > 1e-9 ? HARD * dt / l2_ : 1.0);
				x = x0 + (real[0] + dx * give) * dt;
				z = z0 + (real[1] + dz * give) * dt;
			}
		}
		real[0] = (x - x0) / dt;
		real[1] = (z - z0) / dt;
		shape(dt);
	}
	// he leans: into a bend, forward when he speeds up, back when he brakes. And his chest turns to what he watches
	void bend(double dt) {
		const double c = std::cos(yaw), s = std::sin(yaw), ux = ax * c - az * s, uz = ax * s + az * c, sp = std::hypot(vx, vz);
		double P = 0, S = 0, tw = 0, hard = 0;
		if (!act) {
			const double k = run ? 1 : .45 * cl((sp - 1) / 1.5, 0, 1);
			P = cl(std::atan(uz / 9.81) * .8, -.30, .34) * k;
			S = cl(std::atan(ux / 9.81) * .95, -.42, .42) * k + tilt;
			if (!run && sp < 1.5) tw = cl(lyaw * .9, -.42, .42); // his chest helps the neck
			hard = run ? cl((sp - 4.2) / 3.6, 0, 1) : 0; // the faster he runs, the further his chest goes before his feet
			P += .055 * hard;
			if (run) tw = cl(wrap(gyaw - yaw), -.8, .8) * .6 * cl(1.35 - sp * .1, .30, 1);
		}
		const double e = 1 - std::exp(-dt * 9);
		pitch += (P - pitch) * e;
		roll += (S - roll) * e;
		twist += (tw - twist) * (1 - std::exp(-dt * 5));
		drive += (hard - drive) * (1 - std::exp(-dt * 4));
		const double a = pitch / 2, b = -roll / 2, ca = std::cos(a), sa = std::sin(a), cb = std::cos(b), sb = std::sin(b);
		lean[0] = float(cb * ca);
		lean[1] = float(cb * sa);
		lean[2] = float(sb * sa);
		lean[3] = float(sb * ca);
		if (std::fabs(pitch) + std::fabs(roll) > .003) { // the whole man, about the point on the ground under him
			float t[4], v[3];
			qm(t, lean, q);
			std::memcpy(q, t, 16);
			qv(v, lean, h[0], h[1], h[2]);
			std::memcpy(h, v, 12);
		}
		if (drive > .01) { // from hip to neck he bends forward, and the neck brings his eyes up again
			for (int j = 1; j < 5; j++) {
				const double g = (j < 4 ? .040 : -.095) * drive;
				const float x_[4] = {float(std::cos(g / 2)), float(std::sin(g / 2)), 0, 0};
				float t[4];
				qm(t, x_, q + j * 4);
				std::memcpy(q + j * 4, t, 16);
			}
		}
		if (std::fabs(twist) > .005) {
			const float y[4] = {float(std::cos(twist / 6)), 0, float(std::sin(twist / 6)), 0};
			for (int b_ = 1; b_ < 4; b_++) {
				float t[4];
				qm(t, y, q + b_ * 4);
				std::memcpy(q + b_ * 4, t, 16);
			}
		}
	}
	// hip, knee, ankle and toe of a leg as they are now, seen from the man: turns in W, places in P
	void chain(int st, float *W, float *P) const {
		float v3[3];
		std::memcpy(W, q, 16);
		double X = h[0], Y = h[1], Z = h[2];
		int o = 0;
		for (int b = st; b < st + 4; b++) {
			qv(v3, W + o, D->off[b * 3], D->off[b * 3 + 1], D->off[b * 3 + 2]);
			X += v3[0];
			Y += v3[1];
			Z += v3[2];
			P[(b - st) * 3] = float(X);
			P[(b - st) * 3 + 1] = float(Y);
			P[(b - st) * 3 + 2] = float(Z);
			qm(W + o + 4, W + o, q + b * 4);
			o += 4;
		}
	}
	// the keeper waits for the shot: knees and hips bent, feet apart, his weight goes from one leg to the other. The feet stay where they are
	void crouch(double dt) {
		set += ((act ? 0 : ready) - set) * (1 - std::exp(-dt * (act ? 18 : 5)));
		sway += dt * 3.6;
		if (set < .01) return;
		float W[20], P[15], foot_[2][4], ankle[2][3];
		for (int sd = 0; sd < 2; sd++) {
			chain(14 + sd * 4, W, P);
			std::memcpy(foot_[sd], W + 12, 16);
			std::memcpy(ankle[sd], P + 6, 12);
		}
		const double b = std::sin(sway) * set;
		h[0] += float(b * .028);
		h[1] -= float(set * .115 + std::fabs(b) * .012);
		h[2] -= float(set * .045);
		auto lean_ = [&](int j, double deg) {
			const double a = deg * PI / 360 * set;
			const float x_[4] = {float(std::cos(a)), float(std::sin(a)), 0, 0};
			float t_[4];
			qm(t_, x_, q + j * 4);
			std::memcpy(q + j * 4, t_, 16);
		};
		lean_(0, 13);
		for (int j = 1; j < 4; j++) lean_(j, 5);
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4;
			chain(st, W, P);
			std::memcpy(W + 12, foot_[sd], 16);
			reach(W, P, st, double(ankle[sd][0]) + (sd ? -.07 : .07) * set, ankle[sd][1], ankle[sd][2], .25);
		}
	}
	// he brakes: his hips sink and stay behind, his arms go out. And who steps back or sideways at some speed does it low, on bent knees, like a defender
	double braking = 0, guard = 0;
	void sink(double dt) {
		const double sp = std::hypot(vx, vz), slows = sp > .6 ? -(ax * vx + az * vz) / sp : 0, off = std::fabs(wrap(std::atan2(vx, vz) - yaw));
		const double b = act ? 0 : cl((slows - 3.5) / 7, 0, 1) * cl((sp - .6) / 1.6, 0, 1), g = act || run || off < .7 ? 0 : cl((sp - 1.3) / 1.5, 0, 1) * (1 - set);
		braking += (b - braking) * (1 - std::exp(-dt * (b > braking ? 13 : 5)));
		guard += (g - guard) * (1 - std::exp(-dt * (g > guard ? 6 : 4)));
		const double k = std::max(braking, guard);
		if (k < .01) return;
		float W[20], P[15], foot_[2][4], ankle[2][3];
		for (int sd = 0; sd < 2; sd++) {
			chain(14 + sd * 4, W, P);
			std::memcpy(foot_[sd], W + 12, 16);
			std::memcpy(ankle[sd], P + 6, 12);
		}
		h[1] -= float(.085 * braking + .095 * guard * (1 - braking));
		h[2] -= float(.050 * braking + .030 * guard * (1 - braking));
		auto turn = [&](int j, double deg, double x_, double z_) {
			const double a = deg * PI / 360;
			const float r_[4] = {float(std::cos(a)), float(std::sin(a) * x_), 0, float(std::sin(a) * z_)};
			float t_[4];
			qm(t_, r_, q + j * 4);
			std::memcpy(q + j * 4, t_, 16);
		};
		turn(0, 9 * guard, 1, 0);
		for (int j = 1; j < 4; j++) turn(j, 5 * guard - 1.5 * braking, 1, 0);
		turn(4, -12 * guard, 1, 0);
		for (int sd = 0; sd < 2; sd++) turn(7 + sd * 4, 17 * k, 0, sd ? -1 : 1);
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4;
			chain(st, W, P);
			std::memcpy(W + 12, foot_[sd], 16);
			reach(W, P, st, double(ankle[sd][0]) + (sd ? -.045 : .045) * k, ankle[sd][1], double(ankle[sd][2]) + .03 * braking, .25);
		}
	}
	// the ball on his chest: he goes under it, leans back with his arms out, gives way as it comes, and is upright again when it drops to his feet
	double bust = 0, busts = 0;
	void breast() {
		bust = .62;
		if (arms == A_NONE) arms = A_OUT;
	}
	void swell(double dt) {
		if (bust > 0 && (bust -= dt) <= 0 && arms == A_OUT) arms = A_NONE;
		const double want = bust > .18 && !(act && act->e->k == "fall") ? 1 : 0;
		busts += (want - busts) * (1 - std::exp(-dt * (want > busts ? 22 : 9)));
		if (busts < .01) return;
		auto back = [&](int j, double deg) {
			const double a = -deg * PI / 360 * busts;
			const float x_[4] = {float(std::cos(a)), float(std::sin(a)), 0, 0};
			float t_[4];
			qm(t_, x_, q + j * 4);
			std::memcpy(q + j * 4, t_, 16);
		};
		for (int j = 1; j < 4; j++) back(j, 8.5);
	}
	// on his knees: he slides over the grass with his shins under him, upright or leaning back. kneel = how far he is down
	double kneel = 0;
	double tilt = 0; // he throws his weight to one side to send a defender the wrong way
	bool knees = false;
	double sits = 0; // how far he sits back on his heels and leans back while he slides
	void down(double dt) {
		kneel += ((knees && !act ? 1 : 0) - kneel) * (1 - std::exp(-dt * (knees ? 9 : 5)));
		if (kneel < .01) return;
		const double w = kneel * kneel * (3 - 2 * kneel);
		float W[2][20], P[2][15], v[3];
		double at[2][3];
		for (int sd = 0; sd < 2; sd++) {
			chain(14 + sd * 4, W[sd], P[sd]);
			for (int k = 0; k < 3; k++) at[sd][k] = P[sd][6 + k];
		}
		const double legs = std::hypot(std::hypot(P[0][3] - P[0][0], P[0][4] - P[0][1]), P[0][5] - P[0][2]); // his thigh
		h[1] += float((legs * (.93 - .30 * sits) + .10 - h[1]) * w);
		const double a = -(8 + 7 * sits) * PI / 360 * w;
		const float x_[4] = {float(std::cos(a)), float(std::sin(a)), 0, 0};
		float t_[4];
		for (int j = 1; j < 4; j++) {
			qm(t_, x_, q + j * 4);
			std::memcpy(q + j * 4, t_, 16);
		}
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4;
			float U[20], Q[15];
			chain(st, U, Q);
			const double out = sd ? -1 : 1, tx = Q[0] + out * .07, ty = .085, tz = Q[2] - .36 + .13 * sits;
			// the foot lies on its back, the toes behind him
			const double b = 1.75 / 2;
			const float r_[4] = {float(std::cos(b)), float(std::sin(b)), 0, 0};
			float flat[4], g[4];
			qm(flat, r_, D_IDENT);
			const double k = W[sd][12] * flat[0] + W[sd][13] * flat[1] + W[sd][14] * flat[2] + W[sd][15] * flat[3] < 0 ? -1 : 1;
			for (int i = 0; i < 4; i++) g[i] = float(W[sd][12 + i] * k * (1 - w) + flat[i] * w);
			qn(g);
			std::memcpy(U + 12, g, 16);
			(void)v;
			reach(U, Q, st, at[sd][0] + (tx - at[sd][0]) * w, at[sd][1] + (ty - at[sd][1]) * w, at[sd][2] + (tz - at[sd][2]) * w, .35);
		}
	}
	static constexpr float D_IDENT[4] = {1, 0, 0, 0};
	// recorded men never stand quite still, and from one piece to the next the chest and the neck jump about. Whoever stands or walks holds his upper body calmly;
	// the quicker he is, the more of the recording is left
	float held_[20] = {};
	double free_ = 1; // 1 = as it was recorded
	void calm(double dt) {
		const double sp = std::hypot(vx, vz), want = act ? 1 : run ? .72 : cl((sp - 1) / 3.6, 0, .72);
		free_ += (want - free_) * (1 - std::exp(-dt * (want > free_ ? 9 : 4)));
		// not every joint for itself: how chest, neck and head stand in the air is what is held, and the small of the back takes up what the hips do
		const double u = free_ > .98 ? 1 : 1 - std::exp(-dt * (3.2 + 24 * free_ * free_));
		float W[24];
		std::memcpy(W, q, 16);
		for (int b = 1; b < 6; b++) qm(W + b * 4, W + (b - 1) * 4, q + b * 4);
		for (int b = 0; b < 5; b++) {
			float *p = held_ + b * 4, *w = W + (b + 1) * 4;
			if (u >= 1 || qdot(p, p) < .5) {
				std::memcpy(p, w, 16);
				continue;
			}
			const double r = b < 1 ? .5 * (1 + u) : b < 2 ? .5 * (.5 + 1.5 * u) : u, s = qdot(p, w) < 0 ? -1 : 1; // the lowest of them goes with the hips
			for (int k = 0; k < 4; k++) p[k] = float(double(p[k]) + (double(w[k]) * s - double(p[k])) * r);
			qn(p);
		}
		if (u >= 1) return;
		for (int b = 1; b < 6; b++) {
			qc(q + b * 4, b == 1 ? W : held_ + (b - 2) * 4, held_ + (b - 1) * 4);
			qn(q + b * 4);
		}
	}
	void shape(double dt) {
		if (run)
			D->stride(style, rv, ph, q, h);
		else
			base(f, mir, end(), q, h);
		const double y = damp(.11) / 2, e = neg(y * dt);
		float q4[4], r4[4];
		for (int b = 0; b < NB; b++) {
			const int o = b * 3;
			for (int k = 0; k < 3; k++) {
				const double j = double(ov[o + k]) + double(or_[o + k]) * y;
				or_[o + k] = float(e * (double(or_[o + k]) + j * dt));
				ov[o + k] = float(e * (double(ov[o + k]) - j * y * dt));
			}
			expq(q4, or_[o], or_[o + 1], or_[o + 2]);
			qm(r4, q + b * 4, q4);
			std::memcpy(q + b * 4, r4, 16);
			qn(q + b * 4);
		}
		for (int k = 0; k < 3; k++) {
			const double j = double(oh[3 + k]) + double(oh[k]) * y;
			oh[k] = float(e * (double(oh[k]) + j * dt));
			oh[3 + k] = float(e * (double(oh[3 + k]) - j * y * dt));
			h[k] = float(double(h[k]) + double(oh[k]));
		}
		calm(dt);
		bend(dt);
		crouch(dt);
		sink(dt);
		swell(dt);
		head(dt);
		wave(dt);
		if (tch && (tch->t += dt) > tch->d) tch.reset();
		plant(dt, !act || act->e->k == "kick" || act->e->k == "head");
		down(dt);
		std::memcpy(was, foot, sizeof was);
		const auto l = joint(16), r = joint(20);
		for (int k = 0; k < 3; k++) {
			foot[k] = float(l[k]);
			foot[3 + k] = float(r[k]);
		}
		lastdt = lastdt < 0 ? 0 : dt;
	}
	static void aim(const Moves &D, int b, const double *d, float *o) {
		double r[3], l = 0, m = 0;
		for (int i = 0; i < 3; i++) {
			r[i] = double(D.bind[b + 1][i]) - double(D.bind[b][i]);
			l += r[i] * r[i];
			m += d[i] * d[i];
		}
		l = std::sqrt(l);
		m = std::sqrt(m);
		const double u[3] = {r[0] / l, r[1] / l, r[2] / l}, w[3] = {d[0] / m, d[1] / m, d[2] / m};
		o[0] = float(1 + u[0] * w[0] + u[1] * w[1] + u[2] * w[2]);
		o[1] = float(u[1] * w[2] - u[2] * w[1]);
		o[2] = float(u[2] * w[0] - u[0] * w[2]);
		o[3] = float(u[0] * w[1] - u[1] * w[0]);
		qn(o);
	}
	// arms: out like an aeroplane, up, card, hold the ball, over the head for a throw-in, throw. They swing from one to the next
	void wave(double dt) {
		armk += ((arms ? 1 : 0) - armk) * (1 - std::exp(-dt * (arms ? 9 : act ? 16 : 6)));
		if (arms) armw = arms;
		if (armk < .01 || !armw) return;
		const ArmPose &A = ARM[armw];
		float W[32], T[4];
		float *N = armn;
		const double r = 1 - std::exp(-dt * (armw == A_THROW ? 20 : 12));
		for (int s = 0; s < 2; s++) {
			if (!A.on[s]) continue;
			const int c = s ? 10 : 6;
			std::memcpy(W, q, 16);
			qm(W + 4, W, q + 4);
			qm(W + 8, W + 4, q + 8);
			qm(W + 12, W + 8, q + 12);
			qm(W + 16, W + 12, q + c * 4);
			for (int j = 0; j < 2; j++) {
				const int b = c + 1 + j, o = 20 + j * 4, p = j ? 20 : 16, m = (s * 2 + j) * 4;
				aim(*D, b, A.d[s][j], T);
				if ((N[m] == 0 && N[m + 1] == 0 && N[m + 2] == 0 && N[m + 3] == 0) || armk < .12)
					std::memcpy(N + m, T, 16);
				else {
					const double g = qdot(N + m, T) < 0 ? -r : r;
					for (int k = 0; k < 4; k++) N[m + k] = float(double(N[m + k]) * (1 - r) + double(T[k]) * g);
					qn(N + m);
				}
				qm(W + 28, W + p, q + b * 4);
				const double u = qdot(W + 28, N + m) < 0 ? -armk : armk;
				for (int k = 0; k < 4; k++) W[o + k] = float(double(W[28 + k]) * (1 - armk) + double(N[m + k]) * u);
				qn(W + o);
				qc(q + b * 4, W + p, W + o);
				qn(q + b * 4);
			}
		}
	}
	bool lookAt(double &lx, double &ly, double &lz) const;
	// eyes on the ball
	void head(double dt) {
		double ty = 0, tp = 0, lx, ly, lz;
		if (look.kind != Look::NONE && (!act || act->e->k == "mood") && lookAt(lx, ly, lz)) {
			const double dx = lx - x, dz = lz - z, d = std::hypot(dx, dz);
			if (d > .6) {
				const double y = wrap(std::atan2(dx, dz) - yaw);
				if (std::fabs(y) < 2.3) ty = std::max(-.80, std::min(.80, y - twist));
				tp = std::max(look.up ? -.62 : -.35, std::min(.45, std::atan2(1.6 - ly, d) - .08));
			}
		}
		const double k = 1 - std::exp(-dt * (std::hypot(vx, vz) < .5 ? 3 : 5));
		lyaw += (ty - lyaw) * k;
		lpit += (tp - lpit) * k;
		if (std::fabs(lyaw) + std::fabs(lpit) + std::fabs(roll) < .01) return;
		// turn neck and head in the player's own frame
		float W[24], q4[4], r4[4], T[8];
		std::memcpy(W, q, 16);
		for (int b = 1; b < 4; b++) qm(W + b * 4, W + (b - 1) * 4, q + b * 4);
		const double S[2][3] = {{4, 3, .38}, {5, 4, .62}};
		for (const auto &e : S) {
			const int b = int(e[0]), p = int(e[1]);
			qm(W + b * 4, W + p * 4, q + b * 4);
			const double a = lyaw * e[2] / 2, g = lpit * e[2] / 2, cc = std::cos(lyaw), ss = std::sin(lyaw);
			q4[0] = float(std::cos(a));
			q4[1] = 0;
			q4[2] = float(std::sin(a));
			q4[3] = 0;
			r4[0] = float(std::cos(g));
			r4[1] = float(std::sin(g) * cc);
			r4[2] = 0;
			r4[3] = float(-std::sin(g) * ss);
			qm(T + 4, q4, r4);
			const double up = roll * .62 * e[2] / 2; // the head stays upright when he leans into a bend
			q4[0] = float(std::cos(up));
			q4[1] = q4[2] = 0;
			q4[3] = float(std::sin(up));
			qm(T, q4, T + 4);
			qm(T + 4, T, W + b * 4);
			std::memcpy(W + b * 4, T + 4, 16);
			qc(q + b * 4, W + p * 4, W + b * 4);
			qn(q + b * 4);
		}
	}
	// a joint's place in the stadium, or the place of the point p that is fixed to it: 0,0,1 of the head = a metre in front of his face
	std::array<double, 3> joint(int b, const double *p = nullptr) const {
		int ch[8], n = 0;
		for (int k = b; k >= 0; k = PAR[k]) ch[n++] = k;
		float W[4], V[4], v3[3];
		std::memcpy(W, q, 16);
		double X = h[0], Y = h[1], Z = h[2];
		for (int k = n - 2; k >= 0; k--) {
			const int j = ch[k];
			qv(v3, W, D->off[j * 3], D->off[j * 3 + 1], D->off[j * 3 + 2]);
			X += v3[0];
			Y += v3[1];
			Z += v3[2];
			qm(V, W, q + j * 4);
			std::memcpy(W, V, 16);
		}
		if (p) {
			qv(v3, W, p[0], p[1], p[2]);
			X += v3[0];
			Y += v3[1];
			Z += v3[2];
		}
		const double c = std::cos(yaw), s = std::sin(yaw);
		return {x + X * c + Z * s, Y, z - X * s + Z * c};
	}
	// how long until his double step has gone on by this much
	double after(double much) const {
		double x_ = 0, t_ = 0;
		while (x_ < much && t_ < 2.5) {
			const double p_ = D->pace(style, rv, ph + x_) * quick;
			if (x_ + p_ * .01 >= much) return t_ + (much - x_) / p_;
			x_ += p_ * .01;
			t_ += .01;
		}
		return t_;
	}
	static constexpr double REACH = .36; // at this point of his double step the right foot is low in front of him: there it meets a ball. The left one half a double step later
	double until(int side) const { // seconds until this foot is there: 0 left, 1 right
		const double a = REACH + (side ? 0 : .5) - ph;
		return after(a - std::floor(a));
	}
	// a foot goes to the ball: x, y, z in the stadium, there after `at` seconds and back again after d. The foot that is low and near does it
	void touch(double X, double Y, double Z, double d, double at, int side = -1) {
		if (side >= 0) {
			tch = Touch{X, Y, Z, 0, d, at, side};
			return;
		}
		const int cn = stands();
		int best = -1;
		double k = .72;
		for (int sd = 0; sd < 2; sd++) {
			const auto j = joint(17 + sd * 4);
			const int bit = sd ? 2 : 1;
			const double e = std::hypot(j[0] + vx * at - X, j[2] + vz * at - Z) + j[1] * .7 + (cn & bit ? .12 : 0);
			if (e < k) {
				k = e;
				best = sd;
			}
		}
		if (best >= 0) tch = Touch{X, Y, Z, 0, d, at, best};
	}
	// a standing foot stays where it stands
	void plant(double dt, bool hold) {
		const int cn = stands();
		const double c = std::cos(yaw), s = std::sin(yaw);
		float W[20], P[15], v3[3];
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4, bit = sd ? 2 : 1;
			const bool on = hold && (cn & bit);
			Lock &L = lk[sd];
			chain(st, W, P);
			double X = P[9], Y = P[10], Z = P[11];
			// a leaning man still puts his foot flat on the grass
			L.flat += ((on ? 1 : 0) - L.flat) * (1 - std::exp(-dt * 22));
			const bool tilt = L.flat > .02 && std::fabs(pitch) + std::fabs(roll) > .01;
			if (tilt) {
				float t[4], u[4] = {lean[0], float(-lean[1] * L.flat), float(-lean[2] * L.flat), float(-lean[3] * L.flat)};
				qn(u);
				qm(t, u, W + 12); // the foot
				std::memcpy(W + 12, t, 16);
				qv(v3, W + 12, D->off[(st + 3) * 3], D->off[(st + 3) * 3 + 1], D->off[(st + 3) * 3 + 2]);
				for (int k = 0; k < 3; k++) P[9 + k] = P[6 + k] + v3[k];
				X = P[9];
				Y = P[10];
				Z = P[11];
				qc(q + (st + 2) * 4, W + 8, W + 12);
				qn(q + (st + 2) * 4);
			}
			const double wx = x + X * c + Z * s, wz = z - X * s + Z * c; // toe on the ground, in the stadium
			if (on) {
				if (!L.on) {
					L.on = true;
					L.x = wx + L.ox;
					L.z = wz + L.oz;
				}
				const double d = std::hypot(L.x - wx, L.z - wz);
				L.ox = L.x - wx;
				L.oz = L.z - wz;
				if (d > .24) L.on = false;
			} else if (L.on)
				L.on = false;
			if (!L.on) {
				const double e = std::exp(-dt * (run ? 11 + 2.2 * std::max(0.0, rv - 3) : 11)); // the faster he runs, the sooner the foot is free
				L.ox *= e;
				L.oz *= e;
			}
			double ax_ = 0, az_ = 0, ay_ = 0, w = 0;
			const double rest = D->bind[17][1];
			if (tch && tch->sd == sd) { // where the ball is, seen from the toe
				const Touch &H = *tch;
				const double u = H.t < H.at ? H.t / H.at : std::max(0.0, 1 - (H.t - H.at) / (H.d - H.at));
				w = u * u * (3 - 2 * u);
				const double ex = H.x - wx - L.ox, ez = H.z - wz - L.oz, l = std::hypot(ex, ez), r = l > .1 ? std::min(l - .09, run ? .42 : .56) / l : 0;
				ax_ = ex * r * w;
				az_ = ez * r * w;
				ay_ = std::max(-.22, std::max(.05, H.y - .02) - (double(P[10]) - rest)) * w;
				if (w > .3) L.on = false;
			}
			const double e = 1 - std::exp(-dt * (w > 0 ? 38 : 20));
			L.tx += (ax_ - L.tx) * e;
			L.ty += (ay_ - L.ty) * e;
			L.tz += (az_ - L.tz) * e;
			// the standing foot touches the grass, the other one stays above it
			const double gap = rest - double(P[10]), low_ = run && on && w < .05 ? cl(gap, -.16, .2) : std::max(0.0, gap);
			L.gy += (low_ - L.gy) * (1 - std::exp(-dt * 40));
			const double gx_ = L.ox + L.tx, gz_ = L.oz + L.tz, up = L.ty + (run ? L.gy : 0), dx = gx_ * c - gz_ * s, dz = gx_ * s + gz_ * c, lo = double(P[10]) + up - rest, soft_ = .003 + .024 * (1 - L.flat), dy = (lo < -soft_ ? -lo : lo < soft_ ? (soft_ - lo) * (soft_ - lo) / (4 * soft_) : 0) + up; // it meets the grass softly
			// the body goes on over the standing foot: before the leg is stretched the heel comes up and he rolls over his toes
			double want_ = 0, tx_ = P[6] + dx, ty_ = P[7] + dy, tz_ = P[8] + dz;
			if (run && on && w < .05) {
				const double full = .968 * (std::hypot(std::hypot(P[3] - P[0], P[4] - P[1]), P[5] - P[2]) + std::hypot(std::hypot(P[6] - P[3], P[7] - P[4]), P[8] - P[5]));
				const double fx = P[6] - P[9], fy = P[7] - P[10], fz = P[8] - P[11];
				for (; want_ < 1.05; want_ += .03) {
					const double cs = std::cos(want_), sn = std::sin(want_), hx = tx_ - fx + fx - P[0], hy = ty_ - fy + (fy * cs - fz * sn) - P[1], hz = tz_ - fz + (fy * sn + fz * cs) - P[2];
					if (hx * hx + hy * hy + hz * hz <= full * full) break;
				}
			}
			L.roll += (want_ - L.roll) * (1 - std::exp(-dt * (want_ > L.roll ? 30 : 12)));
			if (L.roll > .004) {
				const double cs = std::cos(L.roll), sn = std::sin(L.roll), fy = P[7] - P[10], fz = P[8] - P[11];
				if (on) {
					ty_ += fy * cs - fz * sn - fy;
					tz_ += fy * sn + fz * cs - fz;
				}
				const float r_[4] = {float(std::cos(L.roll / 2)), float(std::sin(L.roll / 2)), 0, 0};
				float t[4];
				qm(t, r_, W + 12);
				std::memcpy(W + 12, t, 16);
			} else if (std::fabs(dx) + std::fabs(dz) + std::fabs(dy) < .002)
				continue;
			reach(W, P, st, tx_, ty_, tz_); // bend hip and knee so the ankle moves by that much
		}
	}
	void reach(const float *W, const float *P, int st, double tx, double ty, double tz, double front = 0) { // front: a nearly straight knee bends forward
		const double hx = P[0], hy = P[1], hz = P[2], kx = P[3], ky = P[4], kz = P[5], ax_ = P[6], ay_ = P[7], az_ = P[8];
		auto len = [](double a, double b, double c) { return std::sqrt(a * a + b * b + c * c); };
		const double l1 = len(kx - hx, ky - hy, kz - hz), l2 = len(ax_ - kx, ay_ - ky, az_ - kz), mx = (l1 + l2) * .9985;
		double ex = tx - hx, ey = ty - hy, ez = tz - hz, d = len(ex, ey, ez);
		if (run && !act) { // a leg is never thrown out dead straight: the last bit comes slower and slower
			const double a = .955 * (l1 + l2), rest = mx - a;
			if (d > a) {
				const double to = a + rest * (1 - std::exp(-(d - a) / rest));
				ex *= to / d;
				ey *= to / d;
				ez *= to / d;
				d = to;
			}
		}
		if (d > mx) {
			ex *= mx / d;
			ey *= mx / d;
			ez *= mx / d;
			d = mx;
		}
		const double d0 = len(ax_ - hx, ay_ - hy, az_ - hz);
		auto ang = [](double a, double b, double c) { return std::acos(std::max(-1.0, std::min(1.0, (a * a + b * b - c * c) / (2 * a * b)))); };
		const double u[3] = {kx - hx, ky - hy, kz - hz}, v[3] = {ax_ - kx, ay_ - ky, az_ - kz};
		double nn[3] = {u[1] * v[2] - u[2] * v[1] + front * l1 * l2, u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]}, ln = len(nn[0], nn[1], nn[2]);
		if (ln < 1e-5) {
			nn[0] = 1;
			nn[1] = nn[2] = 0;
			ln = 1;
		}
		for (double &k : nn) k /= ln;
		const double k0 = ang(l1, l2, d0), k1 = ang(l1, l2, d), h0 = ang(l1, d0, l2), h1 = ang(l1, d, l2);
		float T[20], v3[3];
		auto turn = [&](double a) {
			const double s = std::sin(a / 2);
			T[0] = float(std::cos(a / 2));
			for (int i = 0; i < 3; i++) T[i + 1] = float(nn[i] * s);
		};
		turn(h0 - h1); // thigh in the plane of the leg
		qm(T + 4, T, W + 4);
		turn((h0 - h1) + (k0 - k1));
		qm(T + 8, T, W + 8);
		// swing the whole leg so the ankle lies on the line to the target
		qv(v3, T + 4, D->off[(st + 1) * 3], D->off[(st + 1) * 3 + 1], D->off[(st + 1) * 3 + 2]);
		double mxx = v3[0], my = v3[1], mz = v3[2];
		qv(v3, T + 8, D->off[(st + 2) * 3], D->off[(st + 2) * 3 + 1], D->off[(st + 2) * 3 + 2]);
		mxx += v3[0];
		my += v3[1];
		mz += v3[2];
		const double lm = len(mxx, my, mz);
		T[0] = float(lm * d + mxx * ex + my * ey + mz * ez);
		T[1] = float(my * ez - mz * ey);
		T[2] = float(mz * ex - mxx * ez);
		T[3] = float(mxx * ey - my * ex);
		qn(T);
		qm(T + 12, T, T + 4);
		qm(T + 16, T, T + 8);
		qc(q + st * 4, W, T + 12);
		qc(q + (st + 1) * 4, T + 12, T + 16);
		qc(q + (st + 2) * 4, T + 16, W + 12);
		qn(q + st * 4);
		qn(q + (st + 1) * 4);
		qn(q + (st + 2) * 4);
	}
};

inline bool Mover::lookAt(double &lx, double &ly, double &lz) const {
	if (look.kind == Look::POINT) {
		lx = *look.px;
		ly = look.py ? *look.py : 0;
		lz = *look.pz;
		return true;
	}
	if (look.kind == Look::MAN && look.m) {
		lx = look.m->x + std::sin(look.m->yaw) * look.far;
		lz = look.m->z + std::cos(look.m->yaw) * look.far;
		ly = look.y;
		return true;
	}
	return false;
}

} // namespace pm
