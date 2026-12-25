// Plays matches without a picture and prints what happened, to compare with the old JavaScript. check motion.bin seed seconds every
#include "match.h"
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iterator>
using namespace pm;

int main(int n, char **v) {
	std::ifstream f(v[1], std::ios::binary);
	std::vector<char> b((std::istreambuf_iterator<char>(f)), {});
	Moves D;
	if (!D.load(reinterpret_cast<const uint8_t *>(b.data()), b.size())) return puts("cannot read the movements"), 1;
	const int mode = atoi(v[2]);
	if (mode == 0) { // every so often the place of everybody
		Match m(D, uint32_t(atoi(v[3])));
		std::vector<std::array<double, 3>> E = {{SAVE, 0, 6}, {CORNER, 0, 9}, {WIDE, 1, 12}, {GOAL, 0, 21}, {OFFSIDE, 1, 25}, {CARD, 1, 33}, {GOAL, 1, 52}, {SAVE, 1, 58}, {CORNER, 1, 61}, {WIDE, 0, 66}, {RED, 0, 70}, {GOAL, 0, 80}};
		for (auto &e : E) m.addEvent(Kind(int(e[0])), int(e[1]), e[2]);
		m.setup();
		const double secs = atof(v[4]), every = atof(v[5]);
		double t = 0, nx = 0;
		while (t < secs && !m.done) {
			m.step(1 / 60.);
			t += 1 / 60.;
			if (t >= nx) {
				nx += every;
				printf("%.2f clock %.4f ball %.5f %.5f %.5f own %d dice %u |", t, m.clock, m.B.x, m.B.y, m.B.z, m.own, m.dice.a);
				for (int k : {1, 5, 9, 14, 20}) printf(" %.4f,%.4f,%.3f", m.G_all[k]->M.x, m.G_all[k]->M.z, m.G_all[k]->M.yaw);
				puts("");
			}
		}
		return 0;
	}
	// many whole matches: the same list as the old one, the averages of what happened
	double S[14] = {}, steps = 0, longest = 0;
	const auto t0 = std::chrono::steady_clock::now();
	for (int g = 0; g < mode; g++) {
		Match m(D, uint32_t(1000 + g));
		std::vector<std::array<double, 3>> E = {{SAVE, 0, 6}, {CORNER, 0, 9}, {WIDE, 1, 12}, {GOAL, 0, 21}, {OFFSIDE, 1, 25}, {WIDE, 0, 28}, {CARD, 1, 33}, {CORNER, 1, 38}, {SAVE, 1, 41}, {GOAL, 1, 52}, {SAVE, 1, 58}, {CORNER, 1, 61}, {WIDE, 0, 66}, {CORNER, 0, 71}, {WIDE, 1, 74}, {GOAL, 0, 80}, {SAVE, 0, 84}};
		for (auto &e : E) m.addEvent(Kind(int(e[0])), int(e[1]), e[2]);
		m.setup();
		double t = 0;
		while (!m.done && t < 1500) {
			m.step(1 / 60.);
			t += 1 / 60.;
			steps++;
		}
		longest = std::max(longest, t);
		int left = 0;
		for (auto &e : m.ev) left += !e->done;
		const double x[14] = {t, m.N.pass, m.N.passOk / m.N.pass * 100, m.N.shot, m.N.tackle, m.N.cut, m.N.throwin, m.N.goalkick, m.N.foul, m.N.turn, m.N.head, m.N.play, double(left), double(m.sc[0] * 10 + m.sc[1])};
		for (int i = 0; i < 14; i++) S[i] += x[i] / mode;
	}
	const char *W[14] = {"seconds", "passes", "arrived %", "shots", "tackles", "cut out", "throw-ins", "goal kicks", "fouls", "ball lost", "headers", "in play", "left on list", "score"};
	for (int i = 0; i < 14; i++) printf("%-13s %.2f\n", W[i], S[i]);
	const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
	printf("one step %.4f ms, longest match %.0f s\n", ms / steps, longest);
}
