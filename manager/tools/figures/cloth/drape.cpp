// Lets a shirt and a pair of shorts fall over a moving body until they hang still (small steps, one round each: XPBD).
// drape IN OUT [name=value ...]
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
#include <string>
#include <algorithm>
#include <map>
#include <chrono>
using std::vector;
typedef double R;
struct V { R x, y, z; };
static inline V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V operator*(V a, R s) { return {a.x * s, a.y * s, a.z * s}; }
static inline R dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline R len(V a) { return std::sqrt(dot(a, a)); }
static inline V unit(V a) { R l = len(a); return l > 1e-15 ? a * (1 / l) : V{0, 1, 0}; }
struct T3 { int a, b, c; };
struct Edge { int a, b; R rest; };
struct Bend { int v[4]; R k[4], comp; };

static V nearest(V p, V a, V b, V c, R &u, R &v, R &w) { // closest point of a triangle (Ericson)
	V ab = b - a, ac = c - a, ap = p - a;
	R d1 = dot(ab, ap), d2 = dot(ac, ap);
	if (d1 <= 0 && d2 <= 0) { u = 1; v = w = 0; return a; }
	V bp = p - b; R d3 = dot(ab, bp), d4 = dot(ac, bp);
	if (d3 >= 0 && d4 <= d3) { v = 1; u = w = 0; return b; }
	R vc = d1 * d4 - d3 * d2;
	if (vc <= 0 && d1 >= 0 && d3 <= 0) { v = d1 / (d1 - d3); u = 1 - v; w = 0; return a + ab * v; }
	V cp = p - c; R d5 = dot(ab, cp), d6 = dot(ac, cp);
	if (d6 >= 0 && d5 <= d6) { w = 1; u = v = 0; return c; }
	R vb = d5 * d2 - d1 * d6;
	if (vb <= 0 && d2 >= 0 && d6 <= 0) { w = d2 / (d2 - d6); u = 1 - w; v = 0; return a + ac * w; }
	R va = d3 * d6 - d5 * d4;
	if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { w = (d4 - d3) / ((d4 - d3) + (d5 - d6)); v = 1 - w; u = 0; return b + (c - b) * w; }
	R den = 1 / (va + vb + vc); v = vb * den; w = vc * den; u = 1 - v - w; return a + ab * v + ac * w;
}

// a surface something else lies on: it knows its outer side
struct Layer {
	vector<T3> t; vector<int> kind; const V *p = nullptr; int n = 0;
	vector<V> nor; vector<int> start, list; // triangles around each point
	void link() {
		start.assign(n + 1, 0);
		for (auto &q : t) { start[q.a + 1]++; start[q.b + 1]++; start[q.c + 1]++; }
		for (int i = 0; i < n; i++) start[i + 1] += start[i];
		list.resize(start[n]); vector<int> at(start.begin(), start.end() - 1);
		for (int k = 0; k < int(t.size()); k++) { list[at[t[k].a]++] = k; list[at[t[k].b]++] = k; list[at[t[k].c]++] = k; }
		nor.assign(n, V{0, 0, 0});
	}
	void normals() {
		std::fill(nor.begin(), nor.end(), V{0, 0, 0});
		for (auto &q : t) { V m = cross(p[q.b] - p[q.a], p[q.c] - p[q.a]); nor[q.a] = nor[q.a] + m; nor[q.b] = nor[q.b] + m; nor[q.c] = nor[q.c] + m; }
		for (auto &m : nor) m = unit(m);
	}
	R dist(int k, V x) const { R u, v, w; V c = nearest(x, p[t[k].a], p[t[k].b], p[t[k].c], u, v, w); return dot(x - c, x - c); }
	int all(V x, int mask) const { int best = -1; R d = 1e9; for (int k = 0; k < int(t.size()); k++) if (kind[k] & mask) { R e = dist(k, x); if (e < d) { d = e; best = k; } } return best; }
	int walk(int k, V x, int mask) const { // downhill from the last one
		if (k < 0) return k;
		R d = dist(k, x);
		for (int step = 0; step < 40; step++) {
			int old = k;
			for (int i : {t[old].a, t[old].b, t[old].c}) for (int j = start[i]; j < start[i + 1]; j++) { int o = list[j]; if (o != old && (kind[o] & mask)) { R e = dist(o, x); if (e < d - 1e-15) { d = e; k = o; } } }
			if (k == old) break;
		}
		return k;
	}
};

