// Does every instruction of the manager do what it says? The same matches are played with and without it, and what it promises is measured.
//   g++ -std=c++20 -O2 -Icore/src tools/orders.cpp -o /tmp/orders && /tmp/orders data/motion.bin 16 [only the tests with this word]
#include <bits/stdc++.h>
#define private public
#include "match.h"
#undef private
#include <fstream>
#include <thread>
using namespace pm;
using Row = std::map<std::string, double>;
struct Test { std::string name; std::array<double, 5> add; std::array<int, 13> call; int duty, man; std::string what; int way; }; // what: the number that has to go up (1) or down (-1)
static Row play(const Moves &D, uint32_t seed, const Test &t) {
	Match m(D, seed); m.open = true; m.live_list = true; m.rate = .26; m.goalsIn90[0] = m.goalsIn90[1] = 1.335; m.setup("4-3-3", "4-3-3");
	Tactic &c = m.tactic[0]; double *v[5] = {&c.attitude, &c.press, &c.tempo, &c.width, &c.line}; for (int k = 0; k < 5; k++) *v[k] = std::clamp(.5 + t.add[k], 0., 1.);
	int *to[13] = {&c.pass, &c.way, &c.ball, &c.stand, &c.shot, &c.loose, &c.range, &c.forwards, &c.shorts, &c.win, &c.tight, &c.backs, &c.trap}; for (int k = 0; k < 13; k++) *to[k] = t.call[k];
	for (int k = 0; k < 2; k++) for (Man *q : m.P[k]) q->id = k * 100 + q->i;
	if (t.man) { m.P[0][t.man]->duty = t.duty; if (t.duty == 1) m.P[0][t.man]->prey = m.P[1][9]->id; }
	Row s; std::map<std::string, int> n; auto put = [&](const char *k, double x) { s[k] += x; n[k]++; };
	std::vector<double> he_z; double since = 0, wonT = 0, wonU = 0, wonAt = -99; Man *had_ = nullptr; double T = 0, byT = -1, next = 0; int had = -1; bool call_ = false, corner = false; double pressT = 0;
	while (!m.done && T < 1500) {
		m.step(1 / 60.); T += 1 / 60.; auto &B = m.B; const double a = m.A(0), bu = B.x * a + 52.5;
		for (auto &x : m.out) if (x.k == "talk" && x.text == "shoots" && x.s == 0) { s["shots"]++; put("shot from", x.x); }
		m.out.clear();
		if (m.call && !call_) { if (m.call->k == C_OFFSIDE && m.call->s == 0) s["caught offside"]++; corner = m.call->k == C_CORNER && m.call->s == 0; }
		call_ = (bool)m.call;
		if (B.st == FREE && B.byT != byT && B.by) { byT = B.byT;
			if (B.by->s == 0 && B.to && B.to->s == 0 && B.why == W_PASS) { const double d = std::hypot(B.to->M.x - B.x, B.to->M.z - B.z);
				if (corner && m.what == 1 + C_CORNER) { put("corner length", d); corner = false; }
				else if (B.by->i) { put("pass length", d); put("time on the ball", std::min(8., T - since)); if (T - wonAt < 6) put("held after winning it", std::min(8., T - since)); put("long passes", d > 26); put("forward", (B.to->M.x - B.x) * a); if (bu > 45) { const double z = B.to->M.z * a; put("to the left", z < -12); put("to the right", z > 12); put("to the middle", std::fabs(z) < 12); put("to the wings", std::fabs(z) > 16); } } }
			else if (corner && B.by->s == 0 && m.what == 1 + C_CORNER) { put("corner length", 35); corner = false; } }
		if (B.p && B.p != had_) { had_ = B.p; since = T; } if (B.st == FREE && B.p == nullptr && T - B.byT > .2) had_ = nullptr;
		if (!m.playing) { had = -1; continue; }
		const int who = B.p ? B.p->s : B.by ? B.by->s : -1; if (who < 0) continue;
		if (wonT > 0 && T - wonT > 3.5) { put("in front of the ball after 3.5 s", std::count_if(m.men[0].begin(), m.men[0].end(), [&](Man *q) { return q->M.x * a + 52.5 > wonU + 12; })); wonT = 0; }
		if (had == 1 && who == 0 && B.p) { wonAt = T; if (bu < 60) { wonT = T; wonU = bu; } put("won at", bu); put("won in the middle", std::fabs(B.z) < 12); put("won on the wing", std::fabs(B.z) > 18); }
		if (B.p) had = who;
		if (T < next) continue; next = T + .25; put("ball", who == 0);
		std::vector<double> u, z; for (Man *q : m.men[0]) if (q->i) { u.push_back(q->M.x * a + 52.5); z.push_back(q->M.z); } std::vector<double> o = u; std::sort(o.begin(), o.end()); if (o.size() < 10) continue;
		Man *he = t.man ? m.P[0][t.man] : nullptr; if (he && he->i != t.man) he = nullptr;
		if (who == 0) { put("tempo", std::fabs(B.x)); if (bu > 60) { put("men forward", std::count_if(u.begin(), u.end(), [](double x) { return x > 68; })); put("men behind", std::count_if(u.begin(), u.end(), [&](double x) { return x < bu - 8; })); }
			put("breadth", *std::max_element(z.begin(), z.end()) - *std::min_element(z.begin(), z.end())); std::vector<double> d; for (size_t i = 0; i < u.size(); i++) d.push_back(std::hypot(u[i] - bu, z[i] - B.z)); std::sort(d.begin(), d.end()); put("mates away", (d[1] + d[2] + d[3]) / 3);
			if (he) { put("he with the ball", he->M.x * a + 52.5); put("he and his place", std::fabs(he->M.z)); he_z.push_back(he->M.z); }
		} else { put("spread without it", *std::max_element(z.begin(), z.end()) - *std::min_element(z.begin(), z.end())); put("back line", (o[0] + o[1] + o[2] + o[3]) / 4); put("length", o[8] - o[0]); if (bu < 50) put("men helping", std::count_if(u.begin(), u.end(), [&](double x) { return x < bu + 3; }));
			if (B.p && bu > 35) { double d = 99; for (Man *q : m.men[0]) if (q->i) d = std::min(d, std::hypot(q->M.x - B.x, q->M.z - B.z)); put("nearest to him", d); put("they have grass", d > 4.5); std::vector<double> e; for (Man *q : m.men[0]) if (q->i) e.push_back(std::hypot(q->M.x - B.x, q->M.z - B.z)); std::sort(e.begin(), e.end()); put("three around him", (e[0] + e[1] + e[2]) / 3); }
			if (he) { put("he without the ball", he->M.x * a + 52.5); if (bu < 60) put("he from his man", std::hypot(he->M.x - m.P[1][9]->M.x, he->M.z - m.P[1][9]->M.z)); } }
	}
	for (auto &[k, x] : n) s[k] /= x; if (he_z.size() > 9) { double a = 0, b = 0; for (double z : he_z) a += z; a /= he_z.size(); for (double z : he_z) b += (z - a) * (z - a); s["he roams"] = std::sqrt(b / he_z.size()); } s["goals"] = m.sc[0]; s["against"] = m.sc[1]; s["chances"] = m.xg[0]; s["their chances"] = m.xg[1]; s.try_emplace("caught offside", 0); s.try_emplace("shots", 0); s["passes"] = n["pass length"]; s["corners"] = n["corner length"];
	return s;
}
int main(int n, char **v) {
	std::ifstream f(v[1], std::ios::binary); std::vector<char> b((std::istreambuf_iterator<char>(f)), {}); Moves D; D.load(reinterpret_cast<const uint8_t *>(b.data()), b.size());
	const int G = atoi(v[2]); const std::string only = n > 3 ? v[3] : "";
	auto C = [](int k, int x) { std::array<int, 13> a{}; a[k] = x; return a; };
	const std::array<int, 13> O{}; const std::array<double, 5> Z{};
	std::vector<Test> all = {
		{"Attitude: attack", {.4, 0, 0, 0, 0}, O, 0, 0, "men forward", 1}, {"Attitude: defend", {-.4, 0, 0, 0, 0}, O, 0, 0, "men forward", -1},
		{"Pressing: hunt", {0, .4, 0, 0, 0}, O, 0, 0, "they have grass", -1}, {"Pressing: wait", {0, -.4, 0, 0, 0}, O, 0, 0, "they have grass", 1},
		{"Tempo: fast", {0, 0, .4, 0, 0}, O, 0, 0, "time on the ball", -1}, {"Tempo: calm", {0, 0, -.4, 0, 0}, O, 0, 0, "time on the ball", 1},
		{"Width: wide", {0, 0, 0, .4, 0}, O, 0, 0, "breadth", 1}, {"Width: narrow", {0, 0, 0, -.4, 0}, O, 0, 0, "breadth", -1},
		{"Back line: high", {0, 0, 0, 0, .4}, O, 0, 0, "back line", 1}, {"Back line: deep", {0, 0, 0, 0, -.4}, O, 0, 0, "back line", -1},
		{"Short passes", {0, 0, -.04, -.05, 0}, C(0, 1), 0, 0, "pass length", -1}, {"Long balls", {0, 0, .14, 0, 0}, C(0, 2), 0, 0, "long passes", 1},
		{"Through the left", Z, C(1, 1), 0, 0, "to the left", 1}, {"Through the middle", {0, 0, 0, -.22, 0}, C(1, 2), 0, 0, "to the middle", 1}, {"Through the right", Z, C(1, 3), 0, 0, "to the right", 1}, {"Both wings", {0, 0, 0, .36, 0}, C(1, 4), 0, 0, "to the wings", 1},
		{"Keep it", {-.03, 0, -.3, 0, 0}, C(2, 1), 0, 0, "time on the ball", 1}, {"Quick counter", {-.06, -.05, .24, 0, -.1}, C(2, 2), 0, 0, "time on the ball", -1},
		{"Press high", {0, .36, .05, 0, .08}, C(3, 1), 0, 0, "they have grass", -1}, {"Stand deep", {-.1, -.22, 0, -.06, -.34}, C(3, 2), 0, 0, "back line", -1},
		{"Shoot on sight", {0, 0, .06, 0, 0}, C(4, 1), 0, 0, "shot from", 1}, {"Good chances", {0, 0, -.05, 0, 0}, C(4, 2), 0, 0, "shot from", -1},
		{"Flexible", Z, C(5, 1), 0, 9, "he roams", 1}, {"Support short", Z, C(6, 1), 0, 0, "mates away", -1}, {"Support long", Z, C(6, 2), 0, 0, "mates away", 1},
		{"Few in attack", Z, C(7, 1), 0, 0, "men forward", -1}, {"Many in attack", Z, C(7, 2), 0, 0, "men forward", 1}, {"Short corners", Z, C(8, 1), 0, 0, "corner length", -1},
		{"Win it in the middle", Z, C(9, 1), 0, 0, "spread without it", -1}, {"Win it on the wings", Z, C(9, 2), 0, 0, "spread without it", 1},
		{"Tight", Z, C(10, 1), 0, 0, "length", -1}, {"Loose", Z, C(10, 2), 0, 0, "length", 1}, {"Few in defence", Z, C(11, 1), 0, 0, "men helping", -1}, {"Many in defence", Z, C(11, 2), 0, 0, "men helping", 1}, {"Offside trap", Z, C(12, 1), 0, 0, "back line", 1},
		{"Man: mark a man", Z, O, 1, 2, "he from his man", -1}, {"Man: track back", Z, O, 2, 8, "he without the ball", -1}, {"Man: go forward", Z, O, 3, 1, "he with the ball", 1}, {"Man: hold his place", Z, O, 4, 1, "he with the ball", -1}, {"Man: stay up front", Z, O, 5, 9, "he without the ball", 1}, {"Man: free role", Z, O, 6, 8, "he roams", 1}};
	std::map<int, std::vector<Row>> base; int bad = 0; printf("%-22s %-20s %8s %8s %6s   %s\n", "", "", "without", "with", "sure", "everything else that moves");
	auto many = [&](Test t) { std::vector<Row> r(G); std::atomic<int> at{0}; auto w = [&] { for (int g; (g = at++) < G;) r[g] = play(D, 4100 + g, t); }; std::thread a(w), c(w); a.join(); c.join(); return r; };
	for (auto &t : all) { if (only != "" && t.name.find(only) == std::string::npos) continue;
		if (!base.count(t.man)) base[t.man] = many({"", Z, O, 0, t.man, "", 0});
		auto w = many(t); auto &o = base[t.man];
		auto cmp = [&](const std::string &k) { double x = 0, y = 0, d = 0, dd = 0; int c = 0; for (int g = 0; g < G; g++) if (w[g].count(k) && o[g].count(k)) { const double q = w[g][k] - o[g][k]; x += o[g][k]; y += w[g][k]; d += q; dd += q * q; c++; } c = std::max(c, 1); d /= c; const double se = std::sqrt(std::max(1e-12, dd / c - d * d) / std::max(1, c - 1)); return std::array<double, 3>{x / c, y / c, d / std::max(se, 1e-9)}; };
		auto q = cmp(t.what); const bool good = q[2] * t.way > 2.2; bad += !good;
		std::string more; std::vector<std::pair<double, std::string>> z; for (auto &[k, x] : o[0]) if (k != t.what) { auto e = cmp(k); if (std::fabs(e[2]) > 3 && std::fabs(e[2]) < 1e4) { char h[120]; snprintf(h, 120, "%s %.4g>%.4g", k.c_str(), e[0], e[1]); z.push_back({-std::fabs(e[2]), h}); } } std::sort(z.begin(), z.end()); for (size_t i = 0; i < z.size() && i < 4; i++) more += z[i].second + "; ";
		printf("%-22s %-20s %8.3f %8.3f %6.1f %s %s\n", t.name.c_str(), t.what.c_str(), q[0], q[1], q[2] * t.way, good ? "  " : q[2] * t.way < -2.2 ? "THE OTHER WAY " : "NOTHING ", more.c_str()); fflush(stdout); }
	printf("%d instructions do not do what they say\n", bad); return bad ? 1 : 0;
}
