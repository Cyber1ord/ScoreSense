// The goal net as cloth: every knot is a small weight, tied to its neighbours and, softly, to the place where it hangs. The ball drags a cone out of it,
// the cone falls back, and waves run through the mesh until it hangs still again. Worked out only while something moves.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <tuple>
#include <vector>
namespace pm {
struct Cloth {
	struct V {
		float x = 0, y = 0, z = 0;
	};
	struct Tie {
		int a, b;
		float l;
	};
	std::vector<V> home, now, was, drawn; // where the knots hang; where they are, and were
	std::vector<uint8_t> held;			  // tied to a post, the bar or the frame on the ground
	std::vector<V> out;					  // the way out of the goal, for every knot
	std::vector<int> of;				  // the knot of every corner of the picture's mesh
	std::vector<Tie> ties;
	std::vector<uint8_t> seam; // where two sheets meet: a rope runs through there, tied to the frame behind the goal
	std::vector<V> base;
	bool moves = false;
	double quiet = 0;

	void set(const float *p, size_t n, const int32_t *ix, size_t m) {
		home.clear(), held.clear(), out.clear(), ties.clear(), of.assign(n, 0), base.resize(n);
		std::map<std::tuple<int, int, int>, int> at;
		for (size_t i = 0; i < n; i++) {
			const V v{p[i * 3], p[i * 3 + 1], p[i * 3 + 2]};
			base[i] = v;
			const auto k = std::make_tuple(int(std::lround(v.x * 60)), int(std::lround(v.y * 60)), int(std::lround(v.z * 60)));
			auto [e, is] = at.try_emplace(k, int(home.size()));
			of[i] = e->second;
			if (!is) continue;
			// it hangs: between the two ropes behind the goal the upper edge sinks a little
			V h = v;
			const float mid = 1 - (v.z / 3.72f) * (v.z / 3.72f), up = std::clamp((v.y - 1.2f) / 1.3f, 0.f, 1.f), deep = std::clamp(v.x / 1.45f, 0.f, 1.f);
			h.y -= .15f * mid * up * deep;
			h.x -= .07f * mid * up * deep;
			home.push_back(h);
			held.push_back(v.x < .02f || v.y < .02f);
			out.push_back(std::fabs(v.z) > 3.7f && v.x < 1.9f - .5f * (v.y / 2.5f) ? V{0, 0, v.z > 0 ? 1.f : -1.f} : v.y > 2.38f && v.x < 1.4f ? V{0, 1, 0} : V{1, 0, 0});
		}
		std::map<std::pair<int, int>, bool> had;
		for (size_t t = 0; t + 2 < m; t += 3)
			for (int k = 0; k < 3; k++) {
				int a = of[size_t(ix[t + size_t(k)])], b = of[size_t(ix[t + size_t((k + 1) % 3)])];
				if (a > b) std::swap(a, b);
				if (a == b || had[{a, b}]) continue;
				had[{a, b}] = true;
				const V &A = home[size_t(a)], &B = home[size_t(b)];
				ties.push_back({a, b, std::sqrt((A.x - B.x) * (A.x - B.x) + (A.y - B.y) * (A.y - B.y) + (A.z - B.z) * (A.z - B.z))});
			}
		seam.assign(home.size(), 0);
		for (const Tie &t : ties) {
			const V &a = out[size_t(t.a)], &b = out[size_t(t.b)];
			if (a.x != b.x || a.y != b.y || a.z != b.z) seam[size_t(t.a)] = seam[size_t(t.b)] = 1;
		}
		now = was = home;
		moves = false;
	}
	// the ball seen from this goal: over the line, up, across. side: 1 = it is inside, -1 = it comes from behind or from above, 0 = nowhere near
	void step(const V &from, const V &to, int side, double dt) {
		if (home.empty()) return;
		if (dt <= 0) return;
		dt = std::min(dt, .1);
		const int n = std::max(1, int(std::ceil(dt * 120)));
		const float h = float(dt / n), keep = std::exp(-3.2f * h), sheet = 40 * h * h, rope = 620 * h * h;
		bool hit = false;
		for (int s = 1; s <= n; s++) {
			const float u = float(s) / float(n);
			const V b{from.x + (to.x - from.x) * u, from.y + (to.y - from.y) * u, from.z + (to.z - from.z) * u};
			for (size_t i = 0; i < home.size(); i++) {
				if (held[i]) continue;
				const V p = now[i], &g = home[i];
				V &q = now[i];
				const float back = seam[i] ? rope : sheet;
				q.x += (p.x - was[i].x) * keep + (g.x - p.x) * back;
				q.y += (p.y - was[i].y) * keep + (g.y - p.y) * back;
				q.z += (p.z - was[i].z) * keep + (g.z - p.z) * back;
				was[i] = p;
			}
			for (int k = 0; k < 5; k++) {
				if (side) hit = press(b, side) || hit;
				for (const Tie &t : ties) { // it gives a little, and then holds
					V &a = now[size_t(t.a)], &c = now[size_t(t.b)];
					const float x = c.x - a.x, y = c.y - a.y, z = c.z - a.z, l = std::sqrt(x * x + y * y + z * z), most = t.l * 1.05f;
					if (l <= most) continue;
					const bool A = held[size_t(t.a)], B = held[size_t(t.b)];
					if (A && B) continue;
					const float e = (l - most) / l * .82f * (A || B ? 1.f : .5f);
					if (!A) a.x += x * e, a.y += y * e, a.z += z * e;
					if (!B) c.x -= x * e, c.y -= y * e, c.z -= z * e;
				}
			}
			if (side) press(b, side);
			for (size_t i = 0; i < home.size(); i++) { // the ropes hardly give, the sheets only as far as they are long
				const float most = seam[i] ? .07f : .62f, x = now[i].x - home[i].x, y = now[i].y - home[i].y, z = now[i].z - home[i].z, l = std::sqrt(x * x + y * y + z * z);
				if (l <= most) continue;
				const float k = most / l;
				now[i] = V{home[i].x + x * k, home[i].y + y * k, home[i].z + z * k};
			}
		}
		float fast = 0;
		for (size_t i = 0; i < home.size(); i++) fast = std::max({fast, std::fabs(now[i].x - was[i].x), std::fabs(now[i].y - was[i].y), std::fabs(now[i].z - was[i].z)});
		quiet = hit || fast / h > .04f ? 0 : quiet + dt;
		moves = quiet < .4;
	}
	// no knot stays on the wrong side of the ball
	bool press(const V &b, int side) {
		bool any = false;
		constexpr float R = .112f, BROAD = .30f;
		for (size_t i = 0; i < home.size(); i++) {
			if (held[i]) continue;
			V &p = now[i];
			const V &o = out[i], &g = home[i];
			const float x = p.x - b.x, y = p.y - b.y, z = p.z - b.z, deep = x * o.x + y * o.y + z * o.z, d2 = x * x + y * y + z * z - deep * deep;
			if (d2 > BROAD * BROAD) continue;
			const float over = ((b.x - g.x) * o.x + (b.y - g.y) * o.y + (b.z - g.z) * o.z) * float(side) + R; // how far the ball is through the place where this knot hangs
			if (over < 0 || over > 1.6f) continue;
			const float want = R - d2 * 1.5f - deep * float(side); // so far it still has to go
			if (want <= 0) continue;
			p.x += o.x * want * float(side);
			p.y += o.y * want * float(side);
			p.z += o.z * want * float(side);
			any = true;
		}
		return any;
	}
	void still() {
		now = was = home;
		moves = false;
		quiet = 1;
	}
	// how far every corner of the mesh has moved
	void write(float *w) const {
		for (size_t i = 0; i < of.size(); i++) {
			const V &p = now[size_t(of[i])];
			*w++ = p.x - base[i].x;
			*w++ = p.y - base[i].y;
			*w++ = p.z - base[i].z;
		}
	}
};
} // namespace pm
