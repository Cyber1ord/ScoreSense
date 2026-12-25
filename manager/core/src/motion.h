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
	std::string n, k; // name and kind: go, kick, dive, slide, fall, air, mood
	int a = 0, l = 0, hit = -1, foot = 0;
	double dir = 0, ball[2] = {0, 0};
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
	std::vector<const Clip *> kick, dive, slide;

	const Clip *find(const char *name) const {
		for (const Clip &c : list)
			if (c.n == name) return &c;
		return nullptr;
	}

	bool load(const uint8_t *d, size_t len) {
		const uint8_t *p = d;
		auto i32 = [&] { int32_t v; std::memcpy(&v, p, 4); p += 4; return v; };
		auto f32 = [&] { float v; std::memcpy(&v, p, 4); p += 4; return v; };
		if (len < 12 || i32() != 0x314d4d50) return false; // "PMM1"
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
			double v[3];
			std::memcpy(v, p, 24);
			p += 24;
			c.dir = v[0];
			c.ball[0] = v[1];
			c.ball[1] = v[2];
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
		}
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

enum Arms : uint8_t { A_NONE, A_OUT, A_UP, A_ONE, A_CARD, A_HOLD, A_GUARD, A_OVER, A_THROW, A_CATCH, A_BACK, A_BOWL };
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
	{{true, true}, {{{.8, -.75, .45}, {.35, -.05, 1}}, {{-.8, -.75, .45}, {-.35, -.05, 1}}}},
	{{true, true}, {{{.42, .9, .12}, {-.42, .35, -.85}}, {{-.42, .9, .12}, {.42, .35, -.85}}}},
	{{true, true}, {{{.3, .62, .72}, {-.12, .25, .96}}, {{-.3, .62, .72}, {.12, .25, .96}}}},
	{{true, true}, {{{.4, -.1, .9}, {-.35, .15, .93}}, {{-.4, -.1, .9}, {.35, .15, .93}}}},
	{{true, true}, {{{.6, -.2, .8}, {.2, .1, .98}}, {{-.8, .35, -.5}, {-.35, .85, -.4}}}},
	{{true, true}, {{{.7, -.7, .1}, {.3, -.5, .8}}, {{-.3, .75, .6}, {.02, .45, .9}}}}};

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
	struct Lock {
		bool on = false;
		double x = 0, z = 0, ox = 0, oz = 0, tx = 0, ty = 0, tz = 0;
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
		const double yy = damp(.24) / 2, d = wrap(syaw - gyaw), j = sw + d * yy, ey = neg(yy * dt);
		r[6] = gyaw + ey * (d + j * dt);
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
	void vel(double f_, int m, int z_, float *o) const {
		float Qs[88], Qt[88], H1[3], q4[4];
		const double a = std::max(double(clip->a), std::min(f_, z_ - 1.01));
		D->pose(a, m, z_, Qs, H1);
		D->pose(a + .99, m, z_, Qt, H1);
		for (int b = 0; b < NB; b++) {
			qc(q4, Qs + b * 4, Qt + b * 4);
			if (q4[0] < 0)
				for (float &v : q4) v = -v;
			logq(o + b * 3, q4);
			for (int k = 0; k < 3; k++) o[b * 3 + k] *= FPS;
		}
	}
	// change to another recorded moment without a jump: carry the difference over and let it fade
	void go(double f_, int m) {
		float V[66], U[66], h0[6], Qa[88], Qb[88], Qs[88], Ha[3], Hb[3], q4[4], r4[4];
		const int z_ = end();
		base(f, mir, z_, Qa, Ha);
		for (int k = 0; k < 3; k++) h0[k] = Ha[k];
		D->pose(std::min(f + .99, z_ - 1.0), mir, z_, Qs, Hb);
		for (int k = 0; k < 3; k++) h0[3 + k] = float((double(Hb[k]) - double(h0[k])) * FPS);
		vel(f, mir, z_, V);
		start(f_, m);
		soft.reset();
		const int y = end();
		D->pose(f_, m, y, Qb, Ha);
		const double hx = Ha[0], hy = Ha[1], hz = Ha[2];
		D->pose(std::min(f_ + .99, y - 1.0), m, y, Qs, Hb);
		vel(f_, m, y, U);
		oh[0] = float(double(oh[0]) + (double(h0[0]) - hx));
		oh[1] = float(double(oh[1]) + (double(h0[1]) - hy));
		oh[2] = float(double(oh[2]) + (double(h0[2]) - hz));
		oh[3] = float(double(oh[3]) + (double(h0[3]) - (double(Hb[0]) - hx) * FPS));
		oh[4] = float(double(oh[4]) + (double(h0[4]) - (double(Hb[1]) - hy) * FPS));
		oh[5] = float(double(oh[5]) + (double(h0[5]) - (double(Hb[2]) - hz) * FPS));
		for (int b = 0; b < NB; b++) {
			const int o = b * 3;
			expq(q4, or_[o], or_[o + 1], or_[o + 2]);
			qm(r4, Qa + b * 4, q4);
			qc(q4, Qb + b * 4, r4);
			logq(or_ + o, q4);
			for (int k = 0; k < 3; k++) ov[o + k] = float(double(ov[o + k]) + (double(V[o + k]) - double(U[o + k])));
		}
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
		Q[6] = Q[9] = Q[12] = float(vx * c - vz * s);
		Q[8] = Q[11] = Q[14] = float(vx * s + vz * c);
		for (int k = 0; k < 15; k++) Q[k] = float((double(Q[k]) - double(D->mean[k])) * double(D->w[k]));
	}
	void seek(bool force) {
		float Q[NF];
		const int n = D->n, i = int(std::min(std::floor(f), double(end() - 1))) + (mir ? n : 0);
		double cost = 1e9;
		int cur = -1;
		if (!force && clip->k == "go" && f < end() - HB && D->ok[i % n] && (low || !(D->con[i % n] & 8))) cur = i;
		if (clip->k == "go")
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
		seek(true);
	}
	void step(double dt) {
		const int i = int(std::min(std::floor(f), double(end() - 1)));
		const double sg = mir ? -1 : 1, n = rate * dt;
		const std::vector<float> &r = D->r;
		double ux = r[i * 3] * sg, uz = r[i * 3 + 1], w = r[i * 3 + 2] * sg;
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
			const bool rest = gx == 0 && gz == 0 && std::hypot(vx, vz) < .06 && std::fabs(wrap(gyaw - yaw)) < .2 && clip->n.compare(0, 6, "m_idle") == 0 && f < end() - 3;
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
		}
		shape(dt);
	}
	void shape(double dt) {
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
		head(dt);
		wave(dt);
		if (tch && (tch->t += dt) > tch->d) tch.reset();
		plant(dt, !act || act->e->k == "kick");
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
		armk += ((arms ? 1 : 0) - armk) * (1 - std::exp(-dt * (arms ? 9 : 6)));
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
				if (std::fabs(y) < 2.3) ty = std::max(-1.05, std::min(1.05, y));
				tp = std::max(look.up ? -.62 : -.35, std::min(.45, std::atan2(1.6 - ly, d) - .08));
			}
		}
		const double k = 1 - std::exp(-dt * 5);
		lyaw += (ty - lyaw) * k;
		lpit += (tp - lpit) * k;
		if (std::fabs(lyaw) + std::fabs(lpit) < .01) return;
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
			qm(T, q4, r4);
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
	// a foot goes to the ball: x, y, z in the stadium, there after `at` seconds and back again after d. The foot that is low and near does it
	void touch(double X, double Y, double Z, double d, double at) {
		const int i = int(std::min(std::floor(f), double(end() - 1))), cn = D->con[i];
		int best = -1;
		double k = .72;
		for (int sd = 0; sd < 2; sd++) {
			const auto j = joint(17 + sd * 4);
			const int bit = (mir ? 1 - sd : sd) ? 2 : 1;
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
		const int i = int(std::min(std::floor(f), double(end() - 1))), cn = D->con[i];
		const double c = std::cos(yaw), s = std::sin(yaw);
		float W[20], P[15], v3[3];
		for (int sd = 0; sd < 2; sd++) {
			const int st = 14 + sd * 4, bit = (mir ? 1 - sd : sd) ? 2 : 1;
			const bool on = hold && (cn & bit);
			Lock &L = lk[sd];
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
				const double e = std::exp(-dt * 11);
				L.ox *= e;
				L.oz *= e;
			}
			double ax_ = 0, az_ = 0, ay_ = 0, w = 0;
			const double rest = D->bind[17][1];
			if (tch && tch->sd == sd) { // where the ball is, seen from the toe
				const Touch &H = *tch;
				const double u = H.t < H.at ? H.t / H.at : std::max(0.0, 1 - (H.t - H.at) / (H.d - H.at));
				w = u * u * (3 - 2 * u);
				const double ex = H.x - wx - L.ox, ez = H.z - wz - L.oz, l = std::hypot(ex, ez), r = l > .1 ? std::min(l - .09, .34) / l : 0;
				ax_ = ex * r * w;
				az_ = ez * r * w;
				ay_ = std::max(-.22, std::max(.05, H.y - .02) - (double(P[10]) - rest)) * w;
				if (w > .3) L.on = false;
			}
			const double e = 1 - std::exp(-dt * (w > 0 ? 38 : 20));
			L.tx += (ax_ - L.tx) * e;
			L.ty += (ay_ - L.ty) * e;
			L.tz += (az_ - L.tz) * e;
			const double gx_ = L.ox + L.tx, gz_ = L.oz + L.tz, up = L.ty, dx = gx_ * c - gz_ * s, dz = gx_ * s + gz_ * c, lo = double(P[10]) + up - rest, dy = (lo < 0 ? -lo : 0) + up;
			if (std::fabs(dx) + std::fabs(dz) + dy < .002) continue;
			reach(W, P, st, P[6] + dx, P[7] + dy, P[8] + dz); // bend hip and knee so the ankle moves by that much
		}
	}
	void reach(const float *W, const float *P, int st, double tx, double ty, double tz) {
		const double hx = P[0], hy = P[1], hz = P[2], kx = P[3], ky = P[4], kz = P[5], ax_ = P[6], ay_ = P[7], az_ = P[8];
		auto len = [](double a, double b, double c) { return std::sqrt(a * a + b * b + c * c); };
		const double l1 = len(kx - hx, ky - hy, kz - hz), l2 = len(ax_ - kx, ay_ - ky, az_ - kz), mx = (l1 + l2) * .9985;
		double ex = tx - hx, ey = ty - hy, ez = tz - hz, d = len(ex, ey, ez);
		if (d > mx) {
			ex *= mx / d;
			ey *= mx / d;
			ez *= mx / d;
			d = mx;
		}
		const double d0 = len(ax_ - hx, ay_ - hy, az_ - hz);
		auto ang = [](double a, double b, double c) { return std::acos(std::max(-1.0, std::min(1.0, (a * a + b * b - c * c) / (2 * a * b)))); };
		const double u[3] = {kx - hx, ky - hy, kz - hz}, v[3] = {ax_ - kx, ay_ - ky, az_ - kz};
		double nn[3] = {u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]}, ln = len(nn[0], nn[1], nn[2]);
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