template <class A> static void rd(FILE *f, vector<A> &v, size_t n) { v.resize(n); if (fread(v.data(), sizeof(A), n, f) != n) { puts("short file"); exit(1); } }

int main(int c, char **a) {
	std::map<std::string, R> o = {{"sub", 20}, {"rho", .15}, {"stretch", .002}, {"bend", 6e-6}, {"mu", .25}, {"thick", .0025}, {"over", .0030}, {"settle", 70}, {"g", 9.81}, {"drag", 1.5}, {"look", 4}, {"shrink", 1.0}};
	for (int i = 3; i < c; i++) { std::string s = a[i]; size_t e = s.find('='); if (e != std::string::npos) o[s.substr(0, e)] = atof(s.c_str() + e + 1); }
	FILE *f = fopen(a[1], "rb"); vector<int32_t> h; rd(f, h, 6); // points, triangles, pinned, body points, body triangles, frames
	int nV = h[0], nT = h[1], nP = h[2], nB = h[3], nBT = h[4], nF = h[5];
	vector<float> rest, body, pins, firm; vector<int32_t> tri, kind, pin, btri, bkind, free_;
	rd(f, rest, nV * 3); rd(f, tri, nT * 3); rd(f, kind, nV); rd(f, firm, nV); rd(f, free_, nV); rd(f, pin, nP); rd(f, pins, size_t(nF) * nP * 3); rd(f, btri, nBT * 3); rd(f, bkind, nBT); rd(f, body, size_t(nF) * nB * 3); fclose(f);
	vector<V> x(nV), prev(nV), v(nV, V{0, 0, 0}), r0(nV); vector<R> w(nV, 0), area(nV, 0);
	for (int i = 0; i < nV; i++) r0[i] = x[i] = V{rest[i * 3], rest[i * 3 + 1], rest[i * 3 + 2]};
	vector<T3> t(nT); for (int k = 0; k < nT; k++) t[k] = {tri[k * 3], tri[k * 3 + 1], tri[k * 3 + 2]};
	for (auto &q : t) { R A = len(cross(r0[q.b] - r0[q.a], r0[q.c] - r0[q.a])) / 2; area[q.a] += A / 3; area[q.b] += A / 3; area[q.c] += A / 3; }
	for (int i = 0; i < nV; i++) w[i] = 1 / (o["rho"] * std::max(area[i], 1e-7));
	for (int i : pin) w[i] = 0;
	// threads and folds
	std::map<std::pair<int, int>, vector<int>> em;
	for (auto &q : t) { int s[3] = {q.a, q.b, q.c}; for (int k = 0; k < 3; k++) { int i = s[k], j = s[(k + 1) % 3], l = s[(k + 2) % 3]; em[{std::min(i, j), std::max(i, j)}].push_back(l); } }
	vector<Edge> E; vector<Bend> F;
	for (auto &q : em) {
		int i = q.first.first, j = q.first.second; E.push_back({i, j, len(r0[i] - r0[j]) * o["shrink"]});
		if (q.second.size() == 2) {
			int k = q.second[0], l = q.second[1]; V e0 = r0[j] - r0[i], e1 = r0[k] - r0[i], e2 = r0[l] - r0[i], e3 = r0[k] - r0[j], e4 = r0[l] - r0[j];
			auto cot = [](V p, V s) { return dot(p, s) / std::max(len(cross(p, s)), 1e-12); };
			R c1 = cot(e0, e1), c2 = cot(e0, e2), c3 = cot(e0 * -1, e3), c4 = cot(e0 * -1, e4), A = (len(cross(e0, e1)) + len(cross(e0, e2))) / 2;
			R B = o["bend"] * (firm[i] + firm[j]) / 2;
			Bend b = {{i, j, k, l}, {c3 + c4, c1 + c2, -c1 - c3, -c2 - c4}, A / (3 * B)}; if (A > 1e-9 && fabs(b.k[0]) < 60 && fabs(b.k[1]) < 60 && fabs(b.k[2]) < 60 && fabs(b.k[3]) < 60) F.push_back(b);
		}
	}
	// in an order that runs through the cloth in turn, so that no side is favoured
	{ uint32_t s = 7; auto mix = [&](size_t n) { s = s * 1664525u + 1013904223u; return size_t(s >> 8) % n; }; for (size_t i = E.size() - 1; i > 0; i--) std::swap(E[i], E[mix(i + 1)]); for (size_t i = F.size() - 1; i > 0; i--) std::swap(F[i], F[mix(i + 1)]); }
	// what lies under what
	Layer B; B.n = nB; vector<V> bp(nB), bold(nB); B.p = bp.data(); B.t.resize(nBT); B.kind.assign(bkind.begin(), bkind.end()); for (int k = 0; k < nBT; k++) B.t[k] = {btri[k * 3], btri[k * 3 + 1], btri[k * 3 + 2]};
	Layer S, H; S.n = H.n = nV; S.p = H.p = x.data();
	for (auto &q : t) { int k = kind[q.a] == 2 || kind[q.b] == 2 || kind[q.c] == 2 ? 2 : kind[q.a]; if (k == 1) { S.t.push_back(q); S.kind.push_back(1); } if (k == 3) { H.t.push_back(q); H.kind.push_back(1); } }
	auto bodyat = [&](R fr) { fr = std::min(std::max(fr, 0.), R(nF - 1)); int i = std::min(int(fr), nF - 2); R u = fr - i; if (nF == 1) { i = 0; u = 0; } const float *p = &body[size_t(i) * nB * 3], *q = nF > 1 ? p + nB * 3 : p; for (int k = 0; k < nB; k++) bp[k] = V{p[k * 3] + (q[k * 3] - p[k * 3]) * u, p[k * 3 + 1] + (q[k * 3 + 1] - p[k * 3 + 1]) * u, p[k * 3 + 2] + (q[k * 3 + 2] - p[k * 3 + 2]) * u}; };
	bodyat(0); B.link(); B.normals(); S.link(); H.link(); S.normals(); H.normals();
	auto t0 = std::chrono::steady_clock::now(); auto secs = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
	vector<int> cb(nV, -1), cs(nV, -1), ch(nV, -1);
	const int MASK[4] = {7, 1 | 4, 2, 4 | 1}; // shirt: trunk; sleeve: arm; shorts: hips and legs
	#pragma omp parallel for schedule(dynamic, 64)
	for (int i = 0; i < nV; i++) { cb[i] = B.all(x[i], MASK[kind[i]]); if (kind[i] == 2 && free_[i]) cs[i] = S.t.empty() ? -1 : S.all(x[i], 1); if (kind[i] == 1 && x[i].y < 1.02) ch[i] = H.t.empty() ? -1 : H.all(x[i], 1); }
	printf("%d points, %zu threads, %zu folds, body %d, %d frames, %.1f s to begin\n", nV, E.size(), F.size(), nB, nF, secs());
	const int sub = int(o["sub"]), look = int(o["look"]); const R dt = 1 / 60., hh = dt / sub, as = o["stretch"] / (hh * hh), mu = o["mu"], thick = o["thick"], over = o["over"];
	int frames = nF + int(o["settle"]);
	auto touch = [&](Layer &L, int k, int i, R d0, R much, const V *old) { // keeps point i outside, holds it a little by friction
		if (k < 0) return;
		const T3 &q = L.t[k]; R u, vv, ww; V cp = nearest(x[i], L.p[q.a], L.p[q.b], L.p[q.c], u, vv, ww); V n = unit(L.nor[q.a] * u + L.nor[q.b] * vv + L.nor[q.c] * ww); V d = x[i] - cp; R s = dot(d, n);
		if (s >= d0 || dot(d, d) > .0016 * 4) return; // 8 cm away on the wrong side: that is another place
		if (dot(d, d) - s * s > .000012) return; // beside the edge of this surface, not over it
		V go = s > 0 && len(d) > 1e-9 && s > .5 * len(d) ? unit(d) : n; R push = d0 - s; x[i] = x[i] + go * (push * much);
		if (old) { V bm = (L.p[q.a] - old[q.a]) * u + (L.p[q.b] - old[q.b]) * vv + (L.p[q.c] - old[q.c]) * ww; V mo = x[i] - prev[i] - bm; mo = mo - n * dot(mo, n); R l = len(mo), most = mu * push; x[i] = x[i] - mo * (l < most ? 1 : most / std::max(l, 1e-12)); }
	};
	for (int fr = 0; fr < frames; fr++) {
		bool still = fr >= nF; R damp = still ? 4 + 6. * (fr - nF) / std::max(1., o["settle"]) : o["drag"];
		for (int s = 0; s < sub; s++) {
			R at = fr + R(s + 1) / sub; bold = bp; bodyat(at); if (s % look == 0) B.normals();
			{ R fp = std::min(at, R(nF - 1)); int i = std::min(int(fp), std::max(0, nF - 2)); R u = fp - i; if (nF == 1) { i = 0; u = 0; } const float *p = &pins[size_t(i) * nP * 3], *q = nF > 1 ? p + nP * 3 : p; for (int k = 0; k < nP; k++) { int j = pin[k]; prev[j] = x[j]; x[j] = V{p[k * 3] + (q[k * 3] - p[k * 3]) * u, p[k * 3 + 1] + (q[k * 3 + 1] - p[k * 3 + 1]) * u, p[k * 3 + 2] + (q[k * 3 + 2] - p[k * 3 + 2]) * u}; } }
			for (int i = 0; i < nV; i++) if (w[i] > 0) { v[i] = v[i] * (1 - damp * hh); v[i].y -= o["g"] * hh; prev[i] = x[i]; x[i] = x[i] + v[i] * hh; }
			for (auto &e : E) { V d = x[e.a] - x[e.b]; R l = len(d), ws = w[e.a] + w[e.b]; if (ws == 0 || l < 1e-12) continue; R k = (l - e.rest) / l / (ws + as * (l < e.rest ? 6 : 1)); x[e.a] = x[e.a] - d * (k * w[e.a]); x[e.b] = x[e.b] + d * (k * w[e.b]); }
			for (auto &b : F) { V L = x[b.v[0]] * b.k[0] + x[b.v[1]] * b.k[1] + x[b.v[2]] * b.k[2] + x[b.v[3]] * b.k[3]; R ws = 0; for (int k = 0; k < 4; k++) ws += w[b.v[k]] * b.k[k] * b.k[k]; if (ws == 0) continue; R m = 1 / (ws + b.comp / (hh * hh)); for (int k = 0; k < 4; k++) x[b.v[k]] = x[b.v[k]] - L * (m * w[b.v[k]] * b.k[k]); }
			if (s % look == 0) {
				S.normals(); H.normals();
				#pragma omp parallel for schedule(static)
				for (int i = 0; i < nV; i++) if (w[i] > 0) { cb[i] = B.walk(cb[i], x[i], MASK[kind[i]]); cs[i] = S.walk(cs[i], x[i], 1); ch[i] = H.walk(ch[i], x[i], 1); }
			}
			for (int i = 0; i < nV; i++) if (w[i] > 0) { touch(H, ch[i], i, over, .7, nullptr); touch(S, cs[i], i, over * .6, .25, nullptr); touch(B, cb[i], i, thick, 1, bold.data()); }
			for (int i = 0; i < nV; i++) if (w[i] > 0) { v[i] = (x[i] - prev[i]) * (1 / hh); R l = len(v[i]); if (l > 6) v[i] = v[i] * (6 / l); }
		}
		if (fr % 20 == 19 || fr == frames - 1) { R sp = 0, st = 0, mst = 0; for (auto &q : v) sp += len(q); for (auto &e : E) { R q = len(x[e.a] - x[e.b]) / e.rest - 1; st += fabs(q); mst = std::max(mst, q); } printf("frame %d  %.1f s  speed %.3f m/s  threads off by %.2f %%, most %.0f %%\n", fr + 1, secs(), sp / nV, st / E.size() * 100, mst * 100); fflush(stdout); }
	}
	f = fopen(a[2], "wb"); vector<float> out(nV * 3); for (int i = 0; i < nV; i++) { out[i * 3] = x[i].x; out[i * 3 + 1] = x[i].y; out[i * 3 + 2] = x[i].z; } fwrite(out.data(), 4, out.size(), f); fclose(f);
}
