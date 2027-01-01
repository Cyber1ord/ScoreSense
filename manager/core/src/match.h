// The match. Every man decides for himself: the one on the ball looks for a free team-mate, a way past or a shot; his team-mates move to where they can get it; the others press,
// cover and mark. A director watches over the numbers: a shot gets one of the endings that are still on the list, and the side whose goal is due gets a little help.
// The same as scoresense/sim/match.js, told again in C++ and opened for a manager: formations, tactics, skills, tired legs, changes, and a list of events that grows during the match.
// Lengths are metres, times seconds, x along the pitch, z across it (towards the camera), s = 0 home, 1 away.
#pragma once
#include "motion.h"
#include <coroutine>
#include <utility>

namespace pm {

// ---- little scripts that run side by side: a kick, a header, a corner. They wait for a time or for something to happen
struct Wait {
	double s = 0;
	std::function<bool()> f;
};
struct CoBase {
	Wait *slot = nullptr;
	std::coroutine_handle<> *leaf = nullptr;
	std::coroutine_handle<> parent;
	std::suspend_always initial_suspend() noexcept { return {}; }
	struct Final {
		bool await_ready() noexcept { return false; }
		template <class P>
		std::coroutine_handle<> await_suspend(std::coroutine_handle<P> h) noexcept {
			CoBase &p = h.promise();
			if (p.parent) {
				*p.leaf = p.parent;
				return p.parent;
			}
			return std::noop_coroutine();
		}
		void await_resume() noexcept {}
	};
	Final final_suspend() noexcept { return {}; }
	std::suspend_always yield_value(double s) {
		slot->s = s;
		slot->f = nullptr;
		return {};
	}
	std::suspend_always yield_value(std::function<bool()> f) {
		slot->s = 0;
		slot->f = std::move(f);
		return {};
	}
	void unhandled_exception() { std::terminate(); }
};
template <class T>
struct Co {
	struct promise_type : CoBase {
		T v{};
		Co get_return_object() { return Co(std::coroutine_handle<promise_type>::from_promise(*this)); }
		void return_value(T x) { v = x; }
	};
	std::coroutine_handle<promise_type> h;
	explicit Co(std::coroutine_handle<promise_type> h_) : h(h_) {}
	Co(Co &&o) noexcept : h(std::exchange(o.h, nullptr)) {}
	Co(const Co &) = delete;
	~Co() {
		if (h) h.destroy();
	}
	bool await_ready() { return false; }
	template <class P>
	std::coroutine_handle<> await_suspend(std::coroutine_handle<P> up) {
		CoBase &a = h.promise(), &b = up.promise();
		a.slot = b.slot;
		a.leaf = b.leaf;
		a.parent = up;
		*a.leaf = h;
		return h;
	}
	T await_resume() { return h.promise().v; }
};
using Go = Co<bool>; // true or false; most scripts do not care

struct Thread {
	Go co;
	Wait w;
	std::coroutine_handle<> leaf;
	int id = 0;
	explicit Thread(Go c) : co(std::move(c)) {
		co.h.promise().slot = &w;
		co.h.promise().leaf = &leaf;
		leaf = co.h;
	}
	bool step() { // false when it has come to its end
		leaf.resume();
		return !co.h.done();
	}
};

enum Kind : uint8_t { GOAL = 1, SAVE = 2, WIDE = 4, CORNER = 8, OFFSIDE = 16, CARD = 32, RED = 64 };
struct Event {
	Kind k;
	int s;
	double m;
	bool done = false;
	int id = -1; // the manager's number for it
	int by = -1, help = -1; // who did it (his number in the squad), who gave the pass
	int how = 0, who = -1; // 0 in play, 1 a penalty, 2 a free kick at the goal, 3 a shoot-out. who = the man who takes it
	double q = 0, held = 0; // a penalty or free kick whose end nobody knows yet: how likely it goes in, and how likely the keeper has it if not
};

enum Role : uint8_t { GK, FB, CB, DM, HM, CM, AM, WG, WM, ST, S2, WB };
struct Slot {
	Role r;
	int side; // 1 right, -1 left
};
inline const std::vector<std::pair<std::string, std::vector<Slot>>> LINEUP = {
	{"4-3-3", {{GK, 0}, {FB, 1}, {CB, 1}, {CB, -1}, {FB, -1}, {DM, 0}, {CM, 1}, {CM, -1}, {WG, 1}, {ST, 0}, {WG, -1}}},
	{"4-2-3-1", {{GK, 0}, {FB, 1}, {CB, 1}, {CB, -1}, {FB, -1}, {HM, 1}, {HM, -1}, {AM, 0}, {WG, 1}, {ST, 0}, {WG, -1}}},
	{"4-4-2", {{GK, 0}, {FB, 1}, {CB, 1}, {CB, -1}, {FB, -1}, {HM, 1}, {HM, -1}, {S2, -1}, {WM, 1}, {ST, 1}, {WM, -1}}},
	{"3-5-2", {{GK, 0}, {WB, 1}, {CB, 1}, {CB, 0}, {CB, -1}, {DM, 0}, {CM, 1}, {CM, -1}, {WB, -1}, {ST, 1}, {S2, -1}}},
	{"5-3-2", {{GK, 0}, {FB, 1}, {CB, 1}, {CB, 0}, {CB, -1}, {DM, 0}, {CM, 1}, {CM, -1}, {FB, -1}, {ST, 1}, {S2, -1}}},
	{"3-4-3", {{GK, 0}, {WB, 1}, {CB, 1}, {CB, 0}, {CB, -1}, {HM, 1}, {HM, -1}, {WB, -1}, {WG, 1}, {ST, 0}, {WG, -1}}}};
constexpr int NUM[11] = {1, 2, 5, 6, 3, 4, 8, 10, 7, 9, 11};

enum BallState : uint8_t { DEAD, FREE, FEET, GLIDE, HAND };
enum Why : uint8_t { W_NONE, W_PASS, W_CLEAR, W_LONG, W_NOD, W_CROSS, W_SHOT, W_BLOCK, W_TACKLE, W_THROW };
enum View : uint8_t { V_TV, V_NEAR, V_CORNER, V_PARTY, V_HERO, V_SPOT, V_FACE, V_ROW, V_OFF, V_FEAST, V_PILE };
enum CallKind : uint8_t { C_THROWIN, C_GOALKICK, C_FOUL, C_OFFSIDE, C_CORNER, C_GOAL };

struct Man;
struct Job {
	double x = 0, z = 0, v = 4.5, T = NAN, face = NAN;
	bool fast = false, air = false, easy = false; // easy: about there is good enough. He stands, he does not look for the inch
};
struct Run {
	double x = 0, z = 0, t = 0;
	bool deep = false;
	Event *early = nullptr;
	double bend = 0, bz = 0; // until then he goes along the line, to this side: his way behind it is an arc
	bool show = false; // he comes towards the ball to be played to
};
struct Meet {
	double x = 0, y = 0, z = 0, t = 0;
	bool no = false;
};
struct Ctl {
	double d = 0, v = 0, open = 0;
	bool sharp = false;
};

struct Man {
	int s = 0, i = 0, num = 0, id = -1, side = 0, foot = 0;
	int duty = 0, prey = -1; // what his manager asks of him (Plan.JOBS), and the number of the man he follows
	double ou = 0, ov = 0; // his manager has put him somewhere else than his role stands: metres forward and to the right
	Role role = GK;
	Mover M;
	double fence = 0; // he may not come nearer to the middle of the pitch than this line (with its side): the man who throws in
	double px = 0, pz = 0; // where he stood a step ago
	double ph = 0, top = 7.7, sees = 0, look = 0, got = 0, out = 0, aimT = 0, lowT = 0;
	double readyT = 0; // until when his foot waits for the ball
	bool left = false, still = true, att = false, low = false, busy = false, ready = false, off = false, ref = false, set = false; // set: he waits for a penalty or a free kick
	std::optional<Job> job;
	std::optional<Run> run;
	std::optional<Ctl> C;
	std::optional<std::pair<double, double>> aim, place;
	std::optional<Meet> meet;
	Man *mark = nullptr, *from = nullptr;
	// what the manager's man brings with him: 0 = as an ordinary professional, about -1 to 1
	double pass = 0, shoot = 0, trick = 0, stop = 0, sure = 0, air = 0;
	double cross = 0, vision = 0, touch = 0, cool = 0, far_ = 0, heat = 1; // crosses, the pass nobody else sees, the first touch, calm under pressure, shots from far out; heat: how often he comes too late, 1 = like the others
	enum Skill { K_THROUGH, K_LONG, K_SPEED, K_THIEF, K_WINNER, K_SHADOW, K_AIR, K_HUNGRY, K_ALL };
	double skT[K_ALL] = {-99, -99, -99, -99, -99, -99, -99, -99}; // when it was last told
	double sk[K_ALL] = {}; // his special skills on the pitch, 0 = he has it not, about 1 = he is a master of it
	bool rests = false; // he stands where he should be and watches; he sets off again when his place has gone too far away
	double wx = 0, wz = 0, wt = -9; // the ball as he has taken it in: who is near sees it at once, who is far away follows later, each in his own time
	double hx = 0, hz = 0, helpT = -9; // he offers himself to the man on the ball: where, and until when
	double eye = 1; // his special skills in front of the goal; for a keeper: how much he takes off a shot
	double energy = 100;
	bool booked = false;
	int face = -1; // which of the heads he wears
	double qx = 0, qz = 0, qvx = 0, qvz = 0, qt = -9, pace = 0; // his place as he sees it, how it moves, and how fast he goes for it
	double calm = 0, gait = 0; // how long he has had no reason to run; when he last changed between walking and running
	bool ran = false;
	double knowT = 0, knowX = 0, knowZ = 0; // he sees that the pass is for him: until then, and where it will come
};

struct Ball {
	double x = 0, y = 0.112, z = 0, vx = 0, vy = 0, vz = 0, ax = 0, az = 0, byT = 0, tt = 0, pre = 0;
	BallState st = DEAD;
	Man *p = nullptr, *to = nullptr, *by = nullptr;
	std::optional<std::pair<double, double>> aim;
	Why why = W_NONE;
	int side = 0; // the foot that touches it next: 0 left, 1 right
	double next = 0, dir = 0, v = 0; // when, and the way he runs with it until then. next = 0: no plan
	bool once = false; // the man it goes to has thought about playing it on at once
	bool told = false, lies = false; // lies: it rests where it is until somebody kicks it
	int net = 0; // in which goal it lies: 1, -1, 0 = in none
	bool in = false; // it went over the line between the posts
	struct {
		double a[2], v[2], b[2], w[2], t, d;
	} g{};
	double endT = 0, end[3] = {0, 0, 0}; // a shot that will be saved: not further than to his hands
	double dip = 0; // a ball with top spin falls faster
};

struct Pass {
	Man *q;
	double X, Z, v, t;
	int high, n;
	double ok, val;
};
struct Saving { // one of the saves the keeper knows, begun now: when and where his hands meet the ball
	const Clip *e = nullptr;
	int mir = 0;
	double t = 0, x = 0, y = 0, z = 0;
};
struct Target {
	Kind res = WIDE;
	double a = 1, x = 0, y = 0, z = 0, g = 1; // where the ball goes, g = the side of the goal
	bool nod = false, post = false; // the keeper only watches it; it hits the post
	Saving s; // what he does
	double at = 1, late = 0; // the ball passes him after this part of its way; so much later his hands are there
};
struct Call {
	CallKind k;
	int s = 0;
	double x = 0, z = 0;
	Man *t = nullptr, *p = nullptr;
	Event *e = nullptr;
	Event *set = nullptr; // what comes of it: a penalty or a shot from the free kick
};
struct Tactic {
	double attitude = .5, press = .5, tempo = .5, width = .5, line = .5;
	// what the manager has called, five things at once. The sliders do the rest
	int pass = 0;  // 1 short, 2 long
	int way = 0;   // 1 over the left, 2 through the middle, 3 over the right, 4 over both wings
	int ball = 0;  // 1 keep it, 2 forward at once
	int stand = 0; // 1 press high, 2 stand deep
	int shot = 0;  // 1 on sight, 2 only from good places
	// the tactical options. 0 = nothing special
	int loose = 0;	  // 1 they leave their places and look for the gap
	int range = 0;	  // how close they come to the man on the ball: 1 near, 2 far
	int forwards = 0; // how many go along when they attack: 1 few, 2 many
	int shorts = 0;	  // 1 corners are played short
	int win = 0;	  // where they go for the ball: 1 in the middle, 2 on the wings
	int tight = 0;	  // the lines without the ball: 1 close together, 2 far apart
	int backs = 0;	  // how many help behind the ball: 1 few, 2 many
	int trap = 0;	  // 1 the back line steps up as one man
};
struct Msg {
	std::string k; // note, sound, cap, replay, end
	std::string text;
	int s = -1;
	Event *e = nullptr;
	int a = -1, b = -1; // for the people at the microphone: who, and whom (their numbers in the squad)
	double x = 0;
};

class Match {
public:
	static constexpr double L = 52.5, W = 34, R = 0.112;

	const Moves &DB;
	Dice dice;
	std::vector<std::unique_ptr<Man>> own_all; // every man who has ever been on the pitch
	std::vector<Man *> P[2], men[2], G_all;
	Man *ref = nullptr;
	Ball B;
	std::vector<std::unique_ptr<Event>> ev;
	std::vector<Msg> out;
	Tactic tactic[2];
	std::string formation[2];
	int own = 0, half = 1, sc[2] = {0, 0}, fouls[2] = {9, 9}, passS = -1, hard = -1;
	double clock = 0, time = 0, bx = 0, bz = 0, push[2] = {0, 0}, lean = 0, shotT = 0, since = 0, lostT = 0, flagT = 0, slideT = 0, pathT = 0, rate = .32, share = .5, fade = 0;
	// an open match: nobody knows how it ends. The rules only say how strong both sides are now, as goals in ninety minutes;
	// whether a shot goes in is decided when it is hit, by the place, the men in the way, the man who shoots and the keeper
	bool open = false;
	double goalsIn90[2] = {1.47, 1.20}, flowed[2] = {0, 0}, xg[2] = {0, 0}, added = 0, endT = 0;
	bool lostSet = false, playing = false, done = false, snap = true, stale = false, busyShot = false, running = false, ht = false, rp = false, live_list = false;
	View view = V_TV;
	Man *star = nullptr, *pal = nullptr, *hero[2] = {nullptr, nullptr}, *press = nullptr, *cover = nullptr, *go_[2] = {nullptr, nullptr}, *starter[2] = {nullptr, nullptr};
	int mine = 0; // the side the person manages: the camera follows his men off the pitch
	int cornerMan[2][2] = {{-1, -1}, {-1, -1}}; // who takes the corners from the left and from the right: his number in the squad
	int cardup = 0; // 0 none, CARD, RED
	int what = 0; // why the play stopped last: 1 + CallKind, 0 while it runs
	std::optional<std::pair<double, double>> lookAt;
	std::optional<Call> call;
	struct Flag {
		Man *q;
		Event *e;
		bool now = false; // he has touched it already
		double x = 0, z = 0;
	};
	std::optional<Flag> flag;
	std::vector<Man *> beyond; // who stood offside when a team-mate last played the ball. If one of them touches it next, the flag goes up
	double beyondT = 0;
	bool laid = false; // the ball lies ready for a free kick, a corner or the kick-off: the other side keeps its ten yards
	int left_ = 0; // how often that has not helped
	double lying = 0; // how long the ball has been still in play with nobody at it
	struct Off { // the last pass to a man who stood offside: when it was played, to whom, and which way his side attacks
		double t = 0, a = 1;
		Man *q = nullptr;
		bool on = false;
	} off_;
	struct Shot {
		double x = 0, z = 0, a = 1, t = 0;
	} shot_;
	std::vector<std::array<double, 3>> path_;
	struct Count {
		double pass = 0, passOk = 0, once = 0, tried = 0, chest = 0, trick = 0, shortc = 0, over = 0, volley = 0, shot = 0, tackle = 0, cut = 0, throwin = 0, goalkick = 0, foul = 0, turn = 0, play = 0, own[2] = {0, 0}, head = 0, cross = 0, slide = 0;
	} N;
	// changes the bench has asked for: done at the next moment the ball is dead
	struct Change {
		int s, slot;
		std::function<void(Man &)> dress;
	};
	std::vector<Change> changes;
	std::function<void()> dead; // called whenever the play stops: the manager may change his men and his tactics

	explicit Match(const Moves &d, uint32_t seed) : DB(d) { dice.a = seed; }
	Match(const Match &) = delete;

	double rnd() { return dice(); }
	double rn(double a, double b) { return a + dice() * (b - a); }
	int pick(int n) { return int(std::floor(dice() * n)); }
	static double H(double a, double b) { return std::hypot(a, b); }
	static double sig(double x) { return 1 / (1 + std::exp(-x)); }
	double A(int s) const { return taking >= 0 ? (s == taking ? 1 : -1) : (s ? -1 : 1) * (half % 2 ? 1 : -1); } // in a shoot-out both sides shoot at the same goal
	double limit() const { return half == 1 ? 45 : half == 2 ? 90 + (open ? added : 0) : half == 3 ? 105 : 120; }
	const Clip &K(const char *n) const { return *DB.find(n); }

	// ---- the start. f = formation of each side, empty = the dice choose
	int glee = -1; // for the tests: this way of being happy and no other
	void setup(const std::string &f0 = "", const std::string &f1 = "") {
		B.y = R;
		for (int s = 0; s < 2; s++) {
			std::string f = s ? f1 : f0;
			if (f.empty()) {
				static const char *C[4] = {"4-3-3", "4-3-3", "4-2-3-1", "4-4-2"};
				f = C[pick(4)];
			}
			formation[s] = f;
			const auto &slots = plan(f);
			for (int i = 0; i < 11; i++) {
				Man *p = add();
				p->s = s;
				p->i = i;
				p->num = NUM[i];
				p->role = slots[i].r;
				p->side = slots[i].side;
				p->M.init(DB, dice);
				p->ph = rn(0, 9);
				p->left = i == 4 || i == 10 || rnd() < .15;
				p->top = rn(7.2, 8.2) + extra(p->role);
				p->att = !s;
				P[s].push_back(p);
			}
		}
		ref = add();
		ref->M.x = ref->M.sx = -6;
		ref->M.z = ref->M.sz = -8;
		ref->M.init(DB, dice);
		ref->ref = true;
		ref->top = 6;
		ref->s = -1;
		ref->i = 1;
		for (Man *p : P[0]) G_all.push_back(p);
		for (Man *p : P[1]) G_all.push_back(p);
		G_all.push_back(ref);
		for (Man *p : G_all) lookBall(p);
		men[0] = P[0];
		men[1] = P[1];
		run(story());
	}
	static const std::vector<Slot> &plan(const std::string &f) {
		for (const auto &e : LINEUP)
			if (e.first == f) return e.second;
		return LINEUP[0].second;
	}
	static double extra(Role r) { return r == WG ? .3 : r == ST ? .2 : r == CB || r == DM ? -.3 : 0; }

	Event *addEvent(Kind k, int s, double m, int id = -1, int how = 0, int who = -1) {
		ev.push_back(std::make_unique<Event>(Event{k, s, m, false, id}));
		ev.back()->how = how;
		ev.back()->who = who;
		return ev.back().get();
	}

	void step(double dt) {
		time += dt;
		if (running && !done) {
			if (live_list)
				clock = std::min(limit(), clock + (open && !playing ? 0 : dt * rate)); // it stands while the ball is out of play
			else
				clock = std::min(limit(), clock + dt * rate * cl((92 - clock) / (must() * 6 + 1), .35, 1));
			if (playing) {
				N.play += dt;
				if (B.p || B.st == FREE) N.own[own] += dt;
			}
		}
		scripts(dt);
		tick -= dt;
		if (tick <= 0) {
			tick += .1;
			sense();
		}
		think();
		for (Man *p : G_all) p->M.step(dt);
		apart(dt);
		solid();
		for (Man *p : G_all)
			if (p->fence && (what != 1 + C_THROWIN || call)) p->fence = 0;
			else if (p->fence && p->M.z * sgn(p->fence) < std::fabs(p->fence)) {
				p->M.z = p->fence;
				if (p->M.vz * p->fence < 0) p->M.vz = 0;
			}
		ball(dt);
		rules();
	}

	// he does not want to wait: everything stops where it is, and the list is brought to its end
	std::vector<Event *> finish() {
		std::vector<Event *> rest;
		if (done) return rest;
		for (auto &e : ev)
			if (!e->done && has(*e)) rest.push_back(e.get());
		std::stable_sort(rest.begin(), rest.end(), [](Event *a, Event *b) { return a->m < b->m; });
		TK.clear();
		halt();
		B.vx = B.vy = B.vz = 0;
		B.y = R;
		running = ht = false;
		fade = 0;
		cardup = 0;
		rp = false;
		lookAt.reset();
		view = V_TV;
		snap = true;
		half = half > 2 ? 4 : 2;
		taking = -1;
		for (Event *e : rest) {
			e->done = true;
			e->m = cl(std::max(e->m, clock), .1, limit());
			if (e->k == GOAL) sc[e->s]++;
		}
		clock = limit();
		done = true;
		return rest;
	}

	static constexpr int MUST = GOAL | CARD | RED;
	static bool has(const Event &e) { return e.how < 3 && ((e.k & MUST) || e.how == 1); } // it has to be seen before the end
	Event *next(int s, int k) {
		if (open) k &= ~(GOAL | SAVE | WIDE | CORNER);
		for (auto &e : ev)
			if (!e->done && !e->how && e->s == s && (e->k & k)) return e.get();
		return nullptr;
	}
	// the next penalty or free kick for this side
	Event *given(int s) {
		Event *b = nullptr;
		for (auto &e : ev)
			if (!e->done && (e->how == 1 || e->how == 2) && e->s == s && (!b || e->m < b->m)) b = e.get();
		return b;
	}
	double late(const Event *e) const { return e ? clock - e->m : -99; }
	Event *cardFor(const Man *t) { // a man who has seen yellow does not see it a second time: that would be red, and the rules say when
		Event *e = next(t->s, CARD | RED);
		return open && e && e->k == CARD && t->booked ? nullptr : e;
	}
	bool mayCorner(int s) { return open || next(s, CORNER); }
	int must() const {
		int n = 0;
		if (open) return 0;
		for (auto &e : ev) n += !e->done && has(*e);
		return n;
	}

private:
	std::vector<std::unique_ptr<Thread>> TK;
	int beat = 0, tid = 0, odd_ = 0;
	double tick = 0;

	Man *add() {
		own_all.push_back(std::make_unique<Man>());
		return own_all.back().get();
	}
	void lookBall(Man *p) {
		p->M.look = Look{Look::POINT, &B.x, &B.y, &B.z, nullptr, 0, 0, false};
	}
	std::vector<Man *> all() const {
		std::vector<Man *> v = men[0];
		v.insert(v.end(), men[1].begin(), men[1].end());
		return v;
	}
	static double dist(const Man *p, double x, double z) { return std::hypot(p->M.x - x, p->M.z - z); }
	static Man *closest(const std::vector<Man *> &l, double x, double z) {
		Man *b = nullptr;
		double c = 1e9;
		for (Man *p : l) {
			const double e = dist(p, x, z);
			if (e < c) {
				c = e;
				b = p;
			}
		}
		return b;
	}
	template <class F>
	static std::vector<Man *> filter(const std::vector<Man *> &l, F f) {
		std::vector<Man *> o;
		for (Man *p : l)
			if (f(p)) o.push_back(p);
		return o;
	}
	Man *near(int s, double x, double z, Man *no = nullptr) {
		if (Man *b = closest(filter(men[s], [&](Man *p) { return p->i && p != no && !p->M.act; }), x, z)) return b;
		for (Man *p : men[s])
			if (p->i && p != no) return p;
		return nullptr;
	}
	std::pair<double, double> local(int s, double x, double z) const { return {x * A(s) + L, z * A(s)}; }
	std::pair<double, double> world(int s, double u, double w) const { return {(u - L) * A(s), w * A(s)}; }

	void run(Go g) {
		TK.push_back(std::make_unique<Thread>(std::move(g)));
		TK.back()->id = ++tid;
	}
	std::function<bool()> until(std::function<bool()> f, double mx = 4) {
		const double e = time + mx;
		return [this, f, e] { return f() || time > e; };
	}
	void scripts(double dt) {
		std::vector<int> ids;
		for (auto &t : TK) ids.push_back(t->id);
		auto at = [&](int id) {
			for (size_t i = 0; i < TK.size(); i++)
				if (TK[i]->id == id) return int(i);
			return -1;
		};
		for (int id : ids) {
			int i = at(id);
			if (i < 0) continue;
			Thread *t = TK[i].get();
			if (!t->w.f) {
				t->w.s -= dt;
				if (t->w.s > 0) continue;
			} else if (!t->w.f())
				continue;
			t->w = Wait{};
			if (!t->step()) {
				i = at(id);
				if (i >= 0) TK.erase(TK.begin() + i);
			}
		}
	}
	void sound(const char *n) { out.push_back({"sound", n}); }
	void cap(const char *n, int s) { out.push_back({"cap", n, s}); }
	// a word for the people at the microphone: what happens, who does it, to whom, and a number that belongs to it
	void tell(const char *w, const Man *p, const Man *q = nullptr, double x = 0, int s = -1) { out.push_back({"talk", w, s < 0 && p ? p->s : s, nullptr, p ? p->id : -1, q ? q->id : -1, x}); }

	// one of his special skills has just made the difference: the page shows it
	void skill(Man *p, int k) {
		if (!p || p->sk[k] <= 0 || time - p->skT[k] < 9) return;
		p->skT[k] = time;
		out.push_back({"skill", "", p->s, nullptr, p->id, k});
	}
	// ================================================================ the director
	void direct() {
		double w[2];
		auto due = [this](int s) { return std::max(late(next(s, GOAL)), late(given(s)) - 5); };
		for (int s = 0; s < 2; s++) w[s] = cl((due(s) + 10) / 6, 0, 1); // only a goal, a penalty and a free kick get help. The other shots come by themselves
		if (w[0] && w[1]) { // both due: one after the other
			const double a = due(0), b = due(1);
			const int k = std::fabs(a - b) > 3 ? (a > b ? 0 : 1) : own;
			w[1 - k] = 0;
		}
		const double flow = open ? cl((time - shotT - 2) / 11, 0, .85) : cl((time - shotT - 4) / 18, 0, .8);
		if (!w[1 - own]) w[own] = std::max(w[own], flow); // the longer no shot has come, the more an attack flows
		const double sh = N.own[0] + N.own[1] > 8 ? N.own[0] / (N.own[0] + N.own[1]) - share : 0; // who has had the ball too much
		if (open) // the better side finds more gaps, all match long
			for (int s = 0; s < 2; s++) w[s] = cl(w[s] * (1 + .5 * better(s)) + std::max(0.0, better(s)) * .55, 0, 1);
		push[0] = w[0];
		push[1] = w[1];
		lean = cl(sh * 3, -.4, .4);
	}
	double wanted(int s) const { return goalsIn90[s] * (1.30 + .12 * std::max(0.0, goalsIn90[s] - 1.4)); } // measured over 420 matches: with 1.12 the pitch gave 15 % less than the rules
	double better(int s) const { return cl(std::log(goalsIn90[s] / goalsIn90[1 - s]) * .75, -.85, .85); }
	// the sliders from -1 to 1
	double hunts(int s) const { return open ? cl((tactic[s].press - .5) * 2, -1, 1) : 0; }
	double brk[2] = {0, 0}; // until when a side breaks: it has just won the ball and there is grass before it
	double breaks(int s) const { return open && playing && own == s && time < brk[s] ? (tactic[s].ball == 2 ? 1 : tactic[s].ball == 1 ? 0 : .3) : 0; }
	// nobody plays at one pace for ninety minutes: a side that has the ball safely looks up, and the moment it can break it is quick
	double hurry(int s) const { return open ? cl((tactic[s].tempo - .5) * 2 - .22 + 1.2 * breaks(s), -1, 1) : 0; }
	double edge(int s) const { return cl(push[s] - push[1 - s] + (s ? 1 : -1) * lean + (open ? .6 * better(s) : 0), -1, 1); } // -1 to 1: how much help this side gets just now
	// how good is a shot from here? About the share of such shots that goes in
	static double chance(double x, double z, double a) {
		const double d = L - x * a, g = H(d, z);
		if (d < .5) return 0;
		return std::atan2(7.32 * d, std::max(1.0, d * d + z * z - 13.4)) * .55 * std::exp(-g / 22);
	}
	int blockers(double x, double z, int s, double X, double Z) const {
		int n = 0;
		const double dx = X - x, dz = Z - z, D0 = H(dx, dz), D = D0 ? D0 : 1;
		for (const Man *f : men[1 - s]) {
			if (!f->i) continue;
			const double u = ((f->M.x - x) * dx + (f->M.z - z) * dz) / (D * D);
			if (u > .04 && u < .95 && H(x + dx * u - f->M.x, z + dz * u - f->M.z) < 1.1) n++;
		}
		return n;
	}
	// may he shoot, and how will it end? One of the endings on the list, or none
	Event *ending(int s, double c, double d) {
		if (d < 20 && c > (d < 14 ? .012 : .024) && !(tactic[s].shot == 2 && c < .05)) { // in front of the goal: he shoots. Nobody turns round here
			Event *g = next(s, GOAL);
			if (g && late(g) > -6) return g;
			Event *a = next(s, SAVE), *b = next(s, WIDE);
			if (Event *e = a && (!b || rnd() < .35 + c) ? a : b) return e;
			return addEvent(rnd() < .45 + c ? SAVE : WIDE, s, clock); // nothing on the list: a shot more. The manager's numbers hear of it
		}
		if (late(given(s)) > -.5 && rnd() < .85) return nullptr; // a foul is due: he keeps the ball and goes on
		Event *g = next(s, GOAL);
		const double l = late(g), dry = time - shotT;
		const bool eager = tactic[s].shot == 1; // he shall shoot whenever he sees the goal
		if (tactic[s].shot == 2 && !g && c < .085 && rnd() < .8) return nullptr; // he waits for a better place
		if ((d > (eager ? 29 : 25) && rnd() > .01) || (g && l > -3 && dry < 35 && ((d > 21 && l < 14) || (d > 17.5 && l < 7)))) return nullptr; // nobody shoots from forty metres
		if (g && ((l > -5 && c > cl(.12 - l * .012, .035, .15)) || (l > -14 && c > .26))) return g;
		if (l > -3 && dry < 35 && rnd() < .85) return nullptr; // a goal is due: he waits for a better moment
		if (time - (shotT ? shotT : -99) < 5 || rnd() > (eager ? (c > .03 ? 1 : c > .012 ? .55 : .10) : (c > .055 ? 1 : c > .035 ? .3 : c > .02 ? .08 : 0) * (d > 18 ? .55 : 1))) return nullptr; // from far out he only tries now and then
		Event *a = next(s, SAVE), *b = next(s, WIDE);
		return a && (!b || rnd() < .28 + c) ? a : b;
	}
	// ---- an open match. How good is this chance, before anybody knows what comes of it?
	double quality(int s, const Man *p, double c, bool nod) const {
		double g = 1;
		for (const Man *q : men[1 - s])
			if (!q->i) g = q->eye;
		return 3 * c * std::sqrt(std::max(0.0, c)) * (nod ? .42 * (1 + .35 * p->air) : 1 + .35 * (p->shoot + (p->far_ - p->shoot) * cl((H(A(s) * L - B.x, B.z) - 15) / 6, 0, 1))) * p->eye * g * (nod ? 1 : p->M.act ? .8 : 1);
	}
	// does he shoot from here? Whoever sees the goal does. Ten times a second he looks up
	bool dares(const Man *p, double c, double d) {
		const int s = p->s;
		const double dry = time - shotT;
		if (dry < (d < 12 ? .8 : 2.5)) return false;
		if (alone(p) && d > 15.5 && dist(closest(men[1 - s], p->M.x, p->M.z), p->M.x, p->M.z) > 1.8) return false; // nobody in front of him but the keeper: first he goes nearer
		if (late(given(s)) > -.5 && d > 14) return false; // somebody is about to bring him down
		const double far_ = p->sk[Man::K_LONG], shy = (tactic[s].shot == 2 ? 1.45 : tactic[s].shot == 1 ? .62 : 1) * (1 - .22 * p->sk[Man::K_HUNGRY]) * (d > 18 ? 1 - .38 * far_ : 1);
		if (tactic[s].shot == 1 && d > 14 && d < 32 && c > .011 && rnd() < .30) return true; // on sight means on sight
		if (d < 14) return c > .018 * shy;
		if (d < 20) return c > .045 * shy || (c > .022 * shy && rnd() < .22);
		if (d < 26 + 3 * far_) return c > .040 * shy ? rnd() < .30 : c > .024 * shy && rnd() < .05;
		return false;
	}
	// he shoots: only now it is decided
	Event *fate(int s, const Man *p, double c, bool nod) {
		const double like = quality(s, p, c, nod), usual = FLOW * std::pow(goalsIn90[s] / 1.335, .20);
		// so many good chances a side has had for every minute; the better ones come more often, so the scale is taken from the whole match and never from the score
		const double k = wanted(s) / 90 / ((usual * 40 + flowed[s] + like * .5) / (40 + clock)), q = cl(like * k, .01, .82);
		flowed[s] += like;
		xg[s] += q;
		const double r = rnd();
		return addEvent(r < q ? GOAL : r < q + (1 - q) * cl(.36 + like * .8, .36, .62) ? SAVE : WIDE, s, clock);
	}
	static constexpr double FLOW = .0142; // the usual sum of chances of one side in a minute, measured over many matches
	void settle(Event *e) { // a penalty or a free kick: the same, as the boot comes to the ball
		if (e->q <= 0) return;
		const double r = rnd();
		e->k = r < e->q ? GOAL : r < e->q + (1 - e->q) * e->held ? SAVE : WIDE;
		e->q = 0;
	}
	void note(Event *e, Man *by = nullptr, Man *help = nullptr) {
		if (e->done) return;
		e->done = true;
		e->m = cl(clock, .1, limit());
		if (by) e->by = by->id;
		if (help) e->help = help->id;
		if (e->k == GOAL && e->how != 3) sc[e->s]++;
		out.push_back({"note", "", e->s, e});
	}

	// ================================================================ who goes where
	static bool wide(double b, double w) { return b > 68 && std::fabs(w) > 14; } // the ball is out wide near their goal: men into the box
	// metres from his own goal line and to his right; b, w = the ball seen the same way; d = his side; l = the line behind which he would be offside
	static std::pair<double, double> attack(Role r, double b, double w, double d, double l, bool low) {
		switch (r) {
			case CB: return {cl(b - 18, 12, 56), d * (b < 40 ? 13 : 10) + .15 * w};
			case FB: return w * d > 5 ? std::pair{cl(b + 4, 20, 84), d * 28} : std::pair{cl(b - 9, 18, 72), d * (b > 60 ? 16 : 22)};
			case WB: return w * d > 0 ? std::pair{cl(b + 8, 26, 92), d * 29} : std::pair{cl(b - 2, 24, 82), d * 24};
			case DM: return {cl(b - 8, 22, 76), .35 * w};
			case HM: return {cl(b - (w * d > 0 ? 7 : 3), 24, 80), d * 7.5 + .28 * w};
			case CM: return wide(b, w) ? (w * d > 0 ? std::pair{84., d * 9} : std::pair{90., d * 6}) : std::pair{cl(b + (w * d > 0 ? 9 : 4), 32, std::max(40.0, l - 6)), d * 11 + .2 * w};
			case AM: return wide(b, w) ? std::pair{90., -sgn(w) * 1.5} : std::pair{cl(l - 9, b + 5, 90), .45 * w};
			case WG: return w * d > 0 ? std::pair{cl(l - 2.5, b + 4, 97), d * 28} : wide(b, w) ? std::pair{96.5, d * 5.5} : std::pair{cl(l - 2, b + 2, 96), d * 19};
			case WM: return w * d > 0 ? std::pair{cl(l - 5, b + 4, 96), d * 27} : wide(b, w) ? std::pair{95., d * 7} : std::pair{cl(l - 6, b, 92), d * 17};
			case ST: return wide(b, w) ? std::pair{96., sgn(w) * 2} : std::pair{l - (low ? 9 : 1), d * 6 + (low ? .5 : .22) * w};
			case S2: return wide(b, w) ? std::pair{91., -sgn(w) * 3} : std::pair{cl(l - 8, b + 4, 92), d * 6 + .4 * w};
			default: return {3, 0};
		}
	}
	static double back(double b) { return b < 22 ? cl(b * .52, 4.5, 12) : cl(.62 * b - 2.2, 11, 41); } // how far out the last line stands
	static std::pair<double, double> defend(Role r, double b, double w, double d) {
		switch (r) {
			case CB: return {back(b), d * 4.8 + (b < 30 ? .3 : .5) * w};
			case FB: return {back(b) + (w * d > 0 ? 1.4 : .6), d * 14 + (b < 30 ? .36 : .48) * w};
			case WB: return {back(b) + (w * d > 0 ? 3.5 : 1.5), d * 15.5 + (b < 30 ? .36 : .48) * w};
			case DM: return {back(b) + 8.5, .5 * w};
			case HM: return {back(b) + 10, d * 5.5 + .48 * w};
			case CM: return {back(b) + 11, d * 9.5 + .46 * w};
			case AM: return {back(b) + 19, .5 * w};
			case WG: return {back(b) + 13.5, d * 18 + .42 * w};
			case WM: return {back(b) + 11, d * 16 + .45 * w};
			case ST: return {std::min(back(b) + 28, b + 4), d * 4 + .5 * w};
			case S2: return {std::min(back(b) + 23, b + 1), d * 5 + .5 * w};
			default: return {3, 0};
		}
	}
	// what the manager's sliders do to a place: wider or narrower, higher or deeper. In the middle they change nothing
	std::pair<double, double> shaped(const Man *p, std::pair<double, double> o, double b) const {
		const Tactic &t = tactic[p->s];
		if (p->att) {
			o.first += (t.attitude - .5) * (p->role == CB ? 9 : p->role == FB || p->role == WB || p->role == DM || p->role == HM ? 28 : p->role == CM ? 26 : 13);
			o.second *= (open ? 1.07 : 1) + (t.width - .5) * (open ? .74 : .34);
			if (t.forwards && b > 34 && p->role != CB) { // the men behind the ball come along, or stay at home
				const bool rear = p->role == FB || p->role == WB || p->role == DM || p->role == HM;
				const double k = cl((b - 34) / 22, 0, 1);
				o.first += k * (t.forwards == 2 ? (rear ? 16 : p->role == CM ? 14 : 5) : (rear ? -14 : p->role == CM ? -14 : -5));
			}
			o.first += p->duty == 3 ? 13 * cl((b - 20) / 25, 0, 1) : p->duty == 4 ? -11 : p->duty == 5 ? 5 : p->duty == 2 ? -3 : 0; // goes forward, holds, waits up front, tracks back
			if ((t.way == 1 || t.way == 3) && b > 34 && p->role != CB) { // everybody a few steps towards the side he wants, and its full back comes along
				const double d = t.way == 3 ? 1 : -1, k = cl((b - 34) / 22, 0, 1);
				o.second = cl(o.second + d * 7.5 * k, -31, 31);
				if ((p->role == FB || p->role == WB) && p->side * d > 0) o.first += 9 * k;
			}
		} else {
			if (open) o.first += hunts(p->s) * (hunts(p->s) > 0 ? 8 : 4.5) * cl((b - 30) / 20, 0, 1); // who hunts moves up behind it, who waits lets them come
			o.first += p->duty == 2 ? -8 : p->duty == 5 ? 13 : p->duty == 4 ? -3 : 0; // tracks back, stays up front, holds his place
			o.first += (t.line - .5) * 13 * cl((b - 14) / 26, 0, 1) + (t.attitude - .5) * 7 * cl((b - 20) / 30, 0, 1);
			o.second *= 1 + (t.width - .5) * (open ? .30 : .14);
			const bool last_ = p->role == CB || p->role == FB || p->role == WB, front = p->role == ST || p->role == S2 || p->role == AM || p->role == WG || p->role == WM;
			if (t.tight) { // the lines and the men in them move together, or apart
				const double k = t.tight == 1 ? -1 : 1, l = back(b);
				if (!last_) o.first += (o.first - l) * .40 * k;
				o.second *= 1 + .18 * k;
			}
			if (t.win) o.second *= t.win == 1 ? .68 : p->role == CB ? 1.10 : 1.42; // they shut the middle, or the wings
			if (t.backs && (front || p->role == CM)) o.first += (t.backs == 2 ? -14 : 12) * (p->role == CM ? .5 : 1) * cl((66 - b) / 20, 0, 1);
			if (t.trap && last_ && b > 20) o.first = back(b) + 3 + (t.line - .5) * 13 * cl((b - 14) / 26, 0, 1); // one line, a step further up
		}
		return o;
	}
	// the line behind which a team-mate would be offside, in metres from our own goal line
	double offLine(int s) const {
		const double a = A(s);
		double x = -99, y = -99;
		for (const Man *f : men[1 - s]) {
			const double u = f->M.x * a;
			if (u > x) {
				y = x;
				x = u;
			} else if (u > y)
				y = u;
		}
		return std::max({y, B.x * a, 0.0}) + L;
	}
	std::pair<double, double> spot(Man *p) {
		const int s = p->s;
		double sees_x = bx, sees_z = bz;
		if (open && p->i && playing) {
			const double dt = time - p->wt;
			if (dt > 1 || dt < 0) {
				p->wx = bx;
				p->wz = bz;
			} else if (dt > 0) {
				const double own_ = .75 + .5 * std::fabs(std::sin(p->ph * 7.3 + p->num)), k = 1 - std::exp(-dt * own_ * cl(2.7 - dist(p, B.x, B.z) * .06, .4, 2.5));
				p->wx += (bx - p->wx) * k;
				p->wz += (bz - p->wz) * k;
			}
			p->wt = time;
			sees_x = p->wx;
			sees_z = p->wz;
		}
		const auto [b, w] = local(s, sees_x, sees_z);
		const double sway[2] = {std::cos(time * .23 + p->ph * 2) * .9, std::sin(time * .29 + p->ph) * .9};
		if (!p->i) { // the keeper: on the line from the ball to the goal, further out the further away the ball is
			const auto [bu, bz_] = local(s, B.x, B.z);
			const double g0 = H(bu, bz_), g = g0 ? g0 : 1, o = p->att && B.st != FREE ? cl(bu * .24, 3, 17) : bu < 34 ? cl(g * .13, .9, 4) : cl(g * .15, 3, 11);
			return world(s, std::max(.8, (bu / g) * o), cl((bz_ / g) * o, -5, 5));
		}
		double u, v;
		if (p->att) {
			const double l = offLine(s);
			if (time > p->lowT) {
				p->lowT = time + rn(3, 6);
				p->low = rnd() < .3;
			}
			const bool behind_ = p->role == CB || p->role == FB || p->role == WB || p->role == DM || p->role == HM || p->role == CM;
			const double b1 = open && behind_ ? 50 + (b - 50) * (b < 50 ? .85 : .72) : b; // the team is long: the men behind the ball do not go up and down with every pass
			std::tie(u, v) = shaped(p, attack(p->role, b1, w * (open ? .85 : 1), p->side, l, p->low), b);
			if (tactic[s].range && p->role != CB) { // everybody comes a little closer to the ball, or keeps away from it
				const double k = (tactic[s].range == 1 ? .56 : -.70) * cl((42 - H(u - b, v - w)) / 14, 0, 1);
				u += (b - u) * k;
				v += (w - v) * k;
			}
			if (const double k = breaks(s); k > 0 && !behind_) u += 20 * k; // up with it, in the whole width
			else if (k > 0 && (p->role == CM || p->role == WB || p->role == FB) && u > b - 22) u += 7 * k;
			u = std::min(std::max(u + p->ou, 8.0), l - .7);
			v = cl(v + p->ov, -31, 31);
			if (playing && time > p->aimT) {
				const bool near_ = !open || dist(p, B.x, B.z) < 20; // who is far away does not look for a new gap every second
				p->aimT = time + (near_ ? rn(.8, 1.4) : rn(2, 3.6));
				p->aim = pocket(p, u, v);
			}
			if (p->aim && playing) {
				u += p->aim->first;
				v += p->aim->second;
			}
			if (p->helpT > time) {
				u += (p->hx - u) * .85;
				v += (p->hz - v) * .85;
			}
		} else {
			std::tie(u, v) = shaped(p, defend(p->role, b, w, p->side), b);
			if (open && b > 30 && tactic[s].backs != 2) u += (p->role == ST ? 7 : p->role == S2 || p->role == AM ? 5 : p->role == WG || p->role == WM ? 3 : 0) * cl((b - 30) / 15, 0, 1); // the front men stay higher and save their legs
			const bool inLine = tactic[s].trap && b > 22 && (p->role == CB || p->role == FB || p->role == WB);
			u = std::max(u + p->ou * (inLine ? 0 : .6), 3.0);
			v = cl(v + p->ov * .7, -31, 31);
			if (const Man *q = p->mark) { // goal side of his man, tighter the nearer our goal is
				const auto [mu, mv] = local(s, q->M.x, q->M.z);
				const double g0 = H(mu, mv), g = g0 ? g0 : 1, gap = cl(mu * .05, .9, 3) * (1 + push[1 - s]), tu = mu - (mu / g) * gap, tv = mv - (mv / g) * gap * .9,
							 k = p->duty == 1 ? cl(1.6 - mu / 80, .55, .96) * (1 - .3 * push[1 - s]) : cl(1.25 - mu / 62, .25, .95) * cl(1.5 - H(tu - u, tv - v) / 13, 0, 1) * (1 - .3 * push[1 - s]);
				double k1 = std::min(.98, k * (1 + .3 * p->sk[Man::K_SHADOW]));
				if (open && playing) { // who hunts takes away the men round the ball as well: a short way out is no way out. Who waits stays in his line
					const double near_ball = cl((30 - dist(q, B.x, B.z)) / 10, 0, 1), P = hunts(s);
					if (P > 0 && H(tu - u, tv - v) < 18) k1 = std::max(k1, .92 * P * near_ball);
					else if (P < 0 && b > 34) k1 *= 1 + .55 * P;
				}
				const bool step_ = tactic[s].trap && p->duty != 1 && (p->role == CB || p->role == FB || p->role == WB) && b > 22; // nobody leaves the line for one man
				u += (tu - u) * k1 * (step_ ? .15 : 1);
				v += (tv - v) * k1;
			}
		}
		return world(s, cl(u + sway[0], 1.5, 101), cl(v + sway[1], -32, 32));
	}
	// the man on the ball is never alone: the three nearest make triangles around him. One on each side in front of him, one beside him;
	// in a compact team close by, in a wide one further out
	void support(int s) {
		const Man *p = B.p;
		if (!p || !p->i || p->s != s) return;
		const auto [bu, bw] = local(s, B.x, B.z);
		const double cp = cl((.5 - tactic[s].width) * 2, -1, 1), d = 12.6 - 2.7 * cp + (tactic[s].pass == 1 ? -1.5 : tactic[s].pass == 2 ? 2 : 0) + (tactic[s].range == 1 ? -5 : tactic[s].range == 2 ? 8 : 0), off = offLine(s) - .8;
		auto l = filter(men[s], [&](Man *q) { return q != p && q->i && !q->run && !q->job && !q->M.act && (q->role != CB || bu < 45); });
		auto far_ = [&](const Man *q) { return dist(q, B.x, B.z) - (q->helpT > time ? 3 : 0) + (local(s, q->M.x, 0).first < bu - 14 ? 6 : 0); };
		std::stable_sort(l.begin(), l.end(), [&](Man *x, Man *y) { return far_(x) < far_(y); });
		if (l.size() > 3) l.resize(3);
		static const double W_[3] = {.72, -.72, 1.75}; // the angle from straight ahead
		const double out = bw > 0 ? -1 : 1; // the third one stands towards the middle of the pitch
		bool used[3] = {};
		for (Man *q : l) {
			if (far_(q) > 27) continue;
			const auto [qu, qw] = local(s, q->M.x, q->M.z);
			int k = -1;
			double top = 1e9, X = 0, Z = 0;
			for (int i = 0; i < 3; i++) {
				if (used[i]) continue;
				for (int n = -1; n <= 1; n++) { // where the way to him is open
					const double g = (i == 2 ? out * W_[2] : W_[i]) + n * .3, x = std::min(bu + std::cos(g) * d, off), z = bw + std::sin(g) * d;
					if (std::fabs(z) > 31.5 || x > 99) continue;
					double lane = 9, room_ = 9;
					for (const Man *f : men[1 - s]) {
						const auto [fu, fw] = local(s, f->M.x, f->M.z);
						const double t = cl(((fu - bu) * (x - bu) + (fw - bw) * (z - bw)) / (d * d), 0, 1);
						if (t > .1) lane = std::min(lane, H(bu + (x - bu) * t - fu, bw + (z - bw) * t - fw));
						room_ = std::min(room_, H(x - fu, z - fw));
					}
					const double c = H(x - qu, z - qw) - std::min(lane, 2.5) * 2.2 - std::min(room_, 5.0) * .8 - (q->helpT > time ? std::max(0.0, 3 - H(x - q->hx, z - q->hz)) : 0);
					if (c < top) {
						top = c;
						k = i;
						X = x;
						Z = z;
					}
				}
			}
			if (k < 0) continue;
			used[k] = true;
			q->hx = X;
			q->hz = Z;
			q->helpT = time + .7;
		}
	}
	// around his place: where is he free, with an open way for the ball?
	std::pair<double, double> pocket(Man *p, double u, double v) {
		const int s = p->s;
		const std::pair<double, double> now = p->aim ? *p->aim : std::pair{0., 0.};
		const auto [bu, bw] = local(s, B.x, B.z);
		std::vector<std::pair<double, double>> F, M_;
		for (Man *f : men[1 - s]) F.push_back(local(s, f->M.x, f->M.z));
		for (Man *q : men[s])
			if (q != p) M_.push_back(local(s, q->M.x, q->M.z));
		const double far = p->role == CB ? 3.5 : p->duty == 6 ? 13 : tactic[s].loose ? 11 : 6.5, off = offLine(s) - .5, turn = rn(0, 1);
		auto best = now;
		double top = -9;
		for (int k = -1; k < 8; k++) {
			const double r = k < 0 ? 0 : far * (k % 2 ? 1 : .6), g = ((k + turn) * PI) / 4, dx = std::cos(g) * r, dz = std::sin(g) * r, x = std::min(u + dx, off), z = cl(v + dz, -32, 32), lx = x - bu, lz = z - bw, D0 = H(lx, lz), D = D0 ? D0 : 1;
			double lane = 9, open = 9, mate = 9;
			for (const auto &[fx, fz] : F) {
				const double q = cl(((fx - bu) * lx + (fz - bw) * lz) / (D * D), 0, 1);
				if (q > .08) lane = std::min(lane, H(bu + lx * q - fx, bw + lz * q - fz));
				open = std::min(open, H(x - fx, z - fz));
			}
			for (const auto &[fx, fz] : M_) mate = std::min(mate, H(x - fx, z - fz));
			const double c = std::min(lane, 3.0) / 3 + (std::min(open, 7.0) / 7) * .9 - (std::max(0.0, 8 - mate) / 8) * 1.1 - H(dx - now.first, dz - now.second) / 14 - std::fabs(D - 15) * .012;
			if (c > top) {
				top = c;
				best = {x - u, z - v};
			}
		}
		return best;
	}

	// ================================================================ ten times a second: who has seen what, who goes for the ball, who marks whom, who runs
	void sense() {
		for (Man *p : all()) {
			const bool v = own == p->s;
			if (p->att == v)
				p->sees = 0;
			else if (!p->sees)
				p->sees = time + (v && breaks(p->s) > .5 && p->i ? rn(.08, .3) : p->i ? rn(.15, .6) * (v ? 1 : 1 - .5 * hunts(p->s)) + (v ? 0 : .5 * push[1 - p->s]) + (open ? cl((dist(p, B.x, B.z) - 18) * .05, 0, 1.3) : 0) : .1); // far away he first waits to see whether his side really has it
			else if (time > p->sees) {
				p->att = v;
				p->sees = 0;
				p->run.reset();
				p->aim.reset();
			}
		}
		if (playing && (view == V_CORNER || view == V_SPOT || view == V_NEAR) && !B.lies) { // whoever forgot it: in open play the picture belongs to the camera in the stand
			if (++odd_ > 25) view = V_TV;
		} else
			odd_ = 0;
		if (beat++ % 3 == 0) direct();
		for (int s = 0; s < 2; s++) roam(s);
		if (!playing) return;
		// a ball that lies still in play and nobody fetches: whoever ought to is freed of what he was told before
		lying = B.st == FREE && B.y < .3 && H(B.vx, B.vz) < .3 ? lying + .1 : 0;
		if (B.st != FREE) left_ = 0;
		if (lying > 3) {
			for (Man *p : {go_[0], go_[1], B.to, closest(men[0], B.x, B.z), closest(men[1], B.x, B.z)})
				if (p) {
					p->job.reset();
					p->run.reset();
					p->out = 0;
				}
			B.to = nullptr;
			B.aim.reset();
			stale = true;
			lying = 0;
			if (++left_ > 2) { // whatever holds them: the game goes on from the line
				left_ = 0;
				Man *k = closest(men[own], B.x, B.z); // it never went out, so nobody may throw it in: the nearest man takes it
				if (k) live(k);
				return;
			}
		}
		if (B.st == FREE)
			chase();
		else
			go_[0] = go_[1] = nullptr;
		const int d = 1 - own;
		const double a = A(d), bu = B.x * a + L;
		auto &D = men[d];
		// marking: their most dangerous man first, the nearest free defender takes him
		for (Man *p : D) p->mark = nullptr;
		for (Man *p : D) // who has been told to follow somebody follows him
			if (p->duty == 1 && p->i)
				for (Man *q : men[own])
					if (q->id == p->prey && q != B.p) p->mark = q;
		auto T = filter(men[own], [&](Man *q) { return q->i && q != B.p; });
		std::stable_sort(T.begin(), T.end(), [&](Man *p, Man *q) { return (p->M.x - q->M.x) * a < 0; });
		const auto free_ = filter(D, [&](Man *p) { return p->i && p != press && p->role != ST && p->role != S2; });
		for (Man *q : T) {
			if (std::any_of(D.begin(), D.end(), [&](Man *p) { return p->mark == q; })) continue;
			Man *b = nullptr;
			double c = 12;
			for (Man *p : free_) {
				if (p->mark) continue;
				const double x = p->place ? p->place->first : p->M.x, z = p->place ? p->place->second : p->M.z, e = H(x - q->M.x, z - q->M.z) * .6 + H(p->M.x - q->M.x, p->M.z - q->M.z) * .4;
				if (e < c) {
					c = e;
					b = p;
				}
			}
			if (b) b->mark = q;
		}
		// pressing: one man goes to the ball, a second covers behind him. High up they only shut the way
		if (B.p && B.st != HAND && B.p->s != d) {
			auto l = filter(D, [&](Man *p) { return p->i && !p->M.act && time > p->out; });
			std::vector<std::pair<double, Man *>> v;
			for (Man *p : l) v.push_back({eta(p, B.x, B.z, 1) - (p == press ? .4 : 0) + (p->M.x * a > B.x * a + 1 ? .45 : 0), p});
			std::stable_sort(v.begin(), v.end(), [](const auto &x, const auto &y) { return x.first < y.first; });
			press = v.empty() ? nullptr : v[0].second;
			cover = nullptr;
			for (size_t i = 1; i < v.size(); i++)
				if (dist(v[i].second, B.x, B.z) < 16 && v[i].second->role != CB) {
					cover = v[i].second;
					break;
				}
			hard = bu < (open ? 44 : 80) + (tactic[d].press - .5) * (open ? 74 : 46) || push[d] > .2 || time - lostT < 3.5 + hunts(d) * 3.4 || (tactic[d].win && bu < 80 && (tactic[d].win == 1 ? std::fabs(B.z) < 13 : std::fabs(B.z) > 17)); // where they want to win it they go in
		} else
			press = cover = nullptr;
		if (B.p && B.p->i && B.st == FEET) {
			runs(own);
			if (open && beat % 3 == 0) support(own);
		}
		tackles();
	}
	// men who may leave their places: now and then two of those in front change over, and later back again
	struct Pair {
		Man *a = nullptr, *b = nullptr;
		double t = 0;
	} roam_[2];
	void roam(int s) {
		Pair &r = roam_[s];
		if (!playing || !open || time < r.t || own != s) return;
		auto over = [&] {
			std::swap(r.a->role, r.b->role);
			std::swap(r.a->side, r.b->side);
			std::swap(r.a->ou, r.b->ou);
			std::swap(r.a->ov, r.b->ov);
			r.a->aim.reset();
			r.b->aim.reset();
		};
		r.t = time + rn(16, 28);
		if (r.a) {
			if (!r.a->off && !r.b->off) over();
			r.a = r.b = nullptr;
			return;
		}
		if (!tactic[s].loose) return;
		auto l = filter(men[s], [](Man *p) { return p->i && (p->role == CM || p->role == AM || p->role == WG || p->role == WM || p->role == ST || p->role == S2); });
		if (l.size() < 2) return;
		r.a = l[size_t(pick(int(l.size())))];
		r.b = closest(filter(l, [&](Man *p) { return p != r.a && (p->role != r.a->role || p->side != r.a->side); }), r.a->M.x, r.a->M.z);
		if (!r.b) {
			r.a = nullptr;
			return;
		}
		over();
	}
	// a run: behind the last line, past the man on the wing, or into the box
	void runs(int s) {
		Man *p = B.p;
		const double line = offLine(s), bu = local(s, B.x, B.z).first;
		const bool calm = dist(closest(men[1 - s], B.x, B.z), B.x, B.z) > 2.4;
		// somebody shows for the ball: he leaves his man and comes towards it, where the way to him is open
		int shows = 0;
		for (Man *q : men[s]) shows += q->run && q->run->show;
		if (shows < (calm ? 1 : 2) && rnd() < (calm ? .05 : .22)) {
			Man *who = nullptr;
			double wx = 0, wz = 0, top = .9;
			for (Man *q : men[s]) {
				const Role r = q->role;
				if (!q->i || q == p || q->run || q->M.act || q->job || r == CB) continue;
				const double D = dist(q, B.x, B.z);
				if (D < 11 || D > 27) continue;
				if (open && local(s, q->M.x, 0).first < bu - 4) continue; // who is behind the ball stays there: nobody comes to fetch a pass back
				const double g0 = std::atan2(q->M.x - B.x, q->M.z - B.z);
				for (int k = -2; k <= 2; k++) {
					const double g = g0 + k * .28, d = cl(D * .55, 8, 13), x = B.x + std::sin(g) * d, z = B.z + std::cos(g) * d;
					if (std::fabs(x) > 50 || std::fabs(z) > 32) continue;
					double lane = 9, open = 9, mate = 9;
					for (const Man *f : men[1 - s]) {
						const double t = cl(((f->M.x - B.x) * (x - B.x) + (f->M.z - B.z) * (z - B.z)) / (d * d), 0, 1);
						lane = std::min(lane, H(B.x + (x - B.x) * t - f->M.x, B.z + (z - B.z) * t - f->M.z));
						open = std::min(open, H(x - f->M.x, z - f->M.z));
					}
					for (const Man *f : men[s])
						if (f != q && f != p) mate = std::min(mate, H(x - f->M.x, z - f->M.z));
					const double c = std::min(lane, 3.0) / 3 * .8 + std::min(open, 6.0) / 6 * .8 - (mate < 6 ? (6 - mate) * .14 : 0) - H(x - q->M.x, z - q->M.z) * .02;
					if (c > top) {
						top = c;
						who = q;
						wx = x;
						wz = z;
					}
				}
			}
			if (who) {
				Run o;
				o.x = wx;
				o.z = wz;
				o.t = time + rn(1.1, 1.6);
				o.show = true;
				who->run = o;
			}
		}
		for (Man *q : men[s]) {
			if (!q->i || q == p || q->run || q->M.act || q->job) continue;
			const auto [u, w] = local(s, q->M.x, q->M.z);
			const Role r = q->role;
			if ((r == ST || r == WG || r == WM || r == S2 || r == AM || r == CM) && (calm || breaks(s) > 0) && line - u < 11 + 9 * breaks(s) && line < 97 && line - bu < 40 && bu > 30 - 12 * breaks(s) && rnd() < (.035 + .09 * breaks(s) + .06 * push[s] + (tactic[s].attitude - .5) * .03) * (open ? 1.25 * (1 + .9 * q->sk[Man::K_SPEED]) : 1) * (open && next(s, OFFSIDE) ? 2.5 : 1)) {
				const bool deep = line > 86;
				const double t = sgn(w ? w : 1) * std::max(0.0, std::fabs(w) - rn(4, deep ? 9 : 12)), uu = std::min(line + (deep ? rn(4, 7) : rn(7, 12)), 99.0);
				const auto [x, z] = world(s, uu, t);
				Event *e = next(s, OFFSIDE);
				Run o;
				o.x = x;
				o.z = z;
				o.t = time + rn(1.6, 2.4);
				o.deep = true;
				o.bend = time + rn(.35, .8); // first along the line, away from his man, then through
				o.bz = q->M.z + (rnd() < .6 ? -1 : 1) * sgn(w ? w : 1) * A(s) * rn(3, 6);
				o.early = e && time - flagT > 20 && rnd() < .9 ? e : nullptr;
				q->run = o;
				return;
			}
			if ((r == FB || r == WB) && (p->role == WG || p->role == WM) && p->side == q->side && bu > 48 && u > bu - 18 && u < bu + 3 && rnd() < .08) {
				const auto [x, z] = world(s, std::min(bu + 14, 98.0), q->side * 30.5);
				q->run = Run{x, z, time + 2.6, false, nullptr};
				return;
			}
		}
	}
	// ---- the ball on grass: it loses .6 m/s a second and 18 % of its speed. The two questions a passer asks: how long will it take, and how hard must I hit it
	static inline double C0 = .6, C1 = .18; // how the grass slows the ball: ground() changes it with the weather
	static double rollTime(double v, double D) {
		double t = (D / v) * 1.15;
		for (int i = 0; i < 6; i++) {
			const double e = std::exp(-C1 * t), x = ((v + C0 / C1) * (1 - e)) / C1 - (C0 / C1) * t, s = (v + C0 / C1) * e - C0 / C1;
			if (s < .3) return 9;
			t += (D - x) / s;
		}
		return t > 0 && t < 9 ? t : 9;
	}
	static double rollSpeed(double D, double end) {
		double v = end + (2.1 * D) / (end + 6);
		for (int i = 0; i < 6; i++) {
			const double f = (v - end) / C1 - (C0 / (C1 * C1)) * std::log((C0 + C1 * v) / (C0 + C1 * end)) - D;
			v -= (f * (C0 + C1 * v)) / v;
		}
		return v;
	}
	// a pass is hit so that it still has pace when it comes: ten metres leave the foot with fifteen metres a second. end = into a run it comes softer
	static double firm(double D, double end = 0) { return cl(rollSpeed(D, end ? end : cl(8.6 + D * .30, 10.4, 16.5)), 10.8, 25); }
	// how long a man needs from standing (measured on our recorded men): he gains 4.4 metres a second in every second until he runs
	static double stands(double d, double top) { return d < 5 ? std::sqrt(std::max(0.0, d) / 2.2) : 1.508 + (d - 5) / (7.5 + (top - 7.7) * .6); }
	// and from the way he is moving now: he who runs already has that part of the way behind him, he who runs the other way has to stop first, and what goes sideways has to be turned
	static double eta(const Man *p, double x, double z, double slack) {
		const Mover &M = p->M;
		const double dx = x - M.x, dz = z - M.z, D = H(dx, dz), d = D - slack;
		if (d <= 0) return 0;
		const double v = (M.vx * dx + M.vz * dz) / D, side = std::fabs(M.vx * dz - M.vz * dx) / D, turn = TURN * side * std::min(1.0, d / 1.5);
		if (v < 0) return std::max(.04, -v / 6 + stands(d + v * v / 12, p->top) + turn);
		const double t = std::min(v, 6.6) / 4.4;
		return std::max(.04, stands(d + 2.2 * t * t, p->top) - t + turn);
	}
	// can he be there exactly then? A man who runs does not only need time to come, he must not be past it either. Where he will be if he does nothing, and how far he can change that until then: so many metres he will miss it by
	static inline double TURNS = 5.4; // how much he can change his speed in a second
	static double misses(const Man *p, double x, double z, double l) {
		const Mover &M = p->M;
		const double t = std::max(0.0, l - .05);
		return std::max(0.0, H(x - M.x - M.vx * l, z - M.z - M.vz * l) - .5 * TURNS * t * t - .5);
	}
	void foresee() {
		Ball b;
		b.x = B.x;
		b.y = B.y;
		b.z = B.z;
		b.vx = B.vx;
		b.vy = B.vy;
		b.vz = B.vz;
		b.ax = B.ax;
		b.az = B.az;
		path_.clear();
		for (int i = 0; i < 48; i++) {
			path_.push_back({b.x, b.y, b.z});
			for (int k = 0; k < 4; k++) roll(b, .02);
		}
		pathT = time;
		stale = false;
	}
	Meet arrive(const Man *p, bool high) const {
		const double t0 = time - pathT;
		double late = 1e9, lx = 0, ly = 0, lz = 0;
		for (int i = std::max(0, int(std::ceil(t0 / .08))); i < int(path_.size()); i++) {
			const auto &[x, y, z] = path_[i];
			if (y > (high ? 2.15 : .75) || std::fabs(x) > L + .5 || std::fabs(z) > W + .4) continue;
			const double l = i * .08 - t0, e = std::max(eta(p, x, z, .55) - l, misses(p, x, z, l) * .22) + (p == B.to ? 0 : .15);
			if (e <= .04) return {x, y, z, time + l, false};
			if (e < late) {
				late = e;
				lx = x;
				ly = y;
				lz = z;
			}
		}
		if (late < 1.2) return {lx, ly, lz, time + 4, true}; // he comes too late everywhere: he goes where he is the least late, not to the end of its way
		const auto &[x, y, z] = path_.back();
		return {cl(x, -L, L), y, cl(z, -W, W), time + std::max(4.0, eta(p, x, z, .5)), true};
	}
	void chase() {
		if (stale || path_.empty() || time - pathT > 3) foresee();
		Man *first[2] = {nullptr, nullptr};
		for (int s = 0; s < 2; s++) {
			double c = 1e9;
			for (Man *p : men[s]) {
				if (p->M.act || time < p->out || (p == B.by && time < B.byT + .5) || (B.by && p->s != B.by->s && time < B.byT + .24 + .2 * push[B.by->s])) continue;
				if (!p->i && !(local(s, B.x, B.z).first < 38)) continue;
				const Meet m = arrive(p, false);
				if (!p->i && (local(s, m.x, m.z).first > 15 || std::fabs(m.z) > 19)) continue;
				const double t = m.t - (p == B.to ? (B.why == W_PASS ? 1.4 : .7) : 0) - (p == go_[s] ? .15 : 0); // it was meant for him: the others leave it to him
				if (t < c) {
					c = t;
					first[s] = p;
					p->meet = m;
				}
			}
		}
		// the receiver meets the ball where it was meant to come, unless somebody is about to get there before him
		Man *q = B.to;
		if (q && first[q->s] == q && B.aim && !q->meet->no) {
			Man *f = first[1 - q->s];
			if (!f || f->meet->t > q->meet->t + .3) {
				const double before = f && !f->meet->no ? f->meet->t - time - .3 : 1e9; // a man steps in there: he has to have it before that, so he comes to meet it
				const double t0 = time - pathT;
				Meet b = *q->meet;
				double c = 1e9;
				for (int i = int(std::ceil(t0 / .08)); i < int(path_.size()); i++) {
					const double l = i * .08 - t0;
					if (l < q->meet->t - time || path_[i][1] > .75) continue;
					if (l > before && c < 1e8) break;
					const double l1 = std::max(.2, l), e = H(path_[i][0] - B.aim->first, path_[i][2] - B.aim->second) + SUITS * H((path_[i][0] - q->M.x) / l1 - q->M.vx, (path_[i][2] - q->M.z) / l1 - q->M.vz) + 3 * misses(q, path_[i][0], path_[i][2], l); // and so that he need not brake or turn for it
					if (e < c) {
						c = e;
						b = {path_[i][0], path_[i][1], path_[i][2], time + l, false};
					}
				}
				q->meet = b;
			}
		}
		go_[0] = first[0];
		go_[1] = first[1];
	}

	// ================================================================ moving
	// go there at this speed. Nobody starts, stops or turns at once: the wish may only differ from the present speed by so much
	// ---------------------------------------------------------------- what stands in the way
	static constexpr double DEEP = L + 2.0, BROAD = 3.72, BODY = .34; // the goal: how far back the net stands, how broad it is; and how much room a man needs
	static bool inGoal(double x, double z) { return std::fabs(x) > L && std::fabs(x) < DEEP && std::fabs(z) < BROAD; }
	// does the way from here to there lead through a side or the back of the net? Only its mouth is open
	static bool blocked(double x0, double z0, double x1, double z1) {
		const double a = x0 + x1 > 0 ? 1 : -1, X0 = x0 * a, X1 = x1 * a;
		if (std::max(X0, X1) < L) return false;
		if ((X0 - DEEP) * (X1 - DEEP) < 0 && std::fabs(z0 + (z1 - z0) * (DEEP - X0) / (X1 - X0)) < BROAD + .2) return true;
		for (const double w : {-BROAD, BROAD})
			if ((z0 - w) * (z1 - w) < 0) {
				const double X = X0 + (X1 - X0) * (w - z0) / (z1 - z0);
				if (X > L - .15 && X < DEEP + .15) return true;
			}
		return false;
	}
	// the next place on the way around the goal
	static std::pair<double, double> around(double x, double z, double tx, double tz) {
		if (!blocked(x, z, tx, tz)) return {tx, tz};
		const double a = x + tx > 0 ? 1 : -1;
		if (inGoal(x, z)) return {a * (L - .9), cl(z, -2.9, 2.9)}; // out through the mouth
		double best = 1e9;
		std::pair<double, double> to{tx, tz};
		for (const double cx : {L - .7, DEEP + .75})
			for (const double cz : {-BROAD - .75, BROAD + .75}) {
				if (H(a * cx - x, cz - z) < .5 || blocked(x, z, a * cx, cz)) continue;
				const double d = H(a * cx - x, cz - z) + H(tx - a * cx, tz - cz) + (blocked(a * cx, cz, tx, tz) ? 6 : 0);
				if (d < best) {
					best = d;
					to = {a * cx, cz};
				}
			}
		return to;
	}
	// he sees who will cross his way within the next second and goes around him, on the side that is the shorter
	void dodge(const Man *p, double &dx, double &dz) const {
		const double v = H(dx, dz);
		if (v < .7 || p->M.arms == A_WALL || showing) return;
		const Mover &M = p->M;
		double sx = 0, sz = 0;
		for (const Man *q : G_all) {
			if (q == p || q->off) continue;
			const double rx = q->M.x - M.x, rz = q->M.z - M.z;
			if (rx > 9 || rx < -9 || rz > 9 || rz < -9) continue;
			const bool hunted = q == B.p && q->s != p->s; // him he wants to reach
			const double wx = dx - q->M.vx, wz = dz - q->M.vz, w2 = wx * wx + wz * wz, near_ = rx * wx + rz * wz;
			if (w2 < .25 || near_ <= 0) continue;
			const double t = near_ / w2;
			if (t > 1.3) continue;
			const double mx = rx - wx * t, mz = rz - wz * t, miss = H(mx, mz), need = hunted ? .62 : p == B.p ? .90 : 1.08;
			if (miss >= need) continue;
			const double w = std::sqrt(w2), side = wz * rx - wx * rz > 0 ? -1 : 1, k = (need - miss) / need * cl(1.5 - t, .2, 1.3) * (p == B.p ? 1.5 : 3.0);
			sx += side * wz / w * k;
			sz -= side * wx / w * k;
		}
		const double s = H(sx, sz);
		if (s < .01) return;
		const double m = std::min(1.0, v * .75 / s);
		dx += sx * m;
		dz += sz * m;
		const double n = H(dx, dz), f = std::min(v, n) / std::max(.01, n);
		dx *= f;
		dz *= f;
	}
	// posts and nets are solid
	void solid() {
		for (Man *p : G_all) {
			Mover &M = p->M;
			const double px = p->px, pz = p->pz;
			p->px = M.x;
			p->pz = M.z;
			const double X = std::fabs(M.x), a = M.x > 0 ? 1 : -1;
			if (p->off || X < L - .6 || X > DEEP + .6 || std::fabs(M.z) > BROAD + .6) continue;
			if (H(M.x - px, M.z - pz) > 1 || px * a < 0) continue; // he has been put there
			double nx = X, nz = M.z;
			const double PX = px * a, r = M.act ? .12 : BODY;
			const bool was = inGoal(px, pz);
			if (was) { // inside: the net holds him
				nx = std::min(nx, DEEP - r);
				if (nx > L + .1) nz = cl(nz, -BROAD + r, BROAD - r);
			} else if (nx > L && nx < DEEP + r && std::fabs(nz) < BROAD + r && PX >= L) { // from outside
				if (PX >= DEEP)
					nx = DEEP + r;
				else
					nz = (pz > 0 ? 1 : -1) * (BROAD + r);
			}
			for (const double w : {-BROAD, BROAD}) { // the post
				const double ex = nx - L, ez = nz - w, e = H(ex, ez), q = M.act ? .14 : .30;
				if (e < q) {
					nx = L + (e > .01 ? ex / e : -1) * q;
					nz = w + (e > .01 ? ez / e : 0) * q;
				}
			}
			const double mx = nx * a - M.x, mz = nz - M.z;
			if (mx == 0 && mz == 0) continue;
			M.x += mx;
			M.sx += mx;
			M.z += mz;
			M.sz += mz;
			p->px = M.x;
			p->pz = M.z;
		}
	}
	void go(Man *p, double x, double z, double v, double face = NAN, int tight = 0) {
		Mover &M = p->M;
		if (std::fabs(M.x) > L - 6 || std::fabs(x) > L - .3) {
			const auto w = around(M.x, M.z, x, z);
			if (w.first != x || w.second != z) {
				x = w.first;
				z = w.second;
				tight = std::max(tight, 1);
				v = cl(v, 1.4, 4.5);
			}
		}
		const double X = x - M.x, Z = z - M.z, d = H(X, Z);
		double dx = 0, dz = 0;
		if (p->still) {
			if (d < (tight ? .3 : 1.6))
				v = 0;
			else
				p->still = false;
		} else if (d < (tight ? .12 : .45)) {
			p->still = true;
			v = 0;
		}
		if (v > 0) {
			v = std::min(v, tight == 2 ? 99.0 : std::sqrt(2 * 3.6 * std::max(.02, d - .05)));
			dx = (X / d) * v;
			dz = (Z / d) * v;
		}
		if (tight != 2)
			for (int s = 0; s < 2; s++)
				for (const Man *q : men[s]) {
					if (q == p) continue;
					const double ex = M.x - q->M.x, ez = M.z - q->M.z, e = H(ex, ez), r = q->s == p->s ? 2.4 : 1.1;
					if (e < r && e > .01) {
						const double k = ((r - e) / r) * 1.6;
						if (v > 0 || k > .6) {
							dx += (ex / e) * k;
							dz += (ez / e) * k;
						}
					}
				}
		wish(p, dx, dz, face, tight == 2 ? (dx * M.vx + dz * M.vz < M.vx * M.vx + M.vz * M.vz ? 2.5 : 2.1 - H(M.vx, M.vz) * .08) : 0);
	}
	void wish(Man *p, double dx, double dz, double face, double lim) {
		Mover &M = p->M;
		dodge(p, dx, dz);
		const double ex = dx - M.vx, ez = dz - M.vz, e = H(ex, ez), sp = H(M.vx, M.vz), l = lim ? lim : (ex * M.vx + ez * M.vz < 0 ? 1.5 : 1.2 - sp * .04);
		if (e > l) {
			dx = M.vx + (ex / e) * l;
			dz = M.vz + (ez / e) * l;
		}
		const double s = H(dx, dz);
		if (std::isnan(face)) {
			if (s > 2) { // his hips go where he runs, his chest and his eyes keep to the ball
				face = std::atan2(dx, dz);
				if (s > 2.6 && B.p != p) face += cl(wrap(eye(p) - face), -1.1, 1.1) * (open ? cl(.5 - (s - 2.6) * .25, 0, .5) : .55);
			} else
				face = eye(p);
		}
		M.want(dx, dz, face);
	}
	double eye(const Man *p) const { return std::atan2(B.x - p->M.x, B.z - p->M.z); }
	void think() {
		const bool free_ = B.st == FREE, play = playing;
		for (Man *p : all()) {
			Mover &M = p->M;
			if (!p->i) { // a shot may come: the keeper bends his knees and has his hands ready
				const double u = local(p->s, B.x, B.z).first;
				const bool may = p->set || (play && own != p->s && B.p != p && B.st != HAND && u < 38 && H(M.vx, M.vz) < 2.6);
				M.ready = !may ? 0 : p->set ? 1 : cl((39 - u) / 11, 0, 1);
				if (may && !M.act)
					M.arms = A_SET;
				else if (M.arms == A_SET)
					M.arms = A_NONE;
			}
			if (M.act) continue;
			M.low = p->i ? p == press && dist(p, B.x, B.z) < 4 : own != p->s && play && local(p->s, B.x, B.z).first < 34;
			if (p->job) {
				const Job j = *p->job;
				const double d = dist(p, j.x, j.z);
				double v = j.v;
				if (j.easy && ((d < 1 && H(M.vx, M.vz) < 1.2) || view == V_PARTY)) { // or he runs out and stops where he is
					wish(p, 0, 0, !std::isnan(j.face) ? j.face : eye(p), 1);
					continue;
				}
				const bool timed = !std::isnan(j.T) && j.T != 0;
				if (timed) {
					const double l = j.T - time;
					v = l > .05 ? cl((d / l) * 1.08, 0, 8) : 6;
				}
				go(p, j.x, j.z, v, !std::isnan(j.face) ? j.face : d < 2 && !j.fast ? eye(p) : NAN, timed || M.arms == A_WALL || showing || view == V_OFF || view == V_PILE ? 2 : 1);
				continue;
			}
			if (p == B.p && B.st != FREE) {
				if (play && !p->busy) onBall(p);
				Ctl C = p->C ? *p->C : Ctl{M.yaw, 0};
				if (B.st == FEET && B.next > 0 && M.run && !B.lies) { // with the ball he changes his way only when he touches it
					C.d = B.dir;
					C.v = std::min(C.v + .8, B.v);
				}
				wish(p, std::sin(C.d) * C.v, std::cos(C.d) * C.v, C.v > .6 ? C.d : NAN, C.sharp ? 2.5 : 2);
				continue;
			}
			if (play && free_ && go_[p->s] == p && p->meet) {
				const Meet m = *p->meet;
				const double d = dist(p, m.x, m.z), l = m.t - time;
				Man *rival = go_[1 - p->s];
				if (p == B.to || !B.to || (p->s != B.to->s && rival && rival->meet && m.t < rival->meet->t + .3) || p->s == own) {
					go(p, m.x, m.z, l > .12 && !m.no ? cl((d / l) * 1.12, d > .5 ? 1.4 : 0, p->top) : p->top, /* he who is late runs */ d < 2.2 ? eye(p) : NAN, 2);
					continue;
				}
				Man *q = B.to;
				const auto g = local(p->s, q->meet ? q->meet->x : q->M.x, q->meet ? q->meet->z : q->M.z);
				const double k0 = H(g.first, g.second), k = k0 ? k0 : 1;
				const auto [x, z] = world(p->s, g.first - (g.first / k) * 1.5, g.second - (g.second / k) * 1.5);
				const double e = dist(p, x, z);
				go(p, x, z, cl(e * (1.1 + .5 * std::max(0.0, hunts(p->s))), 1.5, hunts(p->s) > .2 ? p->top : hard == 0 ? 5 + 2 * std::min(0.0, hunts(p->s)) : p->top), NAN, e > 1 ? 2 : 0);
				continue;
			} // too late for the ball: he closes the receiver down
			if (play && free_ && p == B.to && B.why == W_PASS && p->i && time - B.byT < 2.5) { // somebody else will be there sooner; but it was played to him, so he looks for it and comes
				double best = 1e9, x = B.x, z = B.z;
				for (int i = std::max(0, int(std::ceil((time - pathT) / .08))); i < int(path_.size()); i++) {
					const double e = eta(p, path_[i][0], path_[i][2], .55) - (i * .08 - (time - pathT));
					if (e < best && path_[i][1] < 1.2) {
						best = e;
						x = path_[i][0];
						z = path_[i][2];
					}
				}
				go(p, x, z, p->top * .8, dist(p, B.x, B.z) < 6 ? eye(p) : NAN, 2);
				continue;
			}
			if (play && p == press && B.p) {
				shut(p);
				continue;
			}
			if (play && p == cover && B.p && hard == 1) {
				const auto g = local(p->s, B.x, B.z);
				const double k0 = H(g.first, g.second), k = k0 ? k0 : 1;
				const double off_ = 6 - 2.4 * std::max(0.0, hunts(p->s)), fast_ = 1 + .25 * std::max(0.0, hunts(p->s));
				const auto [x, z] = world(p->s, g.first - (g.first / k) * off_, g.second * .92 - (g.second / k) * off_);
				const double d = dist(p, x, z);
				go(p, x, z, (d > 9 ? 5.8 : d > 4 ? 4.4 : 2.4) * fast_, d < 5 ? eye(p) : NAN, d > 4 ? 2 : 0);
				continue;
			}
			if (play && p->knowT > time && p->att && B.p && B.p->busy && !p->run) { // the ball is about to come: towards it, eyes on it
				const double d = dist(p, p->knowX, p->knowZ);
				go(p, p->knowX, p->knowZ, cl(d * 2, 0, p->top), d < 5 ? eye(p) : NAN, 2);
				continue;
			}
			if (p->run) {
				if (time > p->run->t || !p->att)
					p->run.reset();
				else {
					const double off_ = offLine(p->s) - .6, u = local(p->s, M.x, M.z).first;
					double x = p->run->x, z = p->run->z;
					if (p->run->bend > time && B.to != p) {
						const auto v = world(p->s, std::min(u + 1.5, off_), 0);
						x = v.first;
						z = cl(p->run->bz, -31, 31);
					} else if (p->run->deep && !p->run->early && B.to != p && u > off_ - 1.2) {
						const auto v = world(p->s, off_, local(p->s, x, z).second);
						x = v.first;
						z = M.z + cl(z - M.z, -4, 4);
					}
					else if (p->run->early && B.to != p && u > off_ + 1.9) { // too soon: he waits for the ball there
						x = world(p->s, off_ + 2.1, 0).first;
						z = M.z + cl(z - M.z, -4, 4);
					}
					go(p, x, z, p->run->show ? 5.0 : p->run->deep && B.to != p ? 5.8 : p->top, p->run->show && dist(p, x, z) < 3 ? eye(p) : NAN, 2);
					continue;
				}
			}
			p->place = spot(p);
			const auto [x, z] = *p->place;
			const double d = dist(p, x, z);
			const bool swift = play && time - (lostSet && lostT ? lostT : -9) < 4.5, goalward = (x - M.x) * A(p->s) < 0;
			double v = !play ? (d > 14 ? 3.6 : d > 5 ? 2.2 : 1.4) : d > 16 ? 6.6 : d > 10 ? 5.4 : d > 6 ? 4.1 : d > 3 ? 2.6 : 1.4;
			if (swift && d > 7) v = std::min(p->top, v + 1.4);
			if (const double k = breaks(p->s); k > 0 && play && p->i && p->att && !goalward && d > 3 && p->role != CB && p->role != DM && p->role != HM) v = std::max(v, std::min(p->top, 5.2 + 3.4 * k));
			if (play && p->i && !p->att && goalward && d > 4 && breaks(1 - p->s) > 0) v = std::max(v, std::min(p->top, 6.2)); // and the others run back
			if (play && p->i && p->att && !goalward && d > 3) {
				const double u = local(p->s, bx, 0).first;
				if (u > 44 && p->role != CB && p->role != DM) v = std::min(p->top, v + cl((u - 44) / 18, 0, 1) * (1.6 + push[p->s]));
			} // the attack goes on: up with it
			if (play && !p->att && p->i) v *= 1 - .2 * push[1 - p->s];
			if (!p->att && p->mark && d > .9 && (local(p->s, p->mark->M.x, 0).first < 34 || p->duty == 1 || (hunts(p->s) > .2 && dist(p->mark, B.x, B.z) < 26))) v = std::max(v, std::min(p->top, d * 2.1));
			if (!p->i) v = !play ? v : local(p->s, B.x, B.z).first > 42 && d < 7 ? cl(d * .7, 0, 2.05) : std::min(5.5, std::max(v, d * 2)); // the ball is far away: he strolls along with it
			const bool urgent = !p->i || !play || (!p->att && p->mark && local(p->s, p->mark->M.x, 0).first < 34);
			if (!p->i && play && local(p->s, B.x, B.z).first > 46) // the ball is with the others: he walks along with it, without stopping at every step
				drift(p, x, z, v, d, false);
			else if (open && !urgent && rest(p, d, goalward)) { // the ball does the work: he stands, or walks a few steps
				p->qt = -9;
				go(p, x, z, d > 3 && std::fmod(p->ph * 3 + time * .13, 1.) > .45 ? cl(.4 + d * .16, .9, 1.5) : 0, eye(p));
			} else if (urgent) {
				p->rests = false;
				p->qt = -9;
				if (v > 2.05 && v < 3.15) v = M.run ? 3.15 : 2.05;
				go(p, x, z, v, v < 2.2 && H(M.vx, M.vz) < 2.5 && ((!p->att && goalward) || d < 5) ? eye(p) : NAN);
			} else
				drift(p, x, z, v, d, goalward);
		}
		Man *r = ref;
		Mover &M = r->M;
		if (M.act) return;
		if (r->job && r->job->easy && dist(r, r->job->x, r->job->z) < 1 && H(M.vx, M.vz) < 1.2) return wish(r, 0, 0, r->job->face, 1);
		if (r->job) return go(r, r->job->x, r->job->z, r->job->v == 4.5 ? 5 : r->job->v, r->job->face);
		double x = bx * .82 - sgn(bx ? bx : 1) * 4, z = bz * .45 - 10;
		const double ex = x - B.x, ez = z - B.z, e0 = H(ex, ez), e = e0 ? e0 : 1;
		if (e < 11) {
			x += (ex / e) * (11 - e);
			z += (ez / e) * (11 - e);
		} // never nearer than eleven metres to the ball
		const double d = H(x - M.x, z - M.z);
		const bool close = dist(r, B.x, B.z) < 7;
		go(r, x, z, close ? 5.5 : d > 12 ? 5 : d > 6 ? 3.4 : 1.7, NAN, close ? 2 : 0);
	}
	// may he take it easy? Far from the ball he waits longer; near our goal, near theirs and right after the ball was lost nobody does
	bool rest(Man *p, double d, bool goalward) const {
		const double far_ = dist(p, B.x, B.z), bu = local(p->s, B.x, B.z).first, swift = time - (lostSet && lostT ? lostT : -9);
		double r = cl(5 + (far_ - 10) * .24, 4, 12);
		if (p->att) {
			if (bu > 62) r *= cl(1 - (bu - 62) / 40, .45, 1);
			if (p->helpT > time) r = std::min(r, 3.2);
		} else {
			if (bu < 45) r *= cl(.35 + bu / 70, .4, 1);
			if (goalward) r *= .8;
		}
		if (swift < 3) r = std::min(r, 3.0);
		if (p->rests && d > r)
			p->rests = false;
		else if (!p->rests && d < std::max(1.1, r * .5))
			p->rests = true;
		return p->rests;
	}
	// without the ball he goes along with his team: as fast as his place moves, and a little faster the further he is behind. No start and stop at every metre
	// His place itself has weight: when the ball changes sides it does not jump over the pitch, it sets off, gathers speed and slows down again.
	// So a ball lost and won back within two seconds makes nobody turn round twice
	void drift(Man *p, double x, double z, double most, double d, bool goalward) {
		Mover &M = p->M;
		const double dt = time - p->qt;
		if (dt > .4 || dt < 0) {
			p->qx = M.x;
			p->qz = M.z;
			p->qvx = M.vx;
			p->qvz = M.vz;
			p->pace = H(M.vx, M.vz);
		} else if (dt > 0) {
			const bool home = !p->att && goalward && (x - B.x) * A(p->s) < 0; // back behind the ball, that is urgent
			const double w = home ? 1.15 : .8, lim = home ? 4.2 : 2.6, far_ = dist(p, B.x, B.z), top = home ? p->top * (open && far_ > 25 ? .74 : .92) : open ? cl(6.4 - far_ * .1, 3.1, 5.6) : 5.9; // far from the ball he jogs, he does not sprint
			double X = (x - p->qx) * w * w - p->qvx * 2 * w, Z = (z - p->qz) * w * w - p->qvz * 2 * w;
			const double a = H(X, Z);
			if (a > lim) {
				X *= lim / a;
				Z *= lim / a;
			}
			p->qvx += X * dt;
			p->qvz += Z * dt;
			const double v = H(p->qvx, p->qvz);
			if (v > top) {
				p->qvx *= top / v;
				p->qvz *= top / v;
			}
			p->qx += p->qvx * dt;
			p->qz += p->qvz * dt;
		}
		p->qt = time;
		const double X = p->qvx + (p->qx - M.x) * .55, Z = p->qvz + (p->qz - M.z) * .55, V = H(X, Z), now = H(M.vx, M.vz), same = now > .3 && V > .01 ? (X * M.vx + Z * M.vz) / (now * V) : 1;
		double v = std::min(V, p->top);
		if (V < .5) v = 0;
		else if (same < .1 && V < 3.2) v = std::min(v, 1.5); // a few steps back are walked, he does not turn on his heel and run
		else {
			// he either walks or jogs: between the two nobody can go. And he does not change every other second: a few easy strides more, or a few steps more before he sets off
			if (M.run != p->ran) {
				p->ran = M.run;
				p->gait = time;
				p->calm = 0;
			}
			const double lazy = open && !(!p->att && goalward) ? cl((dist(p, B.x, B.z) - 14) / 14, 0, 1) : 0; // the further from the ball, the sooner he walks and the later he runs again
			if (M.run && v <= 1.9 + .9 * lazy) p->calm += std::max(0.0, std::min(dt, .1));
			else p->calm = 0;
			const bool go_on = M.run ? v > 1.9 + .9 * lazy || (V > .8 && p->calm < .75) : v > (time - p->gait < 1.8 ? 4.3 : 3.3) + .8 * lazy;
			v = go_on ? std::max(v, 3.15) : std::min(v, 2.05);
		}
		if (dt > 0 && dt < .4) p->pace += cl(v - p->pace, -2.4 * dt, 2.4 * dt);
		if (v == 0 || V < 1e-3) return go(p, M.x, M.z, 0, eye(p));
		const double far = std::max(H(p->qx - M.x, p->qz - M.z), 3.0);
		go(p, M.x + X / V * far, M.z + Z / V * far, std::max(p->pace, .7), p->pace < 2.2 && now < 2.3 && ((!p->att && goalward) || d < 5) ? eye(p) : NAN); // he turns to the ball once he walks, not while he still runs
		(void)most;
	}
	// the man who presses: quick to come, then he stays goal side at arm's length and waits for his moment
	void shut(Man *p) {
		const Mover &q = B.p->M;
		const auto g = local(p->s, B.x, B.z);
		const double k0 = H(g.first, g.second), k = k0 ? k0 : 1, gap = hard == 1 ? cl(1.15 + H(q.vx, q.vz) * .12, 1.1, 1.9) : open ? 4.8 - 1.8 * hunts(p->s) : 3.6;
		const auto [x, z] = world(p->s, g.first - (g.first / k) * gap, g.second - (g.second / k) * gap);
		const double d = dist(p, x, z);
		if (d > 4.5) return go(p, x + q.vx * (.35 + .3 * std::max(0.0, hunts(p->s))), z + q.vz * (.35 + .3 * std::max(0.0, hunts(p->s))), hard == 1 ? cl(d * (.95 + .4 * std::max(0.0, hunts(p->s))), 4.6, p->top) : cl(d * .5, 1.8, 4.2 + 1.6 * hunts(p->s)), NAN, hard == 1 ? 2 : 0);
		double X = q.vx * .92 + (x - p->M.x) * 1.7, Z = q.vz * .92 + (z - p->M.z) * 1.7;
		const double v = H(X, Z), m = p->top * .95;
		if (v > m) {
			X *= m / v;
			Z *= m / v;
		}
		wish(p, X, Z, eye(p), 2.4);
	}

	// two bodies cannot be in one place: whoever gets too close is eased away
	void tenYards(double dt) {
		if (playing || !laid || what == 1 + C_GOALKICK) return;
		const double far = what == 1 + C_THROWIN ? 2.4 : 9.3;
		for (Man *p : men[1 - own]) {
			if (!p->i || p->off || (p->M.act && far > 3) || (p->job && far > 3 && p->M.arms == A_WALL)) continue;
			const double dx = p->M.x - B.x, dz = p->M.z - B.z, d = std::max(H(dx, dz), .1), ux = dx / d, uz = dz / d, in = p->M.vx * ux + p->M.vz * uz;
			if (d > far + .5) continue;
			if (in < 0) { // no step nearer
				p->M.vx -= in * ux;
				p->M.vz -= in * uz;
			}
			if (d < far) {
				const double m = d < far - .35 ? far - .35 - d : std::min(far - d, dt * 2.2); // whoever comes running is stopped there, whoever stands too near goes back in his own time
				p->M.x += ux * m;
				p->M.sx += ux * m;
				p->M.z += uz * m;
				p->M.sz += uz * m;
			}
		}
	}
	void apart(double dt) {
		tenYards(dt);
		const bool hug = view == V_PILE; // arm in arm they stand closer, and nobody pushes the scorer about
		const double WIDE_ = hug ? .46 : .66;
		for (Man *a : G_all) { // a man who slides is as long as he is tall: the others go round him
			if (a->off || !a->M.act || a->M.act->e->k != "slide") continue;
			const double sx = std::sin(a->M.yaw), sz = std::cos(a->M.yaw);
			for (Man *b : G_all) {
				if (b == a || b->off || (b->M.act && b->M.act->e->k != "kick")) continue;
				const double dx = b->M.x - a->M.x, dz = b->M.z - a->M.z, u = dx * sx + dz * sz, w = dx * sz - dz * sx;
				if (u > 1.35 || u < -.95) continue;
				const double r = .56 * std::sqrt(cl(1 - std::pow(std::max({0.0, u - .95, -.55 - u}) / .4, 2), 0, 1)), in = r - std::fabs(w);
				if (in <= 0) continue;
				const double m = std::min(in, dt * (1.2 + 5.5 * in)) * (w < 0 ? -1 : 1);
				b->M.x += sz * m;
				b->M.sx += sz * m;
				b->M.z -= sx * m;
				b->M.sz -= sx * m;
			}
		}
		for (size_t i = 0; i < G_all.size(); i++) {
			Man *a = G_all[i];
			if (a->off) continue;
			for (size_t j = i + 1; j < G_all.size(); j++) {
				Man *b = G_all[j];
				if (b->off || (a->M.arms == A_WALL && b->M.arms == A_WALL)) continue;
				const double dx = a->M.x - b->M.x, dz = a->M.z - b->M.z;
				if (dx > WIDE_ || dx < -WIDE_ || dz > WIDE_ || dz < -WIDE_) continue;
				const double d = H(dx, dz);
				if (d >= WIDE_) continue;
				const double k = std::min(1.0, dt * (d < .5 ? 26 : 11)); // a touch of the shoulders is soft, but nobody comes further in
				const double m = (WIDE_ - d) * .5 * k, x = d > .01 ? dx / d : 1, z = d > .01 ? dz / d : 0;
				if (!(a->M.act && a->M.act->e->k != "kick") && !(hug && a == star)) {
					a->M.x += x * m;
					a->M.sx += x * m;
					a->M.z += z * m;
					a->M.sz += z * m;
				}
				if (!(b->M.act && b->M.act->e->k != "kick") && !(hug && b == star)) {
					b->M.x -= x * m;
					b->M.sx -= x * m;
					b->M.z -= z * m;
					b->M.sz -= z * m;
				}
			}
		}
	}

	// ================================================================ the man on the ball
	// how much is the ball worth at this place? It grows by half every ten metres, and steeply in front of their goal
	double worth(int s, double x, double z) const {
		const auto [u, w] = local(s, x, z);
		const double g = H(105 - u, w);
		return .1 * std::exp((u - 105) / 22) + (g < 45 ? .6 * std::exp(-g / 11) * cl(1.25 - (std::fabs(w) / std::max(6.0, 111 - u)) * .55, .35, 1) : 0);
	}
	static double room(double m) { return .5 + (.5 * std::min(m, 5.0)) / 5; }
	// how much the manager likes a pass to this place: where he wants the attack to go, and how long the passes shall be
	double called(const Tactic &T, int s, double X, double Z, double D, bool high) const {
		const auto [u, w] = local(s, X, Z);
		double f = 1;
		if (T.pass == 1) f *= high ? .45 : D > 21 ? .62 : D < 15 ? 1.14 : 1;
		if (T.way && u > 34) {
			const double side = cl(w / 17, -1, 1), out = std::fabs(w);
			f *= T.way == 1 ? 1 - .58 * side : T.way == 3 ? 1 + .58 * side : T.way == 2 ? 1 + .32 * cl(1 - out / 10, -1, 1) : 1 + .30 * cl((out - 9) / 11, -1, 1);
		}
		const double on_ = (T.ball == 2 ? .22 : 0) + .30 * breaks(s) + .20 * std::max(0.0, hurry(s)); // forward, and at once
		if (on_ > 0) f *= 1 + on_ * cl((u - (B.x * A(s) + L)) / 18, -1, 1);
		return f;
	}
	// every pass he could play now: to the feet, into the path, over the top
	std::vector<Pass> passes(Man *p) {
		const int s = p->s;
		const double a = A(s);
		const auto F = filter(men[1 - s], [](Man *f) { return !f->M.act || f->M.act->e->k != "fall"; });
		const double line = offLine(s) - L, help = edge(s), face = p->M.yaw, bored = cl((time - since - 8) / 14, 0, 1) * (push[1 - s] > .3 ? 1 : .8) * (1 + (tactic[s].tempo - .5) * .8);
		const Tactic &T = tactic[s];
		const bool far_ = T.pass == 2, hot_ = dist(closest(F.empty() ? men[1 - s] : F, B.x, B.z), B.x, B.z) < 1.8;
		const bool open_ = this->open;
		bool free_ = !hot_;
		for (const Man *f : F)
			if (f->i && H(f->M.x - B.x - a * 4.5, (f->M.z - B.z) * .9) < 3.4) free_ = false;
		// a real player looks for the nearest man who is free. How far he looks: a compact team plays short, a wide one looks for its wings
		const double cp = cl((.5 - T.width) * 2, -1, 1), uB_ = B.x * a + L, reach = T.pass == 2 ? 34 : (T.pass == 1 ? 9 : 12.5) * (1 - .32 * cp);
		std::vector<Pass> o;
		for (Man *q : men[s]) {
			if (q == p || q->M.act || q->job || (!q->i && local(s, B.x, B.z).first > 45)) continue;
			const Mover &M = q->M;
			const double qu = M.x * a;
			const bool early = q->run && q->run->early;
			if (qu > line + .15 && qu > 0 && !(early && qu < line + 3)) continue; // he stands offside
			const double D0 = dist(q, B.x, B.z), t0 = D0 / 13 + .3;
			std::vector<std::pair<double, double>> W_ = {{M.x + M.vx * t0 * .75, M.z + M.vz * t0 * .75}};
			if (q->i) {
				if (q->run) {
					W_.push_back({M.x + (q->run->x - M.x) * .55, M.z + (q->run->z - M.z) * .55});
					W_.push_back({M.x + (q->run->x - M.x) * .85, M.z + (q->run->z - M.z) * .85});
				}
				W_.push_back({M.x + a * 5 + M.vx * .3, M.z * .96 + M.vz * .3});
				if (line - qu < 8 && qu > -12) W_.push_back({a * std::min(line + 8, 46.0), M.z * .75});
			}
			for (int n = 0; n < int(W_.size()); n++) {
				const auto [X, Z] = W_[n];
				if (std::fabs(X) > 50 || std::fabs(Z) > 32.6) continue;
				const double D = H(X - B.x, Z - B.z);
				if (D < 5.5 || D > 48) continue;
				const double turn = std::fabs(wrap(std::atan2(X - B.x, Z - B.z) - face));
				const int most = D > (far_ ? 17 : 21) && (n || std::fabs(M.z - B.z) > 18 || D > 28) ? 2 : 1;
				for (int high = 0; high < most; high++) {
					double t, v = 0;
					if (high)
						t = std::sqrt(D * .118) + .06;
					else {
						v = firm(D, n ? 7.6 : 0);
						t = rollTime(v, D);
						if (t > 2.6) continue;
					}
					const double tq = eta(q, X, Z, .5);
					if (tq > t + .55) continue;
					double ok = sig((t + .4 - tq) / .14) / (1 + .8 * misses(q, X, Z, t));
					for (const Man *f : F) { // can one of them get to its path in time?
						if (high) {
							const double m = eta(f, X, Z, 1.2) + .3 - t;
							ok *= 1 - .75 * sig(-(m + .15 * help) / .25);
							continue;
						}
						double e = 0;
						for (double u = .16; u < .9; u += .13) e = std::max(e, sig(-(eta(f, B.x + (X - B.x) * u, B.z + (Z - B.z) * u, f->i ? .7 : 1.2) + .24 + .1 * help - t * u) / .15));
						// at the end of the way: into space the first one there has it; to his feet a marker behind him can only get in front now and then
						e = std::max(e, n ? sig((tq - eta(f, X, Z, .5) - .05 - .1 * help) / .18) : .3 * sig(-(eta(f, X, Z, .4) + .12 + .1 * help - t) / .2));
						ok *= 1 - e;
						if (ok < .12) break;
					}
					if (ok < .12) continue;
					double open = 9;
					for (const Man *f : F) open = std::min(open, H(f->M.x + f->M.vx * t * .5 - X, f->M.z + f->M.vz * t * .5 - Z));
					// back is for a man who is stuck, not for one who sees their goal. A ball back from the line into the box is another matter
					const double behind = -(X - B.x) * a, uB = B.x * a + L;
					const double on = behind < 2 || (uB > 88 && std::fabs(Z) < 14 && X * a + L > 82) ? 1 : 1 - cl((behind - 2) / 7, 0, 1) * (uB > 70 ? .8 : uB > 50 ? .5 : .25) * (hot_ ? .6 : 1);
					double back_ = 1;
					if (this->open && on < 1) { // with grass in front of him, or their goal, nobody turns round
						const double far_back = cl((behind - 2) / 6, 0, 1);
						if (free_) back_ *= uB > 52 ? .14 : .35;
						back_ *= 1 - far_back * (uB > 66 ? .80 : uB > 50 ? .62 : .36);
					}
					const double there = back_ * on * worth(s, X, Z), lose = .002 + .4 * worth(1 - s, X, Z);
					const double val = called(T, s, X, Z, D, high) * (ok * (hurry(s) < 0 ? std::pow(ok, .5 - 1.6 * hurry(s)) : std::sqrt(ok)) * there * room(open) * (1 - .12 * turn) * (high ? (far_ ? .52 : .22) * (open < 3 ? .7 : 1) : 1) * (q == p->from ? (q->run ? 1.2 : .85) : 1) * (q->i ? 1 : .7) * (1 - bored * cl((8 - (X - B.x) * a) / 16, 0, .7)) - (1 - ok) * lose) * rn(.93, 1.07);
					double near_ = 1;
					if (open_) {
						const bool through = n > 0 && q->run && q->run->deep, wing = std::fabs(Z) > 17;
						near_ = std::exp(-std::max(0.0, D - 9) / (through ? 14 + 12 * p->sk[Man::K_THROUGH] : T.width > .6 && wing ? reach * 1.6 : reach));
						if (D > 26 && T.pass != 2) near_ *= .45 + .4 * std::min(1.0, p->sk[Man::K_THROUGH]);
						if (cp < 0 && !through && behind < 2) near_ *= wing ? 1 - .75 * cp : 1 + .25 * cp; // a wide team: the nearest one out there
						if (cp > 0 && wing) near_ *= 1 - .35 * cp;
						if (through) near_ *= 1.5 * (1 + 1.2 * breaks(s)) * (1 + .35 * p->vision + 1.8 * p->sk[Man::K_THROUGH] + .8 * q->sk[Man::K_SPEED]);
						if (early && qu > line + .4) near_ *= 4; // he has started too soon, and the ball comes all the same
						if (behind > 3 && (D > 13 || behind > 8)) { // never back into another part of the pitch
							if (uB_ > 34) continue;
							near_ *= .35;
						}
					}
					o.push_back({q, X, Z, v, t, high, n, ok, val > 0 ? val * near_ : val});
				}
			}
		}
		std::stable_sort(o.begin(), o.end(), [](const Pass &x, const Pass &y) { return x.val > y.val; });
		return o;
	}
	// which way to take the ball: free grass, towards their goal, no sharper a turn than needed
	Ctl dribble(Man *p) {
		const int s = p->s;
		const double a = A(s);
		const Mover &M = p->M;
		const auto &F = men[1 - s];
		const double head = H(M.vx, M.vz) > 1 ? std::atan2(M.vx, M.vz) : M.yaw, here = worth(s, M.x, M.z);
		const Man *foe = closest(F, M.x, M.z);
		const double e = dist(foe, M.x, M.z);
		bool has = false;
		double bd = 0, bo = 0, bw = 0, top = -99;
		for (int k = -7; k <= 8; k++) {
			const double g = (k * PI) / 8 + (a * PI) / 2, r = 5.5, x = M.x + std::sin(g) * r, z = M.z + std::cos(g) * r;
			if (std::fabs(x) > 50.5 || std::fabs(z) > 32.6) continue;
			double open = 9, way = 9;
			for (const Man *f : F) {
				open = std::min(open, H(f->M.x + f->M.vx * .5 - x, f->M.z + f->M.vz * .5 - z));
				way = std::min(way, H(f->M.x + f->M.vx * .2 - M.x - std::sin(g) * 2.4, f->M.z + f->M.vz * .2 - M.z - std::cos(g) * 2.4));
			}
			const double c = (std::min(open, 6.0) / 6) * .55 + (std::min(way, 3.0) / 3) * .9 + (worth(s, x, z) / here - 1) * .9 + std::cos(g - (a * PI) / 2) * .22 - (std::fabs(wrap(g - head)) / PI) * (e < 3 ? .35 : .8);
			if (c > top) {
				top = c;
				has = true;
				bd = g;
				bo = open;
				bw = way;
			}
		}
		if (!has) return {std::atan2(-M.x, -M.z), 2, 0, false};
		const double u = local(s, M.x, M.z).first, space = std::min(bo, bw * 2), v = e < 2.4 ? 4.6 : space > 6 && u > 42 ? 6.9 : space > 4.5 ? 5.4 : 3.7;
		const double v1 = breaks(s) > 0 && e > 4 ? std::max(v, 5.2 + 1.7 * breaks(s)) : u < 40 && e > 7 ? std::min(v, rn(2.2, 3.8)) : v;
		const double fast_ = p->sk[Man::K_SPEED]; // a fast man with grass in front of him goes at them
		if (fast_ > 0 && u > 38 && space > 4.2) {
			if (e < 6 && H(M.vx, M.vz) > 6) skill(p, Man::K_SPEED);
			return {bd, 6.9 + .8 * std::min(1.0, fast_), bo, e < 3};
		}
		return {bd, v1, bo, e < 3};
	}
	static inline double TURN = .06; // seconds for every metre a second that goes sideways
	static inline double LEAD = .3, SUITS = .7; // how far into his way a running man gets it; how much he looks for the place that suits his run
	static inline double ALONE = 1.2, HOT = 1.2, SHARE = .45, LONG_ = .6, ONCE = 1.2; // how fast he grows tired of keeping it: with grass before him, with a man on him; how good the pass must be; when he takes the best there is; how often he plays it on with his first touch
	void onBall(Man *p) {
		const int s = p->s;
		const double a = A(s), t = time;
		const Mover &M = p->M;
		if (t < p->look) return;
		p->look = t + rn(.07, .13);
		if (!p->i) return keep(p);
		const auto [u, w] = local(s, B.x, B.z);
		const Man *foe = closest(men[1 - s], M.x, M.z);
		const double e = dist(foe, M.x, M.z), held = (t - p->got) * (1 + .75 * hurry(s)), hot = e < 1.8 ? 1 : e < 3.2 ? .5 : 0, ps = push[s];
		const Ctl T = dribble(p);
		// 1. a shot?
		if (u > (open && tactic[s].shot == 1 ? 68 : 72) && std::fabs(wrap(std::atan2(a * L - B.x, -B.z) - M.yaw)) < 2) {
			const double c = chance(B.x, B.z, a) * std::pow(.62, blockers(B.x, B.z, s, a * L, 0));
			if (open) {
				if (dares(p, c, H(a * L - B.x, B.z))) return run(shot(p, fate(s, p, c, false)));
			} else if (Event *end = ending(s, c, H(a * L - B.x, B.z))) return run(shot(p, end));
		}
		// 2. a cross?
		if ((u > (open ? 76 : 80) && std::fabs(w) > 13 || open && u > 70 && std::fabs(w) > 18) && held > .12 && (u > 90 || hot || held > .5)) {
			auto box = filter(men[s], [&](Man *q) { return q != p && q->i && local(s, q->M.x, 0).first > (open ? 77 : 81) && std::fabs(q->M.z) < 16; });
			if (!box.empty() && rnd() < (open ? .75 : .55)) return run(crossing(p, box));
		}
		if (open && alone(p) && H(a * L - B.x, B.z) > 13 && u < 100) { // nobody but the keeper in front of him: he runs at the goal
			p->C = Ctl{std::atan2(a * (L - 3) - B.x, -B.z * .8), 7.2, 9, false};
			return;
		}
		// a man alone in front of him, grass behind that man: he takes him on
		if (open && foe && foe->i && e > 1.7 && e < 3.4 && u > 46 && u < 92 && !p->M.act && time - trickT > 3.5 && time > foe->out && std::fabs(wrap(std::atan2(foe->M.x - M.x, foe->M.z - M.z) - std::atan2(a * (L + 4) - M.x, -M.z * .5))) < .9) {
			const Role r = p->role;
			const double like = (r == WG || r == WM ? .34 : r == AM || r == S2 || r == ST ? .22 : r == FB || r == WB ? .12 : .06) * cl(1 + 1.3 * p->trick, .1, 2.5) * (p->duty == 6 ? 1.6 : 1) * (tactic[s].ball == 1 ? .7 : 1);
			if (rnd() < like) {
				if (rnd() < cl(.56 + .32 * (p->trick - foe->stop), .2, .88)) return run(beats(p, const_cast<Man *>(foe)));
				trickT = time;
			}
		}
		// 3. a pass, if it is better than keeping the ball. The longer he has it and the closer they come, the less he waits
		const auto O = passes(p);
		for (const Pass &x : O) // a team-mate has started too soon, and he has not seen it
			if (x.q->run && x.q->run->early && !x.q->run->early->done && local(s, x.q->M.x, 0).first > offLine(s) + .55) return run(give(p, x));
		const Pass *best = O.empty() ? nullptr : &O[0];
		const double keepIt = worth(s, B.x + std::sin(T.d) * 4, B.z + std::cos(T.d) * 4) * room(T.open) * (1 - hot * .22) * cl(1.02 - held * (open && T.open > 3.4 && e > 2.2 ? ALONE : HOT), .3, 1.02) * (1 - ps * .1);
		const bool forward = best && (best->X - B.x) * a > -2;
		if (open && hurry(s) < -.1 && e > 3.4 && u < 74 && t - p->got < -hurry(s) * 2.6 && !(best && best->q->run && best->q->run->deep) && breaks(s) < .3) { // no hurry: he looks up first, and they have to come to him
			p->C = Ctl{T.d, std::min(T.v, 3.4), T.open, false};
			return;
		}
		if ((best && best->ok > .55 && best->val > keepIt * (open ? (!forward && u > 60 ? 1.1 : SHARE) : 1)) || (best && held > LONG_ + (e > 6 ? .8 : 0) && (!open || forward || (e < 2.6 && u < 60) || u < 45 || held > 4.5))) {
			std::vector<const Pass *> good;
			for (const Pass &x : O)
				if (x.val > best->val * (open ? .96 : .9) && x.ok > .5 && good.size() < 3) good.push_back(&x);
			const int k = pick(int(good.size())); // the dice fall even if there is nothing to choose
			return run(give(p, good.empty() ? *best : *good[k]));
		}
		// 4. no way out near our own goal: away with it
		if (u < 24 && hot == 1 && (!best || best->ok < .4) && rnd() < .4) return run(clearIt(p));
		p->C = T;
	}
	// how far it is from here to the edge of the box in front of him or beside him. Less than nothing: outside
	double room(const Man *p) const {
		const auto [u, w] = local(p->s, p->M.x, p->M.z);
		return std::min(16.5 - u, 20.16 - std::fabs(w));
	}
	// may he take this ball with his hands? Only inside his own box, never from the foot of a team-mate, and only where he can still stop before the line
	bool hands(const Man *p) const {
		if (p->i || (B.by && B.by != p && B.by->s == p->s && (B.why == W_PASS || B.why == W_THROW))) return false;
		const auto [u, w] = local(p->s, B.x, B.z);
		if (u > 16.1 || std::fabs(w) > 19.8) return false;
		const auto [vu, vw] = std::pair{p->M.vx * A(p->s), p->M.vz};
		const auto [pu, pw] = local(p->s, p->M.x, p->M.z);
		return pu + std::max(0.0, vu) * .45 < 15.7 && std::fabs(pw) + std::max(0.0, vw * sgn(pw)) * .45 < 19.4;
	}
	// whatever carries him: with the ball in his hands he stays inside
	void inside(Man *p) {
		const double u = p->M.x * A(p->s) + L, w = std::fabs(p->M.z), over = u - 15.8, wide = w - 19.5;
		if (over > 0) {
			p->M.x -= over * A(p->s);
			p->M.sx -= over * A(p->s);
			if (p->M.vx * A(p->s) > 0) p->M.vx = 0;
		}
		if (wide > 0) {
			p->M.z -= wide * sgn(p->M.z);
			p->M.sz -= wide * sgn(p->M.z);
			if (p->M.vz * p->M.z > 0) p->M.vz = 0;
		}
	}
	// the keeper has it in his hands or at his feet
	void keep(Man *p) {
		if (time - p->got < (B.st == HAND ? 1.5 : .8)) {
			p->C = Ctl{(A(p->s) * PI) / 2, B.st == HAND ? (room(p) > 2 ? 1.2 : 0) : .8, 0, false};
			return;
		}
		const Pass *x = nullptr;
		const auto all_ = passes(p);
		for (const Pass &y : all_)
			if (y.ok > .72 && !(y.high && y.t < 1.2)) {
				x = &y;
				break;
			}
		if (x && rnd() < (tactic[p->s].pass == 2 ? .25 : .8)) return run(give(p, *x));
		run(punt(p));
	}

	// ================================================================ kicks
	// choose the kick that fits his legs, his speed and the way the ball shall go, and bring boot and ball together. tw = when he would like to hit it; he takes
	// the step that comes next. kind: 0 a pass, 1 a hard one. Gives where and when the ball is met
	struct Swing {
		const Clip *e = nullptr;
		int mir = 0, from = 0;
		double turn = 0, t = 0, x = 0, z = 0, cost = 1e9; // when and where the boot meets the ball
	};
	// where the ball would be met with this kick, begun now
	void meets(const Mover &M, Swing &w) const {
		const double bs = w.mir ? -1 : 1, T = w.t;
		const auto c = carry(DB, *w.e, w.from, w.e->hit, w.mir, w.turn);
		const double cs = std::cos(M.yaw), sn = std::sin(M.yaw), y = M.yaw + c[2];
		const int j = (w.e->a + w.from) * 3;
		const double ux = DB.r[j] * bs, uz = DB.r[j + 1], q = (1 - std::exp(-9 * T)) / 9, rx = M.x + c[0] * cs + c[1] * sn + (M.vx - (ux * cs + uz * sn)) * q, rz = M.z - c[0] * sn + c[1] * cs + (M.vz - (-ux * sn + uz * cs)) * q, qx = w.e->ball[0] * bs, qz = w.e->ball[1];
		w.x = rx + qx * std::cos(y) + qz * std::sin(y);
		w.z = rz - qx * std::sin(y) + qz * std::cos(y);
	}
	Swing swing(Man *p, double yaw, double tw, int kind, double most, const std::pair<double, double> *lies = nullptr) {
		Mover &M = p->M;
		float Q[NF];
		M.feetNow(Q);
		const double sp = H(M.vx, M.vz);
		const int n1 = std::max(4, int(std::floor(most * 30 + .5)));
		Swing b;
		for (const Clip *e : DB.kick) {
			const double own_ = (e->T == 2 ? .10 + .12 * sp : e->T == kind ? 0 : .45) + std::fabs(e->v - sp) * .16 + (lies ? 0 : rnd() * .12);
			for (int mir = 0; mir < 2; mir++) {
				const double g = mir ? -1 : 1, foot_ = own_ + ((mir != 0) != p->left ? (lies ? .6 : .34) : 0);
				if (foot_ >= b.cost) continue;
				double turn = 0;
				for (int n = 1; n <= std::min(n1, e->hit); n++) {
					const int f = e->hit - n;
					turn += DB.r[(e->a + f) * 3 + 2] * g / FPS;
					if (n < 3) continue;
					const double t = wrap(yaw - g * e->dir - M.yaw - turn), late_ = n / 30.0 - tw;
					double c = foot_ + std::fabs(t) * (.75 + .1 * sp) + (late_ > 0 ? late_ * (lies ? .3 : 1.5) : -late_ * (lies ? .3 : 2.6)) + std::max(0.0, std::fabs(t) / (n / 30.0) - 3) * .12;
					if (c >= b.cost) continue;
					const float *F = &DB.F[size_t((mir ? DB.n : 0) + e->a + f) * NF];
					double d = 0;
					for (int k = 0; k < 12; k++) d += (double(Q[k]) - F[k]) * (double(Q[k]) - F[k]);
					c += std::sqrt(d) * .15;
					if (c >= b.cost) continue;
					Swing w;
					w.e = e;
					w.mir = mir;
					w.from = f;
					w.turn = t;
					w.t = n / 30.0;
					if (lies) {
						meets(M, w);
						c += H(w.x - lies->first, w.z - lies->second) * 2.2;
						if (c >= b.cost) continue;
					}
					w.cost = c;
					b = w;
				}
			}
		}
		if (!lies) meets(M, b);
		return b;
	}
	void swings(Man *p, const Swing &w, int end, double gain, std::function<void()> hit, double wx = 0, double wz = 0) {
		Play o;
		o.mir = w.mir;
		o.from = w.from;
		o.wd = w.turn;
		o.wt = w.t;
		o.wx = wx;
		o.wz = wz;
		o.hit = w.e->hit;
		o.hitf = std::move(hit);
		o.to = end ? std::min(w.e->l, w.e->hit + end) : w.e->l;
		o.gain = w.e->T == 2 ? gain : 1;
		p->M.play(*w.e, o);
	}
	Swing strike(Man *p, double yaw, double tw, int end, double gain, std::function<void()> hit, int kind = 0, double most = .5) {
		const Swing w = swing(p, yaw, tw, kind, most);
		swings(p, w, end, gain, std::move(hit));
		return w;
	}
	// a ball that lies still: he runs up to it, his steps grow to fit, and he hits it where it lies
	Go runup(Man *p, double X, double Z, double v, double gain, std::function<void()> fly, std::function<void(double)> soon = {}) {
		Mover &M = p->M;
		const std::pair<double, double> at{B.x, B.z};
		const double yaw = std::atan2(X - B.x, Z - B.z);
		B.p = p;
		B.st = FEET;
		B.lies = true;
		p->busy = true;
		const double e = time + 5;
		auto done_ = std::make_shared<int>(0);
		while (time < e) {
			// beside the ball, on the side of his foot: there he runs
			const double side = p->left ? -1 : 1, bx_ = at.first - std::sin(yaw) * .5 + std::cos(yaw) * .22 * side, bz_ = at.second - std::cos(yaw) * .5 - std::sin(yaw) * .22 * side;
			const double d = H(bx_ - M.x, bz_ - M.z), g = std::atan2(bx_ - M.x, bz_ - M.z);
			p->C = Ctl{g, v, 0, true};
			if (d < v * .62 + .5) {
				const Swing w = swing(p, yaw, .34, gain < 1 ? 0 : 1, .62, &at);
				const double off_ = H(w.x - at.first, w.z - at.second);
				if (off_ < .28 || d < .55) {
					swings(p, w, 0, gain, [=, this] {
						*done_ = 1;
						if (B.p != p || !B.lies) return;
						*done_ = 2;
						B.lies = false;
						off(p);
						fly();
						sound(gain < 1 ? "kick" : "shot");
					}, cl(at.first - w.x, -1, 1), cl(at.second - w.z, -1, 1));
					if (soon) soon(w.t); // in so many seconds
					break;
				}
			}
			co_yield 0.0;
			if (B.p != p) break;
		}
		if (M.act) co_yield std::function<bool()>([done_, p] { return *done_ || !p->M.act; });
		p->busy = false;
		p->C.reset();
		B.lies = false;
		co_return *done_ == 2;
	}
	// he turns towards where it shall go, swings, and the ball is off. fly(): what the ball does then. False if somebody took it off him first
	Go kick(Man *p, double X, double Z, double tw, int end, double gain, std::function<void()> fly) {
		Mover &M = p->M;
		auto mine = [this, p] { return B.p == p && (B.st == FEET || B.st == GLIDE); };
		p->busy = true;
		double yaw = std::atan2(X - B.x, Z - B.z);
		const double e = time + .6;
		while (std::fabs(wrap(yaw - M.yaw)) > (gain < 1 && open ? 1.3 : 1.0) && time < e) {
			p->C = Ctl{M.yaw + cl(wrap(yaw - M.yaw), -1.3, 1.3), 1.9, 0, true};
			co_yield 0.0;
			if (!mine()) {
				p->busy = false;
				co_return false;
			}
			yaw = std::atan2(X - B.x, Z - B.z);
		}
		if (M.act || !mine()) {
			p->busy = false;
			co_return false;
		}
		struct Shared {
			int hit = 0;
			double x = 0, z = 0;
		};
		auto S = std::make_shared<Shared>();
		const auto at = strike(p, yaw, tw, end, gain, [this, S, p, mine, fly, gain] {
			S->hit = 1;
			if (!mine()) return;
			B.x = S->x;
			B.z = S->z;
			S->hit = 2;
			off(p);
			fly();
			sound(gain < 1 ? "kick" : "shot");
		}, gain < 1 ? 0 : 1);
		S->x = at.x;
		S->z = at.z;
		tw = at.t;
		const double d0 = H(S->x - B.x, S->z - B.z), d = d0 ? d0 : 1, w = std::min(2.5, (d / tw) * .6);
		B.vy = 0;
		B.g = {{B.x, B.z}, {B.vx, B.vz}, {S->x, S->z}, {((S->x - B.x) / d) * w, ((S->z - B.z) / d) * w}, 0, tw};
		B.st = GLIDE;
		co_yield std::function<bool()>([S, p] { return S->hit || !p->M.act; });
		p->busy = false;
		p->C.reset();
		if (S->hit < 2 && B.p == p && B.st == GLIDE) {
			B.st = FEET;
			B.tt = 0;
			B.next = 0;
		}
		co_return S->hit == 2;
	}
	void stood(Man *p) {
		if (playing && std::find(beyond.begin(), beyond.end(), p) != beyond.end() && !flag) { // he plays it on at once
			flag = Flag{p, addEvent(OFFSIDE, p->s, clock), true, B.x, B.z};
			off_ = Off{beyondT, A(p->s), p, false};
		}
		beyond.clear();
		beyondT = time;
		if (!playing && (what == 1 + C_THROWIN || what == 1 + C_GOALKICK || what == 1 + C_CORNER)) return; // from these nobody is offside
		const double l = offLine(p->s) + .3;
		for (Man *q : men[p->s])
			if (q != p && q->M.x * A(p->s) + L > l) beyond.push_back(q);
	}
	void off(Man *p) {
		if (open) stood(p);
		for (int s = 0; s < 2; s++)
			for (Man *q : men[s]) q->ready = false;
		B.st = FREE;
		B.next = 0;
		B.p = nullptr;
		B.by = p;
		B.byT = time;
		B.to = nullptr;
		B.aim.reset();
		B.ax = B.az = B.dip = 0;
		B.why = W_NONE;
		B.once = false;
		stale = true;
		p->got = 0;
	}
	// roll or throw it: leave the foot at this speed, or be there after so many seconds
	void send(double X, double Z, double v) {
		const double d0 = H(X - B.x, Z - B.z), d = d0 ? d0 : 1;
		B.vx = ((X - B.x) / d) * v;
		B.vz = ((Z - B.z) / d) * v;
		B.vy = 0;
		B.y = std::max(B.y, R);
	}
	void lob(double X, double Y, double Z, double T, double bend, double dip = 0) {
		B.dip = dip;
		B.ax = bend ? (-(Z - B.z) / 20) * bend : 0;
		B.az = bend ? ((X - B.x) / 20) * bend : 0;
		B.vx = (X - B.x) / T - (B.ax * T) / 2;
		B.vz = (Z - B.z) / T - (B.az * T) / 2;
		B.vy = (Y - B.y) / T + (4.9 + dip / 2) * T;
	}
	Go give(Man *p, Pass x, std::optional<Swing> first = std::nullopt) {
		const int s = p->s;
		Man *q = x.q;
		const bool far = x.high || x.v > 15;
		const bool hot = dist(closest(men[1 - s], p->M.x, p->M.z), p->M.x, p->M.z) < 2;
		if (q->run) q->run->t = std::max(q->run->t, time + x.t + .6);
		if (!x.n && q->i) {
			q->knowT = time + .3 + x.t;
			q->knowX = x.X;
			q->knowZ = x.Z;
		}
		if (B.st == HAND) co_return co_await bowl(p, x);
		std::function<void()> fly = [this, p, q, x, s, hot] {
			const double t = x.t, ed = edge(s), er = (hot ? .03 * (1 - .22 * p->cool) : .014) * (1 - ed * (ed > 0 ? .6 : 1.2)) * (x.high ? 1.3 : 1) * (1 - .45 * (x.high && std::fabs(p->M.z) > 17 ? p->cross : p->pass)) * (x.n ? 1 - .45 * p->sk[Man::K_THROUGH] : 1);
			const Mover &M = q->M;
			double X = x.X, Z = x.Z, v = x.v;
			if (!x.high && !M.act) { // he looks once more: where can his man have it when it comes, and before anybody else?
				const double D0 = H(X - B.x, Z - B.z), t1 = std::min(t, 1.1), way = std::atan2(X - B.x, Z - B.z);
				double best = -1e9, bx_ = X, bz_ = Z, bv = v;
				auto look = [&](double x1, double z1, double like) {
					x1 = cl(x1, -51, 51);
					z1 = cl(z1, -33, 33);
					const double D = H(x1 - B.x, z1 - B.z), turn = std::fabs(wrap(std::atan2(x1 - B.x, z1 - B.z) - way));
					if (D < 3 || turn > .6) return;
					for (const double soft : {0.0, 8.4, 6.8}) {
						const double w = firm(D, soft), T1 = rollTime(w, D), tq = eta(q, x1, z1, .5);
						double foe_ = 9;
						for (const Man *f : men[1 - s]) {
							if (f->M.act) continue;
							for (const double u : {.25, .45, .65, .82, 1.0})
								foe_ = std::min(foe_, eta(f, B.x + (x1 - B.x) * u, B.z + (z1 - B.z) * u, .7) + .24 - (u < 1 ? T1 * u : std::max(T1, tq)));
						}
						const double c = like - 1.6 * misses(q, x1, z1, T1) - 5 * std::max(0.0, tq - T1 + .04) - 4 * std::max(0.0, .18 - foe_) - (soft ? .10 : 0) - turn * .4;
						if (c > best) {
							best = c;
							bx_ = x1;
							bz_ = z1;
							bv = w;
						}
					}
				};
				if (x.n) look(X, Z, .35);
				const double run_ = H(M.vx, M.vz);
				for (const double l : {1.0, .85, .7, .5, .3, .1}) look(M.x + M.vx * t1 * l, M.z + M.vz * t1 * l, (run_ > 2 ? .2 : .1) * l);
				if (D0 > 0) look(M.x - (M.x - B.x) / D0 * 1.6, M.z - (M.z - B.z) / D0 * 1.6, .02); // to the near side of him, when a man stands behind him
				if (best > -1e8) {
					X = bx_;
					Z = bz_;
					v = bv;
				}
			}
			const double g = std::atan2(X - B.x, Z - B.z) + rn(-er, er) * 1.7, D1 = H(X - B.x, Z - B.z) * rn(1 - er, 1 + er);
			X = B.x + std::sin(g) * D1;
			Z = B.z + std::cos(g) * D1;
			const Man *foe = closest(filter(men[1 - s], [](Man *f) { return f->i && !f->M.act; }), X, Z);
			if (x.high && t > 1.2 && q->i && foe && dist(foe, X, Z) < 4.5 && std::fabs(X) < L - 3 && std::fabs(Z) < W - 2) { // a long ball with a man beside him: both go up for it
				lob(X, 2.0, Z, t, rn(-1, 1));
				q->from = p;
				N.pass++;
				passS = s;
				tell("pass", p, q, 1);
				B.why = W_LONG;
				run(duel(X, Z, t, nullptr, nullptr));
				return;
			}
			if (x.high)
				lob(X, q->i && t > .9 && rnd() < .45 ? 1.2 : .5, Z, t, rn(-1, 1));
			else
				send(X, Z, v * rn(.97, 1.04));
			B.to = q;
			B.aim = std::pair{X, Z};
			B.why = W_PASS;
			q->from = p;
			N.pass++;
			passS = s;
			tell("pass", p, q, x.n && q->run && q->run->deep ? 2 : x.high ? 1 : 0);
			if (q->run && q->run->early && !q->run->early->done && local(s, M.x, 0).first > offLine(s) + .3) {
				flag = Flag{q, q->run->early};
				flagT = time;
				off_ = Off{time, A(s), q, false};
			}
			if (x.n && q->run && q->run->deep) {
				skill(p, Man::K_THROUGH);
				skill(q, Man::K_SPEED);
			}
			const Role r = p->role;
			if (p->i && rnd() < .4 && (r == WG || r == ST || r == CM || r == AM || r == S2 || r == FB || r == WM || r == WB)) {
				const auto [u, w] = local(s, p->M.x, p->M.z);
				if (u > 40) {
					const auto [a, b] = world(s, std::min(u + rn(8, 13), offLine(s) - .8), w * .9);
					p->run = Run{a, b, time + 1.8, false, nullptr};
				}
			} // give and go
		};
		if (first) co_return co_await once(p, *first, std::move(fly));
		co_return co_await kick(p, x.X, x.Z, far ? .24 : .15, far ? 0 : 12, far ? 1 : .6, std::move(fly));
	}
	// with his first touch: the boot meets the ball on its way
	Go once(Man *p, Swing w, std::function<void()> fly) {
		auto done_ = std::make_shared<int>(0);
		p->busy = true;
		swings(p, w, 12, .7, [=, this] {
			*done_ = 1;
			if (B.st != FREE || B.y > .75 || dist(p, B.x, B.z) > 1.35) return; // somebody else was there, or it came another way
			N.once++;
			*done_ = 2;
			tell("once", p);
			if (B.by && B.by->s == p->s) N.passOk++;
			const double x = B.x, z = B.z;
			p->ready = true;
			take(p);
			B.x = x;
			B.z = z;
			B.y = std::max(R, B.y * .5);
			off(p);
			fly();
			sound("kick");
		}, cl(foreseen.first - w.x, -.6, .6), cl(foreseen.second - w.z, -.6, .6));
		Man *by = B.by;
		co_yield std::function<bool()>([this, done_, p, by] { return *done_ || !p->M.act || B.st != FREE || B.by != by; });
		if (*done_ != 2 && p->M.act) p->M.stop(); // it does not come to his boot: he does not kick at the air, he goes after it
		if (*done_ != 2) stale = true;
		p->busy = false;
		p->C.reset();
		co_return *done_ == 2;
	}
	std::pair<double, double> foreseen{0, 0}; // where he will meet it
	// the ball is on its way to him: does he see already where it shall go next? Then he does not stop it
	bool playsOn(Man *p) {
		if (!open || !p->i || p->M.act || p->busy || p->job || B.why != W_PASS || !B.by || B.by->s != p->s || time < B.byT + .25) return false;
		if (stale || path_.empty() || time - pathT > 1) foresee();
		const double t0 = time - pathT;
		for (int i = std::max(1, int(std::ceil((t0 + .2) / .08))); i < int(path_.size()) && i * .08 - t0 < .42; i++) {
			const double l = i * .08 - t0, x = path_[i][0], z = path_[i][2], fx = p->M.x + p->M.vx * l, fz = p->M.z + p->M.vz * l;
			if (path_[i][1] > .55 || H(x - fx, z - fz) > .95) continue;
			B.once = true; // he thinks about it one time
			const auto [u, w0] = local(p->s, x, z);
			const double e = dist(closest(men[1 - p->s], x, z), x, z);
			if (u > 80 && std::fabs(w0) < 18) return false; // there he wants to shoot
			if (rnd() > ONCE * (1 + .5 * p->pass) * (e < 3 ? 1.35 : 1) * (1 + .75 * hurry(p->s)) * (tactic[p->s].ball == 1 ? 1.15 : 1)) return false;
			const double bx_ = B.x, bz_ = B.z;
			B.x = x;
			B.z = z;
			const auto O = passes(p);
			B.x = bx_;
			B.z = bz_;
			const double keepIt = worth(p->s, x, z);
			int n = 0;
			for (const Pass &y : O) {
				if (++n > 3 || y.high || y.ok < .58 || y.val < keepIt * .26) break;
				if (y.q->run && y.q->run->early) continue;
				const double yaw = std::atan2(y.X - x, y.Z - z);
				if (std::fabs(wrap(yaw - p->M.yaw)) > 1.25) continue;
				const std::pair<double, double> at{x, z};
				const Swing w = swing(p, yaw, l, 0, .45, &at);
				if (!w.e || std::fabs(w.t - l) > .10 || H(w.x - x, w.z - z) > .55) continue;
				foreseen = at;
				N.tried++;
				run(give(p, y, w));
				return true;
			}
			return false;
		}
		return false;
	}
	// out of the hand: he turns, the arm goes back, and over the shoulder it goes
	Go bowl(Man *p, Pass x) {
		Mover &M = p->M;
		Man *q = x.q;
		p->busy = true;
		auto yaw = [&M, x] { return std::atan2(x.X - M.x, x.Z - M.z); };
		const double e = time + 1;
		while (std::fabs(wrap(yaw() - M.yaw)) > .25 && time < e) {
			p->C = Ctl{yaw(), 1.2, 0, false};
			co_yield 0.0;
		}
		M.arms = A_BACK;
		co_yield .3;
		M.arms = A_BOWL;
		co_yield .1;
		p->busy = false;
		if (B.p != p || B.st != HAND) {
			M.arms = A_NONE;
			co_return false;
		}
		const double D = H(x.X - B.x, x.Z - B.z), T = std::max(.5, D / 15);
		off(p);
		lob(x.X, .3, x.Z, T, 0);
		B.to = q;
		B.aim = std::pair{x.X, x.Z};
		B.why = W_PASS;
		q->from = p;
		N.pass++;
		passS = p->s;
		co_yield .25;
		M.arms = A_NONE;
		co_return true;
	}
	Go clearIt(Man *p) {
		const int s = p->s;
		const auto [u, w] = local(s, B.x, B.z);
		if (u < 13 && std::fabs(w) > 7 && mayCorner(1 - s) && rnd() < (open ? .35 : .6)) {
			const double X = -A(s) * (L + 4), Z = B.z + sgn(B.z) * 5;
			co_return co_await kick(p, X, Z, .25, 9, .7, [this, X] {
				send(X, B.z + sgn(B.z) * 5, 13);
				B.vy = 2;
				B.why = W_CLEAR;
			});
		}
		const double u1 = u + rn(28, 42), w1 = cl(w * 1.3 + rn(-8, 8), -30, 30);
		const auto [X, Z] = world(s, u1, w1);
		const double X1 = X, Z1 = Z;
		co_return co_await kick(p, X1, Z1, .3, 0, 1, [this, X1, Z1, p] {
			tell("clear", p);
			lob(X1, .3, Z1, rn(1.9, 2.5), 0);
			B.why = W_CLEAR;
		});
	}
	Go punt(Man *p) {
		const int s = p->s;
		const double u = rn(56, 68), w = rn(-16, 16);
		const auto [X0, Z0] = world(s, u, w);
		const double X = X0, Z = Z0;
		if (B.st == HAND) {
			B.st = FEET; // he lets it fall before him
			B.tt = 0;
			B.vy = -.6;
			B.x = p->M.x + std::sin(p->M.yaw) * .5;
			B.z = p->M.z + std::cos(p->M.yaw) * .5;
			B.vx = B.vz = 0;
			p->M.arms = A_NONE;
		}
		p->C = Ctl{std::atan2(X - B.x, Z - B.z), 1.5, 0, false};
		co_return co_await kick(p, X, Z, .36, 0, 1, [this, X, Z] {
			const double T = rn(2.5, 2.9);
			lob(X, 2.0, Z, T, 0);
			B.why = W_LONG;
			run(duel(X, Z, T, nullptr, nullptr));
		});
	}

	// ================================================================ in the air
	// two men go up for it. The better placed one gets it, more often than not
	Go duel(double X, double Z, double T, Man *win, std::function<void(Man *)> then) {
		constexpr double up = .64, Y0 = 2.02;
		const double t0 = time + T;
		Man *C[2];
		double d[2];
		for (int s = 0; s < 2; s++) C[s] = closest(filter(men[s], [&](Man *p) { return p->i && !p->M.act && p != B.by; }), X, Z);
		for (int s = 0; s < 2; s++) d[s] = C[s] ? dist(C[s], X, Z) : 99;
		Man *h = win;
		if (!h) {
			const double a = d[0] + rn(-3, 3) - (C[0] ? 1.6 * C[0]->air : 0), b = d[1] + rn(-3, 3) - (C[1] ? 1.6 * C[1]->air : 0);
			h = a < b ? C[0] : C[1];
		}
		Man *o_ = C[1 - h->s];
		B.to = h;
		struct Up {
			Man *p;
			double ox, oz; // how far from the best place he jumps
		};
		// who loses the duel stands beside and behind the winner: the ball leaves without going through him
		auto beaten = [&](const Man *w, const Man *l) {
			const double a = A(w->s), mx = local(w->s, X, 0).first > 78 ? a * L - X : a, mz = local(w->s, X, 0).first > 78 ? -Z : 0, D = std::max(.1, H(mx, mz)), ux = mx / D, uz = mz / D;
			const double side = (l->M.x - X) * uz - (l->M.z - Z) * ux > 0 ? 1 : -1;
			return std::pair{-ux * .42 + uz * side * .52, -uz * .42 - ux * side * .52};
		};
		std::vector<Up> X_ = {{h, 0, 0}};
		if (o_ && o_ != h && dist(o_, X, Z) < T * 7) {
			const auto [ox, oz] = beaten(h, o_);
			X_.push_back({o_, ox, oz});
		}
		for (const Up &e : X_) { // who has far to go jumps out of his run, who is there waits and jumps from standing
			const double D = dist(e.p, X, Z), l = std::max(.05, T - up), g = std::atan2(X - e.p->M.x, Z - e.p->M.z), off_ = (D - 2.2) / l > 1.6 ? 2.2 : .45;
			Job j;
			j.x = X + e.ox - std::sin(g) * off_;
			j.z = Z + e.oz - std::cos(g) * off_;
			j.T = t0 - up;
			j.fast = true;
			j.face = off_ > 1 ? NAN : std::atan2(A(e.p->s), rn(-.5, .5));
			j.air = true;
			e.p->job = j;
		}
		co_yield std::function<bool()>([this, t0] { return time >= t0 - up || B.st != FREE; });
		if (B.st != FREE) {
			for (const Up &e : X_) e.p->job.reset();
			co_return false;
		}
		// each of them picks the jump that brings his forehead to the ball. How far does he miss it?
		struct Leap {
			Man *p = nullptr;
			const Clip *be = nullptr;
			Play o;
			double miss = 99, rx = 0, rz = 0;
		};
		auto jump = [&](Man *p, double ox, double oz, bool main_) {
			Leap l;
			l.p = p;
			const Mover &M = p->M;
			if (M.act) return l;
			const double sp = H(M.vx, M.vz), to = std::atan2(X - M.x, Z - M.z);
			double bk = 1e9;
			for (const Clip *c : DB.head) {
				if (c->s < 1.7 && main_ && (then || rnd() < .7)) continue;
				for (int mir = 0; mir < 2; mir++) {
					const double g = mir ? -1 : 1, r_ = c->hit / 30.0 / up;
					const auto way = carry(DB, *c, 0, c->hit, mir, 0);
					const double wd = cl(wrap((sp > 1.5 ? to : std::atan2(A(p->s), 0.0)) - M.yaw), -1.1, 1.1) * .85, y = M.yaw + wd, fx = way[0] * r_ / r_ + c->ball[0] * g, fz = way[1] + c->ball[1], q = (1 - std::exp(-9 * up)) / 9;
					const double hx = M.x + std::cos(y) * fx + std::sin(y) * fz + (M.vx - std::sin(y) * c->v) * q, hz = M.z - std::sin(y) * fx + std::cos(y) * fz + (M.vz - std::cos(y) * c->v) * q;
					const double wx = X + ox - hx, wz = Z + oz - hz, k = H(wx, wz) + std::fabs(sp - c->v) * .22 + rnd() * .35 + (c->s < 1.7 ? .5 : 0);
					if (k < bk) {
						bk = k;
						l.be = c;
						l.o.mir = mir;
						l.o.wx = cl(wx, -1.3, 1.3);
						l.o.wz = cl(wz, -1.3, 1.3);
						l.o.wd = wd;
						l.o.wt = up;
						l.o.rate = r_;
						l.rx = wx - l.o.wx;
						l.rz = wz - l.o.wz;
						l.miss = H(l.rx, l.rz);
					}
				}
			}
			return l;
		};
		auto near_ = [](const Man *p) { return p->job && p->job->air && !p->M.act; };
		Leap one = near_(h) ? jump(h, 0, 0, true) : Leap{}, two;
		const Up *second = X_.size() > 1 ? &X_[1] : nullptr;
		if (second && near_(second->p)) {
			if (one.miss > .9) { // the first one comes too late: is the other one there?
				two = jump(second->p, 0, 0, true);
				if (two.miss < one.miss - .3) {
					std::swap(one, two);
					if (two.p) {
						const auto [ox, oz] = beaten(one.p, two.p);
						two = jump(two.p, ox, oz, false);
					}
				} else
					two = jump(second->p, second->ox, second->oz, false);
			} else
				two = jump(second->p, second->ox, second->oz, false);
		}
		for (const Up &e : X_) e.p->job.reset();
		if (!one.be || one.miss > 1.5) { // nobody gets there: the ball comes down between them
			B.to = nullptr;
			co_return false;
		}
		h = one.p;
		B.to = h;
		B.vx -= one.rx / up; // the last bit the ball comes to him
		B.vz -= one.rz / up;
		if (one.be->s > 1) B.vy += cl(one.be->s - Y0, -.45, .45) / up; // and it has the height of his forehead
		X -= one.rx;
		Z -= one.rz;
		h->M.play(*one.be, one.o);
		if (two.be && two.miss < 2.5) two.p->M.play(*two.be, two.o);
		co_yield std::function<bool()>([this, t0] { return time >= t0 - .012 || B.st != FREE; });
		if (B.st != FREE || H(B.x - X, B.z - Z) > 1.5) co_return false;
		N.head++;
		off(h);
		own = h->s;
		if (then) {
			then(h);
			co_return true;
		}
		const int s = h->s;
		const auto [u, w] = local(s, X, Z);
		Man *q = closest(filter(men[s], [&](Man *p) { return p != h && p->i && !p->M.act && dist(p, X, Z) > 5; }), X + A(s) * 8, Z);
		if (u > 32 && q && dist(q, X, Z) < 22) {
			const double T1 = cl(dist(q, X, Z) / 12, .6, 1.3);
			lob(q->M.x + q->M.vx * T1 * .6, .5, q->M.z + q->M.vz * T1 * .6, T1, 0);
			B.to = q;
			B.aim = std::pair{q->M.x, q->M.z};
			B.why = W_NOD;
		} else {
			const double u1 = u + rn(15, 24), w1 = w + rn(-10, 10);
			const auto [x, z] = world(s, u1, w1);
			lob(cl(x, -48, 48), .4, cl(z, -31, 31), rn(1.2, 1.6), 0);
			B.why = W_CLEAR;
		}
		co_return true;
	}
	// whom does he mean with his cross? The one with the most room, and the better in the air. X, Z: where they will meet it
	Man *meant(int s, const std::vector<Man *> &box, double a, double &X, double &Z, double miss) {
		Man *h = nullptr;
		double top = -99;
		for (Man *q : box) {
			const double x = a * cl((q->M.x + q->M.vx * .9) * a + 1.2, 41.5, 47.2), z = cl(q->M.z + q->M.vz * .9, -8.5, 8.5);
			double room_ = 6;
			for (const Man *f : men[1 - s])
				if (f->i) room_ = std::min(room_, H(f->M.x - x, f->M.z - z));
			const double c = room_ * .5 + q->air * 1.1 - std::fabs(z) * .10 - H(x - q->M.x, z - q->M.z) * .30 + rn(-.8, .8);
			if (c > top) {
				top = c;
				h = q;
				X = x;
				Z = z;
			}
		}
		X += rn(-4, 4) * miss;
		Z += rn(-5, 5) * miss;
		return h;
	}
	// two men go up, one of each side: is it the attacker who gets his head to it? Who stands better, and who is the better header
	bool rises(const Man *h, const Man *d, double X, double Z, double T) {
		auto late_ = [&](const Man *p) { return dist(p, X, Z) - 1.6 > std::max(.1, T - .4) * 6.2; };
		if (!h || late_(h)) return false; // he cannot be there in time
		if (!d || late_(d)) return true;
		return rnd() < cl(sig((dist(d, X, Z) - dist(h, X, Z)) * .55 + (h->air - d->air) * .8 + .10), .18, .82);
	}
	Go crossing(Man *p, std::vector<Man *> box) {
		const int s = p->s;
		const double a = A(s), f = sgn(p->M.z ? p->M.z : 1);
		const bool far = rnd() < .6;
		double Z = -f * (far ? rn(2.5, 6) : rn(-2.5, 1)), X = a * rn(43, 46.5);
		Man *h = nullptr;
		if (open) h = meant(s, box, a, X, Z, .28 * (1 - .4 * p->cross));
		if (!h) h = closest(box, X, Z);
		double T = cl(H(X - B.x, Z - B.z) / 17, 1.0, 1.7);
		if (open) { // to where that man can really be when it comes, not somewhere before or behind him
			T = std::max(T, 1.15);
			const double fx = h->M.x + h->M.vx * .45, fz = h->M.z + h->M.vz * .45, D = H(X - fx, Z - fz), most = 1.0 + (T - .55) * 4.4;
			if (D > most) {
				X = fx + (X - fx) * most / D;
				Z = fz + (Z - fz) * most / D;
			}
		}
		Man *def = closest(filter(men[1 - s], [](Man *q) { return q->i && !q->M.act; }), X, Z);
		const bool his = open && rises(h, def, X, Z, T);
		Event *end = open ? nullptr : ending(s, .13, 9);
		const bool cutOut = !end && mayCorner(s) && rnd() < .4;
		Man *shutter = closest(filter(men[1 - s], [](Man *q) { return q->i != 0; }), B.x, B.z);
		const bool hits = !end && mayCorner(s) && dist(shutter, B.x, B.z) < (open ? 2.0 : 2.6) && rnd() < (open ? .3 : .5);
		co_return co_await kick(p, X, Z, .33, 0, 1, [=, this] {
			N.cross++;
			tell("cross", p, h);
			if (hits) {
				tell("block", shutter, p);
				B.by = shutter;
				B.byT = time;
				B.why = W_BLOCK;
				return behind(a, f, rn(1, 4));
			}
			// the attacker can do more than head it: with his back to the goal over his head, or out of the air as it drops
			if (open && his && !end && h && !h->M.act && T > .95) {
				double near_ = 9;
				for (const Man *f : men[1 - s])
					if (f->i) near_ = std::min(near_, dist(f, h->M.x, h->M.z));
				const double c_ = rnd(), brave = 1 + .9 * h->trick + .5 * h->shoot;
				const int what_ = c_ < .13 * brave ? 1 : c_ < (.13 + .29) * brave && near_ > .8 ? 2 : 0;
				if (what_ && a * (h->M.x + h->M.vx * .5) > 37.5) { // not from outside the box
					const Clip &ec = K(what_ == 1 ? "over" : "volley");
					// the ball goes where he can be: to him, if the place is too far away
					const double most = std::max(.6, (T - ec.hit / 30.0 - .35) * 3.6), far_ = dist(h, X, Z);
					const double k_ = far_ > most + .8 ? (most + .8) / far_ : 1, X1 = h->M.x + (X - h->M.x) * k_, Z1 = h->M.z + (Z - h->M.z) * k_;
					lob(X1, ec.s, Z1, T, rn(-1, 1));
					B.why = W_CROSS;
					run(acrobat(h, p, ec, X1, Z1, T));
					return;
				}
			}
			lob(X, 2.02, Z, T, rn(-2, 2));
			B.why = W_CROSS;
			run(duel(X, Z, T, end || his ? h : def, [=, this](Man *w) {
				if (end || w->s == s) { // the attacker has it: a header at the goal
					tell("header", w);
					skill(w, Man::K_AIR);
					w->from = p;
					return aimed(w, end ? end : fate(s, w, chance(X, Z, a), true), rn(13, 17), nullptr);
				}
				tell("head", w);
				skill(w, Man::K_AIR);
				if (cutOut) {
					B.why = W_CLEAR;
					return lob(-A(w->s) * (L + 3), .5, w->M.z + sgn(Z ? Z : 1) * 9, .9, 0);
				}
				const auto [u, v] = local(w->s, X, Z);
				const double u1 = u + rn(13, 24), v1 = v + rn(-14, 14);
				const auto [x, z] = world(w->s, u1, v1);
				lob(x, .3, cl(z, -31, 31), rn(1.1, 1.6), 0);
				B.why = W_CLEAR;
			}));
		});
	}

	// he meets a cross in the air with his boot. He stands so that the movement brings his foot to the ball at the right moment
	Go acrobat(Man *h, Man *from, const Clip &ec, double X, double Z, double T) {
		const double a = A(h->s), t0 = time + T, tw = ec.hit / 30.0;
		const bool back_ = ec.dir > 1; // over his head: he turns his back to the goal
		const int mir = h->left ? 1 : 0;
		const double goal = std::atan2(a * L - X, -Z * .6), yaw = goal + (back_ ? PI : 0);
		const auto c = carry(DB, ec, 0, ec.hit, mir, 0);
		const double bs = mir ? -1 : 1, y = yaw + c[2], dx = c[0] * std::cos(yaw) + c[1] * std::sin(yaw) + ec.ball[0] * bs * std::cos(y) + ec.ball[1] * std::sin(y), dz = -c[0] * std::sin(yaw) + c[1] * std::cos(yaw) - ec.ball[0] * bs * std::sin(y) + ec.ball[1] * std::cos(y);
		Job j;
		j.x = X - dx;
		j.z = Z - dz;
		j.T = t0 - tw;
		j.fast = true;
		j.face = yaw;
		j.air = true;
		h->job = j;
		B.to = h;
		co_yield std::function<bool()>([this, t0, tw] { return time >= t0 - tw || B.st != FREE; });
		h->job.reset();
		if (B.st != FREE || h->M.act || H(h->M.x - j.x, h->M.z - j.z) > 1.7) {
			B.to = nullptr;
			co_return false;
		}
		Play o;
		o.mir = mir;
		o.hit = ec.hit;
		o.to = ec.l;
		o.wt = tw;
		o.wd = cl(wrap(yaw - h->M.yaw), -1.6, 1.6);
		o.wx = cl(j.x - h->M.x, -1.3, 1.3);
		o.wz = cl(j.z - h->M.z, -1.3, 1.3);
		auto hit = std::make_shared<bool>(false);
		o.hitf = [hit] { *hit = true; };
		h->M.arms = A_NONE;
		h->M.play(ec, o);
		co_yield std::function<bool()>([hit, h] { return *hit || !h->M.act; });
		if (!*hit || B.st != FREE || H(B.x - X, B.z - Z) > 1.6) co_return false;
		(back_ ? N.over : N.volley)++;
		B.y += (ec.s - B.y) * .8;
		off(h);
		own = h->s;
		h->from = from;
		tell(back_ ? "overhead" : "volley", h, from, H(a * L - B.x, B.z));
		aimed(h, fate(h->s, h, chance(B.x, B.z, a) * (back_ ? .85 : 1), false), back_ ? rn(18, 22) : rn(21, 26), nullptr);
		sound("shot");
		co_return true;
	}

	// ================================================================ the shot and the keeper
	Man *keeper(int s) const {
		for (Man *q : men[s])
			if (!q->i) return q;
		return nullptr;
	}
	Go shot(Man *p, Event *e) {
		const double a = A(p->s);
		const double v = H(a * L - B.x, B.z) > 17 ? rn(23, 28) : rn(19, 24);
		const Target T = target(p->s, e, keeper(1 - p->s), v);
		tell("shoots", p, nullptr, H(a * L - B.x, B.z));
		p->C = Ctl{std::atan2(a * L - B.x, -B.z), 3, 0, false};
		const bool room_ = dist(closest(men[1 - p->s], p->M.x, p->M.z), p->M.x, p->M.z) > 2.6; // nobody near: he takes his leg right back
		const bool ok = co_await kick(p, T.x, T.z, room_ ? .46 : .36, 0, 1, [=, this] { aimed(p, e, v, std::make_shared<Target>(T)); });
		if (!ok) p->look = time + .2;
		co_return ok;
	}
	std::vector<Saving> saves(const Man *k) const {
		std::vector<Saving> o;
		for (const Clip *e : DB.dive)
			for (int mir = 0; mir < 2; mir++) {
				if (mir && std::fabs(e->v) < .1) continue;
				const Swing w = hands(k, e, mir);
				o.push_back({e, mir, w.t, w.x, e->s, w.z});
			}
		return o;
	}
	Swing hands(const Man *k, const Clip *e, int mir) const {
		Swing w;
		w.e = e;
		w.mir = mir;
		w.turn = cl(wrap(eye(k) - k->M.yaw), -1.2, 1.2);
		w.t = e->hit / 30.0;
		meets(k->M, w);
		return w;
	}
	// where it goes: past the keeper into the net, into his hands, or by the post
	Target target(int s, Event *e, const Man *k, double v, const Target *was = nullptr) {
		const double a = A(s), gx = a * L, far = -sgn(B.z ? B.z : rn(-1, 1)), g = rnd() < .66 ? far : -far;
		Target T;
		T.res = e->k;
		T.a = a;
		T.g = g;
		if (e->k == SAVE) {
			// one of the saves he can reach from here in this time. The ball goes to where his hands will be
			T.x = gx - a * .5;
			T.y = 1.2;
			T.z = k ? k->M.z : 0;
			if (!k) return T;
			double sum = 0;
			for (const Saving &q : saves(k)) {
				const double way = (gx - B.x) * a, here = (q.x - B.x) * a;
				if (here < .8 || here > way + .2 || std::fabs(B.z + (q.z - B.z) * (way / here)) > 3.45) continue; // the ball would have missed the goal
				const double side = std::fabs(q.e->v), hurry = q.t + .04 - H(q.x - B.x, q.z - B.z) / v;
				double w = q.e->T ? (q.y > 2.25 ? (mayCorner(s) ? .5 : 0) : q.y > 1.8 ? .3 : q.y < .5 ? .35 : .5) : side > 2.1 ? 1 : side > 1.2 ? .8 : .5;
				w *= std::exp(-std::max(0.0, hurry) * 8);
				if (was) w *= std::exp(-std::fabs(wrap(std::atan2(q.x - B.x, q.z - B.z) - std::atan2(was->x - B.x, was->z - B.z))) * 5);
				sum += w;
				if (rnd() * sum < w) T.s = q;
			}
			if (!T.s.e) { // nothing fits: he stands in the way and catches it
				for (const Saving &q : saves(k))
					if (q.e->T && std::fabs(q.y - 1.25) < std::fabs(T.s.y - 1.25)) T.s = q;
			}
			T.x = T.s.x;
			T.y = T.s.y;
			T.z = T.s.z;
			T.g = T.z < k->M.z ? -1 : 1;
		} else if (e->k == GOAL) {
			T.z = g * rn(2.3, 3.32);
			T.y = rnd() < .55 ? rn(.2, .7) : rn(1, 2.15);
			T.x = gx + a * .1;
		} else {
			const bool over = rnd() < .42;
			T.z = over ? g * rn(.3, 3.3) : g * rn(4.3, 7);
			T.y = over ? rn(3, 4.6) : rn(.3, 2.6);
			T.x = gx + a * .4;
			T.nod = over || rnd() < .45;
		}
		return T;
	}
	// a ball that he will not get: he goes for it all the same, to the right side or not, and is late
	void tries(Target &T, const Man *k, bool right, double v) {
		const double D = H(T.x - B.x, T.z - B.z), t = D / v, vy = (T.y - B.y) / t + 4.9 * t;
		double c = 1e9, gap = 0;
		for (const Saving &q : saves(k)) {
			const double u = cl(((q.x - B.x) * (T.x - B.x) + (q.z - B.z) * (T.z - B.z)) / (D * D), .05, 1), l = u * t, x = B.x + (T.x - B.x) * u, z0 = B.z + (T.z - B.z) * u, z = right ? z0 : 2 * k->M.z - z0, y = B.y + vy * l - 4.9 * l * l;
			const double off_ = H(q.x - x, q.z - z) + std::fabs(q.y - y) * 1.1, w = off_ + (q.e->T ? .9 : 0) + std::max(0.0, q.t - l) * 1.3;
			if (w >= c) continue;
			c = w;
			gap = off_;
			T.s = q;
			T.at = u;
		}
		T.late = !right ? rn(-.06, .08) : gap < .7 ? rn(.15, .25) : rn(.02, .12);
	}
	// he waits for his moment, goes, and gets up again. to = the ball that he will have
	Go dive(Man *k, Saving q, double wait, std::optional<std::pair<double, double>> to) {
		Mover &M = k->M;
		if (wait > .05) { // he is set: nobody saves a shot while he walks
			Job j;
			j.x = M.x + M.vx * .12;
			j.z = M.z + M.vz * .12;
			j.v = 1.2;
			j.face = eye(k);
			k->job = j;
			co_yield wait;
		}
		k->job.reset();
		if (M.act) co_return false;
		const Swing w = hands(k, q.e, q.mir);
		Play o;
		o.mir = q.mir;
		o.wd = w.turn;
		o.wt = w.t;
		if (to) {
			o.wx = cl(to->first - w.x, -.8, .8);
			o.wz = cl(to->second - w.z, -.8, .8);
		}
		M.arms = A_NONE;
		M.play(*q.e, o);
		if (q.e->T || !DB.rise[0]) co_return true;
		const Clip *e = q.e;
		co_yield until([=] { return !k->M.act || k->M.act->e != e || k->M.f >= k->M.act->to - 2; }, 3); // now he lies on the grass
		if (!k->M.act || k->M.act->e != e) co_return true;
		Play r;
		r.mir = q.mir;
		k->M.play(*DB.rise[B.p == k && B.st == HAND], r);
		co_return true;
	}
	Go flight(double t, Man *p, Event *e, Target T, Man *k) {
		co_yield t;
		busyShot = false;
		outcome(p, e, T, k);
		co_return true;
	}
	void aimed(Man *p, Event *e, double v, std::shared_ptr<Target> given) {
		const int s = p->s;
		const double a = A(s);
		Man *k = keeper(1 - s);
		Target T = given && e->k != SAVE ? *given : target(s, e, k, v, given.get());
		if (k && k->M.act) T.nod = true;
		if (k && !T.nod && e->k != SAVE) tries(T, k, e->k == WIDE || rnd() < .86, v);
		N.shot++;
		skill(p, H(a * L - B.x, B.z) > 19 ? Man::K_LONG : Man::K_HUNGRY);
		shotT = time;
		busyShot = true;
		shot_ = {B.x, B.z, a, time};
		// a man in the way can throw himself at it
		if (e->k == WIDE) {
			const double D = H(T.x - B.x, T.z - B.z);
			for (Man *f : men[1 - s]) {
				if (!f->i || f->M.act) continue;
				const double u = ((f->M.x - B.x) * (T.x - B.x) + (f->M.z - B.z) * (T.z - B.z)) / (D * D), l = u * D;
				if (l > 1.2 && l < 9 && H(B.x + (T.x - B.x) * u - f->M.x, B.z + (T.z - B.z) * u - f->M.z) < 1.15 && rnd() < .8) return blocked(p, e, f, u, T, v);
			}
		}
		const double D = H(T.x - B.x, T.z - B.z), t = T.res == SAVE && T.s.e ? std::max(D / v, T.s.t + .04) : D / v;
		lob(T.x, T.y, T.z, t, T.res == SAVE ? 0 : rn(-3, 3));
		B.why = W_SHOT;
		if (T.res == SAVE) {
			B.endT = time + t;
			B.end[0] = T.x;
			B.end[1] = T.y;
			B.end[2] = T.z;
		}
		if (k && !T.nod && T.s.e) {
			if (T.res == SAVE)
				run(dive(k, T.s, t - T.s.t, std::pair{T.x, T.z}));
			else
				run(dive(k, T.s, t * T.at - T.s.t + T.late, std::nullopt));
		}
		run(flight(t, p, e, T, k));
	}
	void blocked(Man *p, Event *e, Man *f, double u, const Target &T, double v) {
		const double t = (u * H(T.x - B.x, T.z - B.z)) / v;
		lob(f->M.x, rn(.4, 1), f->M.z, t, 0);
		B.why = W_SHOT;
		run(bounce(t, p, e, f));
	}
	Go bounce(double t, Man *p, Event *e, Man *f) {
		co_yield t;
		const int s = p->s;
		busyShot = false;
		cap("Shot blocked", s);
		tell("block", f, p, 1);
		note(e, p);
		const bool c = mayCorner(s) && (!open || rnd() < .7);
		const double a = A(s);
		B.by = f;
		B.byT = time;
		B.ax = B.az = 0;
		stale = true;
		B.why = W_BLOCK;
		if (c && rnd() < .7) {
			const double side = sgn(B.z ? B.z : rn(-1, 1));
			behind(a, side, rn(3, 5));
		} else {
			B.vx = -a * rn(1, 5);
			B.vz = rn(-6, 6);
			B.vy = rn(1, 4);
		}
		co_return true;
	}
	void behind(double a, double side, double up) {
		// off somebody and over the line beside the goal: a corner
		const double need = std::max(.12, (4.7 - B.z * side) / rn(7, 9.5)), run_ = std::max(1.2, L + .6 - B.x * a);
		B.vz = side * rn(7, 9.5);
		B.vx = a * std::min(11.0, (run_ / need) * .92);
		B.vy = up;
		B.ax = B.az = 0;
		stale = true;
		B.to = nullptr;
		B.aim.reset();
	}
	void outcome(Man *p, Event *e, const Target &T, Man *k) {
		B.endT = 0;
		const int s = p->s;
		const double a = A(s);
		if (e->k == GOAL) {
			tell("goal", p, nullptr, H(a * L - shot_.x, shot_.z));
			B.net = int(a);
			B.in = true;
			B.vx = a * cl(B.vx * a, 4, 27); // the net stops it, not the line
			B.ax = B.az = 0;
			playing = false;
			if (taking >= 0) return note(e, p);
			Call c{C_GOAL, s};
			c.p = p;
			c.e = e;
			call = c;
			what = 1 + C_GOAL;
			return;
		}
		if (e->k == SAVE) {
			note(e, p);
			sound("ooh");
			own = 1 - s;
			const bool c = mayCorner(s) && rnd() < (open ? .6 : .72);
			const Clip *w = T.s.e;
			const double side = w ? std::fabs(w->v) : 0, sure = !w ? .5 : w->T ? (w->s > 2.25 ? 0 : .97) : side < 1.2 ? .75 : w->s > 1.6 || side > 2.1 ? .25 : .5;
			const bool holds = rnd() < sure * (c && sure < .9 ? .6 : 1) || !k;
			if (k) tell("save", k, p, (holds ? 0 : c && w && w->s > 2.25 ? 2 : 1) + (side > 1.6 ? 10 : 0)); // 0 he has it, 1 away with it, 2 over the bar; 10 more = he had to fly
			if (holds) {
				B.st = HAND;
				B.p = k;
				B.vx = B.vz = B.vy = 0;
				if (k) k->got = time + 1.2;
				return;
			}
			B.by = k;
			B.byT = time;
			B.ax = B.az = 0;
			stale = true;
			B.why = W_BLOCK;
			if (c && w && w->s > 2.25) { // over the bar
				behind(a, T.g, 4.5);
				B.vz *= .3;
			} else if (c)
				behind(a, T.g, rn(1.5, 3.5));
			else {
				B.vx = -a * rn(2, 5);
				B.vz = T.g * rn(5, 9);
				B.vy = rn(1.5, 3);
			}
			return;
		}
		note(e, p);
		tell("miss", p, nullptr, T.post ? 2 : T.y > 2.6 ? 1 : 0);
		cap(T.post ? "Off the post" : T.y > 2.6 ? "Over the bar" : "Just wide", s);
		sound("ooh");
	}

	// ================================================================ tackles and fouls
	// a foul that the plan asks for: in the box for a penalty, in front of it for a free kick
	bool trap() {
		const int s = B.p ? B.p->s : own;
		Event *e = given(s);
		const double l = late(e);
		if (!e || l < -1 || busyShot || B.st == HAND) return false;
		const double more = cl(l * 2, 0, 8); // the longer it takes, the less particular
		auto there = [&](const Man *q) {
			const auto [u, w] = local(s, q->M.x, q->M.z);
			return e->how == 1 ? u > 88.8 && u < 103.6 && std::fabs(w) < 19.4 : u > 77 - more && u < 87.8 && std::fabs(w) < 17 + more;
		};
		auto beside = [&](const Man *q, double most) {
			Man *t = closest(filter(men[1 - s], [&](Man *x) { return x->i && !x->M.act && time > x->out; }), q->M.x, q->M.z);
			return t && dist(t, q->M.x, q->M.z) < most ? t : nullptr;
		};
		Man *p = B.p && B.p->i && B.st == FEET && !B.p->busy && !B.p->M.act ? B.p : nullptr, *t = nullptr;
		if (p && there(p))
			t = beside(p, 1.45 + cl(l * .5, 0, 1.8));
		else if (e->how == 1 && l > .3 && local(s, B.x, B.z).first > 80 - more) // somebody is held in the box while the ball is near
			for (Man *q : men[s])
				if (q->i && q != B.p && !q->M.act && there(q) && (t = beside(q, 1.1 + cl(l * .15, 0, .9)))) {
					p = q;
					break;
				}
		if (!t) return false;
		Event *card = cardFor(t);
		run(trip(t, p, card && late(card) > -4 ? card : nullptr, e));
		return true;
	}
	// he comes too late: the foot hits the leg and not the ball
	Go trip(Man *t, Man *p, Event *card, Event *set) {
		const double tw = .2, X = p->M.x + p->M.vx * tw, Z = p->M.z + p->M.vz * tw;
		t->out = time + 1.2;
		const Swing at = strike(t, std::atan2(X - t->M.x, Z - t->M.z), tw, 8, .6, [] {}, 0, .3);
		if (t->M.act) {
			t->M.act->wx += cl(X - at.x, -.7, .7);
			t->M.act->wz += cl(Z - at.z, -.7, .7);
		}
		co_yield tw;
		if (!playing || p->M.act) co_return false;
		run(foul(t, p, card, set));
		co_return true;
	}
	void tackles() {
		if (trap() || slideAt()) return;
		Man *t = press, *p = B.p;
		if (!t || !p || !p->i || p->s == t->s || B.st != FEET || t->M.act || time < t->out || p->busy) return;
		const double d = dist(t, B.x, B.z);
		Event *card = cardFor(t);
		if (d > 1.55 + cl(late(card) * .06, 0, 1)) return;
		const double e = edge(p->s), u = local(t->s, B.x, B.z).first;
		const bool loose = dist(p, B.x, B.z) > .95;
		if (card && late(card) > 0 && u > 18) return run(foul(t, p, card));
		if (d > 1.55) return;
		const double rate_ = 1.05 + (loose ? 1.2 : 0) - e * .85 + (u < 20 ? -.3 : 0) + (tactic[t->s].press - .5) * .5;
		if (rnd() > rate_ * .1 * (1 + .8 * std::max(t->sk[Man::K_THIEF], t->sk[Man::K_WINNER]))) return;
		N.tackle++;
		const bool win = rnd() < cl(.55 - e * .42 + (loose ? .15 : 0) + .14 * (t->stop - p->trick) + .16 * std::max(t->sk[Man::K_THIEF], t->sk[Man::K_WINNER]), .08, .95);
		if (win) skill(t, t->sk[Man::K_THIEF] > 0 ? Man::K_THIEF : Man::K_WINNER);
		if (!win && fouls[t->s] > 0 && rnd() < (u < 38 ? .1 : .3) * t->heat * (1 - push[p->s]) && u > 18) return run(foul(t, p, nullptr));
		if (!win && open && !p->M.act && rnd() < .60 + .35 * p->trick) return run(beats(p, t)); // he does not only keep it: he sends him the wrong way
		stab(t, p, win);
	}
	// ---- what a dribbler can do. A step-over, two of them, or one sharp cut: the weight goes to one side and he to the other
	Go beats(Man *p, Man *t) {
		N.trick++;
		trickT = time;
		p->busy = true;
		const double a = A(p->s), way = std::atan2(a * (L + 4) - p->M.x, -p->M.z * .5), off_ = wrap(std::atan2(t->M.x - p->M.x, t->M.z - p->M.z) - way);
		double side = off_ > 0 ? -1 : 1; // past him where he does not stand
		if (std::fabs(p->M.z) > 27 && (p->M.z > 0 ? std::sin(way + side * .8) * 0 + std::cos(way + side * .8) > 0 : std::cos(way + side * .8) < 0)) side = -side; // not over the line
		const int kind = p->trick < -.15 ? 2 : pick(3);
		auto mine = [this, p] { return B.p == p && playing; };
		auto stop_ = [p] {
			p->M.tilt = 0;
			p->busy = false;
		};
		t->out = time + 1.35;
		if (kind < 2)
			for (int n = 0; n <= kind; n++) {
				// the foot goes around the ball from the inside to the outside, without touching it
				const int sd = ((side > 0) == (n % 2 == 0)) ? 1 : 0; // 0 left, 1 right
				const double T = kind ? .27 : .34, t0 = time, out_ = sd ? -1 : 1;
				p->M.tilt = (sd ? 1 : -1) * .20;
				while (time - t0 < T) {
					const double u = (time - t0) / T, g = PI * (1 - u), c = std::cos(p->M.yaw), s = std::sin(p->M.yaw), fx = -out_ * std::cos(g) * .30, fz = .40 + .24 * std::sin(g);
					p->M.tch = Mover::Touch{p->M.x + fx * c + fz * s, .05 + .13 * std::sin(PI * u), p->M.z - fx * s + fz * c, .08, .22, .08, sd};
					p->C = Ctl{way, 2.9, 0, false};
					co_yield 0.0;
					if (!mine()) {
						stop_();
						co_return false;
					}
				}
			}
		else {
			p->M.tilt = side * .24;
			p->C = Ctl{way - side * .35, 3.4, 0, false};
			co_yield .20;
			if (!mine()) {
				stop_();
				co_return false;
			}
		}
		// the other one goes where he was sent
		if (!t->M.act && dist(t, B.x, B.z) < 2.4) {
			const double g = way - side * .9;
			strike(t, std::atan2(B.x + std::sin(g) * .9 - t->M.x, B.z + std::cos(g) * .9 - t->M.z), .2, 8, .55, [] {}, 0, .3);
		}
		p->M.tilt = -side * .10;
		tell("past", p, t, 1);
		const double e = time + .75;
		while (time < e && mine()) {
			const double u = 1 - (e - time) / .75;
			p->C = Ctl{way + side * (kind == 2 ? 1.0 : .72) * (1 - .55 * u), std::min(p->top * .93, 6.9), 9, true};
			co_yield .05;
		}
		stop_();
		co_return true;
	}
	double trickT = -9; // when somebody last tried it
	// too far for a foot, at a run, and the other one is getting away: he goes to ground
	bool slideAt() {
		Man *p = B.p;
		if (!p || !p->i || B.st != FEET || p->busy || time < slideT) return false;
		const int s = 1 - p->s;
		const double u = local(s, B.x, B.z).first;
		if (u < 15 && std::fabs(B.z) < 20) return false; // not in his own box
		for (Man *t : men[s]) {
			if (!t->i || t->M.act || time < t->out) continue;
			const Mover &M = t->M;
			const double X = B.x + p->M.vx * .33, Z = B.z + p->M.vz * .33, d = H(X - M.x, Z - M.z), v = H(M.vx, M.vz);
			if (d < 1.9 || d > 3.6 || v < 3.6 || std::fabs(wrap(std::atan2(X - M.x, Z - M.z) - std::atan2(M.vx, M.vz))) > .6) continue;
			const double e = edge(p->s);
			Event *card = cardFor(t);
			const bool due = card && late(card) > -3;
			if (rnd() > .06 + (due ? .25 : 0)) continue;
			slideT = time + rn(35, 80);
			N.slide++;
			const bool win = rnd() < cl(.5 - e * .4, .1, .9), bad = !win && (due || (fouls[s] > 0 && rnd() < .5 * (1 - push[p->s])));
			run(slide(t, p, win, bad, bad && card && late(card) > -6 ? card : nullptr));
			return true;
		}
		return false;
	}
	Go slide(Man *t, Man *p, bool win, bool bad, Event *card) {
		Mover &M = t->M;
		const Clip &e = *DB.slide[0];
		const double tw = e.hit / 30.0, X = B.x + p->M.vx * tw, Z = B.z + p->M.vz * tw, wd = wrap(std::atan2(X - M.x, Z - M.z) - M.yaw), y = M.yaw + wd;
		// who misses comes up short: the other one runs past his foot, not through his legs
		const double k = carry(DB, e, 0, e.hit, 0, 0)[1] + e.ball[1] + (win || bad ? 0 : .95);
		t->out = time + 1.9;
		M.arms = A_NONE;
		Play o;
		o.wd = wd;
		o.wt = .22;
		o.wx = cl(X - M.x - std::sin(y) * k, -.8, .8);
		o.wz = cl(Z - M.z - std::cos(y) * k, -.8, .8);
		M.play(e, o);
		M.act->ox *= .3;
		M.act->oz *= .3;
		co_yield tw;
		if (!playing || B.p != p || (B.st != FEET && B.st != GLIDE) || H(B.x - X, B.z - Z) > 1.5) co_return false;
		if (bad && dist(t, p->M.x, p->M.z) < 2.6) {
			run(foul(t, p, card));
			co_return false;
		}
		if (!win) co_return false;
		tell("slide", t, p);
		off(t);
		own = p->s;
		const double g = std::fabs(B.z) > 20 ? std::atan2(std::sin(y) * .6, sgn(B.z)) : y + rn(-.5, .5), v = rn(6, 11);
		B.vx = std::sin(g) * v;
		B.vz = std::cos(g) * v;
		B.vy = rn(.5, 2);
		B.why = W_TACKLE;
		p->out = time + .6;
		p->busy = false;
		// his legs lie across the way of the other one: over them he goes, and gets up again
		const double pv = H(p->M.vx, p->M.vz);
		if (pv > 2.2 && !p->M.act && std::fabs(std::sin(std::atan2(p->M.vx, p->M.vz) - y)) > .5) {
			co_yield .07;
			if (playing && !p->M.act && B.p != p && dist(p, M.x, M.z) < 1.9) {
				static const char *F[3] = {"fall_127_23", "fall_127_24", "fall_128_10"};
				p->C.reset();
				p->busy = false;
				p->out = time + 1.9;
				p->M.play(K(F[pick(3)]), {});
			}
		}
		co_return true;
	}
	// foot out for the ball. Won: it is loose. Missed: he is out of it for a moment
	void stab(Man *t, Man *p, bool win) { run(stab_(t, p, win)); }
	Go stab_(Man *t, Man *p, bool win) {
		Mover &M = t->M;
		const double tw = .2, X = B.x + p->M.vx * tw, Z = B.z + p->M.vz * tw;
		t->out = time + (win ? .35 : rn(.7, 1.1));
		const auto at = strike(t, std::atan2(X - M.x, Z - M.z), tw, 8, .55, [this, t, p, win] {
			if (B.p == p) tell(win ? "tackle" : "past", win ? t : p, win ? p : t);
			if (!win || B.p != p) return;
			const Mover &M = t->M;
			off(t);
			own = p->s;
			const bool edgy = std::fabs(B.z) > 24 && rnd() < .55;
			const double g = edgy ? std::atan2(rn(-1, 1), sgn(B.z)) : std::atan2(M.vx + (B.x - M.x) * 3, M.vz + (B.z - M.z) * 3) + rn(-.8, .8), v = edgy ? rn(6, 10) : rn(2.5, 6);
			B.vx = std::sin(g) * v;
			B.vz = std::cos(g) * v;
			B.vy = rn(0, 1.2);
			B.why = W_TACKLE;
			p->out = time + rn(.35, .7);
		}, 0, .3);
		if (M.act) {
			M.act->wx += cl(X - at.x, -.4, .4);
			M.act->wz += cl(Z - at.z, -.4, .4);
		}
		co_return true;
	}
	Go foul(Man *t, Man *p, Event *e, Event *set = nullptr) {
		playing = false;
		static const char *F[3] = {"fall_127_23", "fall_127_24", "fall_128_10"};
		const Clip &f = K(F[pick(3)]);
		t->out = time + 1;
		p->C.reset();
		p->busy = false;
		if (!p->M.act) p->M.play(f, {});
		if (B.p == p) {
			B.st = FREE;
			B.p = nullptr;
			B.vx = p->M.vx * 1.3 + rn(-1, 1);
			B.vz = p->M.vz * 1.3 + rn(-1, 1);
			B.vy = .5;
		}
		B.by = t;
		B.byT = time;
		stale = true;
		N.foul++;
		if (!e && !set) fouls[t->s]--;
		sound("whistle");
		out.push_back({"foul", "", t->s, e});
		tell("foul", t, p, set ? set->how : 0);
		Call c{C_FOUL, p->s, p->M.x, p->M.z, t, p, e, set};
		call = c;
		what = 1 + C_FOUL;
		co_yield 0.0;
		co_return true;
	}

	// ================================================================ the ball
	static void roll(Ball &b, double dt) { // one small step of a ball nobody touches
		b.vx += b.ax * dt;
		b.vz += b.az * dt;
		b.x += b.vx * dt;
		b.z += b.vz * dt;
		if (b.y > R + .005 || b.vy > 0) {
			b.vy -= (9.8 + b.dip) * dt;
			b.y += b.vy * dt;
			if (b.y <= R) {
				b.y = R;
				b.ax = b.az = b.dip = 0;
				if (b.vy < -1.1) {
					b.vy *= -.52;
					b.vx *= .8;
					b.vz *= .8;
				} else
					b.vy = 0;
			}
		} else {
			b.y = R;
			const double v = H(b.vx, b.vz), n = std::max(0.0, v - (C0 + C1 * v) * dt), k = v > 0 ? n / v : 0;
			b.vx *= k;
			b.vz *= k;
		}
	}
	// the net gives way before the ball, takes its speed and lets it fall: from inside, from the side and from above
	void netting(double was, double dt) {
		const double X = std::fabs(B.x);
		if (X <= L) {
			B.in = false;
			return;
		}
		constexpr double WIDE_ = 3.72, HIGH = 2.5, TOP = 1.45;
		if (was <= L && !B.net) B.in = std::fabs(B.z) < WIDE_ && B.y < HIGH;
		if (X > L + 3.2 || std::fabs(B.z) > WIDE_ + 1 || B.y > HIGH + .8) return;
		const double a = sgn(B.x), s = sgn(B.z), back = L + 2 - .55 * std::pow(cl(B.y / HIGH, 0, 1), 2);
		// how far it has pushed each sheet, and which way the sheet pushes it
		auto push = [&](double d, double &v, double way) {
			if (d <= 0) return;
			const double k = way * 560 * std::min(d, 1.0);
			v += k * dt;
			if (v * way > 0) v *= std::exp(-22 * dt); // it does not throw the ball back, it lets go of it
			for (double *q : {&B.vx, &B.vy, &B.vz})
				if (q != &v) *q *= std::exp(-7 * dt);
			B.ax = B.az = B.dip = 0;
		};
		if (B.in) {
			push(X + R - back, B.vx, -a);
			push(std::fabs(B.z) + R - WIDE_, B.vz, -s);
			if (X < L + TOP) push(B.y + R - HIGH, B.vy, -1);
			return;
		}
		const double side = WIDE_ + R - std::fabs(B.z), roof = HIGH + R - B.y, rear = back + R - X;
		if (side <= 0 || roof <= 0 || rear <= 0) return;
		if (roof < side && roof < rear && X < L + TOP) {
			push(roof, B.vy, 1);
			B.vx += a * 1.6 * dt; // it hangs down to the back
		} else if (side < rear)
			push(side, B.vz, s);
		else
			push(rear, B.vx, a);
	}
	// behind the lines: the boards send it back, the crowd keeps it
	void stands() {
		const double ax = std::fabs(B.x), az = std::fabs(B.z), sx = sgn(B.x), sz = sgn(B.z);
		if (ax < 57 && az < 38.4) return;
		if (B.y < 1 && ax < 60 && az < 41) {
			if (ax >= 57 && B.vx * sx > 0) {
				B.vx *= -.35;
				B.x = sx * 57;
			}
			if (az >= 38.4 && B.vz * sz > 0) {
				B.vz *= -.35;
				B.z = sz * 38.4;
			}
			B.ax = B.az = 0;
			return;
		}
		const double d = std::max(ax - 60.2, az - 41.2), y = 1.7 + d * .587;
		if (d > 0 && B.y < y) {
			B.vx = B.vz = B.vy = B.ax = B.az = 0;
			B.y = y;
		}
	}
	// a ball that comes down from his chest or his thigh falls, and hops once
	void settle(double dt) {
		if (B.y <= R + .015 && std::fabs(B.vy) < .6) {
			B.y += (R - B.y) * std::min(1.0, dt * 12);
			B.vy = 0;
			return;
		}
		B.vy -= 9.8 * dt;
		B.y += B.vy * dt;
		if (B.y < R) {
			B.y = R;
			B.vy *= -.28;
		}
	}
	void ball(double dt) {
		Man *p = B.p;
		B.tt += dt;
		const double k = 1 - std::exp(-dt * 2.1);
		bx += (B.x - bx) * k;
		bz += (B.z - bz) * k;
		if (B.lies)
			B.vx = B.vz = B.vy = 0;
		else if (B.st == FEET && p && p->M.run && !p->M.act && p->i) { // running with it: every touch comes from the foot that swings forward
			Mover &M = p->M;
			if (B.next <= 0) push_on(p, true);
			B.x += B.vx * dt;
			B.z += B.vz * dt;
			const double f = std::exp(-SLOW * dt);
			B.vx *= f;
			B.vz *= f;
			settle(dt);
			const double l = B.next - time;
			if (!B.told && l < .12) { // his foot goes there
				B.told = true;
				const double g = (1 - std::exp(-SLOW * l)) / SLOW;
				M.touch(B.x + B.vx * g, R, B.z + B.vz * g, .26, std::max(.03, l), B.side);
			}
			if (l <= 0) push_on(p, false);
			const double rx = B.x - M.x, rz = B.z - M.z;
			if (H(rx, rz) > 3.4) {
				off(p);
				stale = true;
			}
		} else if (B.st == FEET && p) { // small touches with the foot that is free
			B.next = 0;
			Mover &M = p->M;
			const double sp = H(M.vx, M.vz), h = sp > .5 ? std::atan2(M.vx, M.vz) : M.yaw, hx = std::sin(h), hz = std::cos(h);
			B.x += B.vx * dt;
			B.z += B.vz * dt;
			const double ahead_ = H(B.x - M.x, B.z - M.z), away = p->i && !M.act && ahead_ > .98;
			const double f = std::exp(-(away ? 1.9 : .7) * dt);
			B.vx *= f;
			B.vz *= f;
			settle(dt);
			if (away) { // it has run away from him a little: he goes after it, it does not come back by itself
				const double v_ = std::max(2.6, std::min(4.5, std::hypot(M.gx, M.gz)));
				M.gx = (B.x - M.x) / ahead_ * v_;
				M.gz = (B.z - M.z) / ahead_ * v_;
			}
			const double rx = B.x - M.x, rz = B.z - M.z, ah = rx * hx + rz * hz, sd = std::fabs(rx * hz - rz * hx), nr = .44 + .045 * sp, fa = .62 + .17 * sp;
			if (!B.pre && !away && (ah < nr + .05 || sd > .3 + .03 * sp || ah > fa * 1.7) && B.tt > .16) {
				const double far_ = cl((H(rx, rz) - .55) / .5, 0, 1), in = .09 + .08 * far_; // a ball further away takes his leg longer
				B.pre = time + in;
				if (p->i) M.touch(B.x + B.vx * in, R, B.z + B.vz * in, in + .19, in);
			}
			if (B.pre && time >= B.pre) {
				B.pre = 0;
				const double T = .5;
				p->foot = -(p->foot ? p->foot : 1);
				const double ft = p->foot * .09, g = 1.18 / T;
				double vx = (M.x + M.vx * T + hx * fa + hz * ft - B.x) * g, vz = (M.z + M.vz * T + hz * fa - hx * ft - B.z) * g;
				const double l = H(vx, vz), m = sp + 3.2;
				if (l > m) {
					vx *= m / l;
					vz *= m / l;
				}
				B.vx = vx;
				B.vz = vz;
				B.tt = 0;
			}
			if (H(rx, rz) > 2.6) {
				off(p);
				stale = true;
			} // too far ahead: anybody's ball
		} else if (B.st == GLIDE) {
			auto &g = B.g;
			g.t += dt;
			const double u = std::min(1.0, g.t / g.d), u2 = u * u, u3 = u2 * u, a = 2 * u3 - 3 * u2 + 1, b = (u3 - 2 * u2 + u) * g.d, c = -2 * u3 + 3 * u2, e = (u3 - u2) * g.d;
			B.x = a * g.a[0] + b * g.v[0] + c * g.b[0] + e * g.w[0];
			B.z = a * g.a[1] + b * g.v[1] + c * g.b[1] + e * g.w[1];
			B.y += (R - B.y) * std::min(1.0, dt * 14);
		} else if (B.st == HAND && p) {
			const bool in_box = !p->i && (playing || what != 1 + C_THROWIN);
			if (in_box) inside(p);
			const auto l = p->M.joint(9), r = p->M.joint(13);
			const double c = std::cos(p->M.yaw), s = std::sin(p->M.yaw);
			B.x = (l[0] + r[0]) / 2;
			B.y = std::max(R, (l[1] + r[1]) / 2);
			B.z = (l[2] + r[2]) / 2;
			if (p->M.act) { // between his palms
				double o[2][3], P_[2][3];
				for (int j = 0; j < 2; j++) {
					const float *f = &DB.off[(9 + j * 4) * 3];
					const double n = std::sqrt(double(f[0]) * f[0] + double(f[1]) * f[1] + double(f[2]) * f[2]);
					for (int k_ = 0; k_ < 3; k_++) o[j][k_] = f[k_] / n * .13;
					const auto q = p->M.joint(9 + j * 4, o[j]);
					for (int k_ = 0; k_ < 3; k_++) P_[j][k_] = q[k_];
				}
				B.x = (P_[0][0] + P_[1][0]) / 2;
				B.y = std::max(R, (P_[0][1] + P_[1][1]) / 2);
				B.z = (P_[0][2] + P_[1][2]) / 2;
			}
			if (p->M.arms == A_BACK || p->M.arms == A_BOWL) {
				B.x = r[0];
				B.y = r[1] + .08;
				B.z = r[2];
			} else if (p->M.arms) {
				B.x += s * .1;
				B.z += c * .1;
			} else if (!p->M.act)
				p->M.arms = A_HOLD;
			if (in_box) { // not even the ball at the end of his arm goes over the line
				const double du = B.x * A(p->s) + L - 16.40, dw = std::fabs(B.z) - 20.05;
				if (du > 0) {
					p->M.x -= du * A(p->s);
					p->M.sx -= du * A(p->s);
					B.x -= du * A(p->s);
				}
				if (dw > 0) {
					const double g = sgn(B.z);
					p->M.z -= dw * g;
					p->M.sz -= dw * g;
					B.z -= dw * g;
				}
			}
		} else if (B.st == FREE) {
			const double was = std::fabs(B.x);
			roll(B, dt);
			netting(was, dt);
			if (B.endT && time >= B.endT) {
				B.x = B.end[0];
				B.y = B.end[1];
				B.z = B.end[2];
			}
			stands();
			if (B.net) {
				const double a = B.net;
				if (B.x * a < 52.75 && B.vx * a < 0) {
					B.x = a * 52.75;
					B.vx = 0;
				}
			} else if (playing && !busyShot)
				touch();
		}
	}
	// he runs with the ball. Now his foot is at it: where shall it be when a foot can reach it again? In a crowd he takes it along with every step,
	// on open grass he plays it ahead and runs after it
	static constexpr double SLOW = 1.25;
	void push_on(Man *p, bool first) {
		Mover &M = p->M;
		const Ctl C = p->C ? *p->C : Ctl{M.yaw, 3, 3, false};
		const double sp = H(M.vx, M.vz), e = dist(closest(men[1 - p->s], M.x, M.z), M.x, M.z), turn = std::fabs(wrap(C.d - std::atan2(M.vx, M.vz)));
		int n = sp < 3.7 || e < 2.6 || turn > .45 ? 1 : sp < 5.4 || e < 5 ? 2 : e > 9 && C.v > 5.5 ? 4 : 3; // steps until the next touch
		double l;
		if (first) {
			const double a = M.until(0), b = M.until(1);
			B.side = a < b ? 0 : 1;
			if (std::min(a, b) < .11) B.side = 1 - B.side;
			l = M.until(B.side);
			if (l < .11) l += .3;
		} else {
			l = M.after(n * .5);
			if (n % 2) B.side = 1 - B.side;
		}
		B.dir = C.d;
		B.v = C.v;
		// where he will be then: his way with the new wish
		const double gx = M.gx, gz = M.gz;
		double wx = std::sin(C.d) * C.v - M.vx, wz = std::cos(C.d) * C.v - M.vz;
		const double w = H(wx, wz), m = C.sharp ? 2.5 : 2;
		if (w > m) {
			wx *= m / w;
			wz *= m / w;
		}
		M.gx = M.vx + wx;
		M.gz = M.vz + wz;
		const auto q = M.path(l);
		M.gx = gx;
		M.gz = gz;
		const double v = H(q[1], q[4]), hx = v > .5 ? q[1] / v : std::sin(M.yaw), hz = v > .5 ? q[4] / v : std::cos(M.yaw), far = .45 + .03 * v, aside = B.side ? -.09 : .09;
		const double X = q[0] + (M.x - M.sx) * .3 + hx * far + hz * aside, Z = q[3] + (M.z - M.sz) * .3 + hz * far - hx * aside, g = SLOW / (1 - std::exp(-SLOW * l));
		B.vx = (X - B.x) * g;
		B.vz = (Z - B.z) * g;
		const double u = H(B.vx, B.vz), top = sp + 5;
		if (u > top) {
			B.vx *= top / u;
			B.vz *= top / u;
		}
		B.next = time + l;
		B.told = false;
		B.tt = 0;
	}
	// the ball flies, he runs: in how many seconds are they as near to each other as they get, and how near is that?
	std::pair<double, double> nearest(const Man *p) const {
		const Mover &M = p->M;
		const double rx = B.x - M.x - std::sin(M.yaw) * .26, rz = B.z - M.z - std::cos(M.yaw) * .26, vx = B.vx - M.vx, vz = B.vz - M.vz, v2 = vx * vx + vz * vz;
		const double l = v2 < .3 ? 0 : -(rx * vx + rz * vz) / v2;
		return {l, H(rx + vx * std::max(0.0, l), rz + vz * std::max(0.0, l))};
	}
	void reaches(Man *p, double l) { // his foot is at the place in time
		p->ready = true;
		p->readyT = time + l + .12;
		p->M.touch(B.x + B.vx * l, std::max(R, B.y + B.vy * l - 4.9 * l * l * (B.y > R + .05)), B.z + B.vz * l, l + .26, std::max(.05, l));
	}
	// who gets a foot, a chest or a hand to it?
	void touch() {
		if (B.y > 1.5) return;
		Man *b = nullptr;
		double c = 9;
		const double v = H(B.vx, B.vz);
		for (int s = 0; s < 2; s++)
			for (Man *p : men[s]) {
				if (p->M.act || (p->job && p->job->air) || (p == B.by && time < B.byT + .4) || time < p->out) continue;
				const bool box = hands(p);
				const double d = H(B.x - p->M.x - std::sin(p->M.yaw) * .2, B.z - p->M.z - std::cos(p->M.yaw) * .2) - (p == B.to ? .3 : 0) - (box ? .5 : 0) + (B.by && p->s != B.by->s ? .25 * push[B.by->s] - .4 * std::max(p->sk[Man::K_THIEF], p->sk[Man::K_SHADOW]) : 0);
				if (d < .62 && d < c) {
					c = d;
					b = p;
				}
			}
		if (!b) {
			if (B.to && !B.once && playsOn(B.to)) return;
			Man *q = B.to ? B.to : go_[0] && go_[1] ? (dist(go_[0], B.x, B.z) < dist(go_[1], B.x, B.z) ? go_[0] : go_[1]) : go_[0] ? go_[0] : go_[1];
			if (q && !q->M.act && q->i && !(q->ready && time < q->readyT)) {
				const auto [l, e] = nearest(q);
				if (l > .02 && l < .26 && e < .85) reaches(q, l);
			}
			return;
		}
		if (b->i && B.y < .88) { // not before it is there: his boot goes to the ball, and the ball comes to his boot
			const double l = nearest(b).first;
			if (l > .010 && l < .3) {
				if (!(b->ready && time < b->readyT)) reaches(b, l);
				return;
			}
		}
		const int s = b->s;
		const bool mate = passS == s && B.why == W_PASS;
		if (b != B.to && b->s != (B.by ? B.by->s : s) && v > 13 && rnd() < .5) {
			B.by = b;
			B.byT = time;
			B.vx = -B.vx * rn(.1, .3) + rn(-3, 3);
			B.vz = -B.vz * rn(.1, .3) + rn(-3, 3);
			B.vy = rn(0, 2.5);
			B.to = nullptr;
			stale = true;
			return;
		} // it hits him and comes off
		if (B.why == W_PASS) {
			if (mate)
				N.passOk++;
			else {
				N.cut++;
				skill(b, b->sk[Man::K_THIEF] > 0 ? Man::K_THIEF : Man::K_SHADOW);
			}
		}
		take(b);
	}
	// is there nobody left between him and the goal but the keeper?
	bool alone(const Man *p) const {
		const auto [u, w] = local(p->s, p->M.x, p->M.z);
		if (u < 64) return false;
		for (const Man *f : men[1 - p->s]) {
			if (!f->i) continue;
			const auto [fu, fw] = local(p->s, f->M.x, f->M.z);
			if (fu > u - .4 && std::fabs(fw - w) < 3.5 + (fu - u) * .55) return false;
		}
		return true;
	}
	void take(Man *p) {
		if (B.by != p || B.why != W_NONE)
			tell(!p->i && local(p->s, B.x, B.z).first < 16.5 && B.why != W_PASS ? "gathers" : B.why == W_PASS ? (passS == p->s ? "to" : "cut") : B.why == W_TACKLE ? "won" : "loose", p, B.by, alone(p) ? 2 : p->run && p->run->deep ? 1 : 0);
		if (flag && flag->q != p) flag.reset();
		if (open && !flag && std::find(beyond.begin(), beyond.end(), p) != beyond.end()) {
			flag = Flag{p, addEvent(OFFSIDE, p->s, clock)};
			off_ = Off{beyondT, A(p->s), p, false};
		}
		beyond.clear();
		if (own != p->s) {
			N.turn++;
			lostT = since = time;
			lostSet = true;
			if (open && playing) { // won, and not many of them are behind the ball: now, before they are back
				const double bu = local(p->s, B.x, B.z).first;
				int back_ = 0;
				for (const Man *f : men[1 - p->s]) back_ += f->i && local(p->s, f->M.x, 0).first > bu + 3;
				brk[1 - p->s] = 0;
				brk[p->s] = bu < 70 && back_ <= (tactic[p->s].ball == 2 ? 8 : 6) ? time + (tactic[p->s].ball == 2 ? 7 : 5) : 0;
			}
		}
		own = p->s;
		const bool box = hands(p);
		const double e = dist(closest(men[1 - p->s], p->M.x, p->M.z), p->M.x, p->M.z);
		const bool bust = p->i && B.y > .88; // too high for a boot: with the chest
		if (bust) {
			p->M.breast();
			N.chest++;
			tell("chest", p);
		} else if (!p->ready && p->i)
			p->M.touch(B.x, B.y, B.z, .3, .08);
		p->ready = false;
		B.pre = 0;
		B.next = 0;
		B.p = p;
		B.to = nullptr;
		B.aim.reset();
		B.why = W_NONE;
		B.ax = B.az = 0;
		p->run.reset();
		p->job.reset();
		p->C.reset();
		p->busy = false;
		p->got = time;
		p->look = time + (rnd() < .3 ? 0 : e < 2.5 ? rn(.02, .1) : rn(.04, .26)); // now and then he plays it on at once
		busyShot = false;
		if (box) {
			B.st = HAND;
			B.vx = B.vz = B.vy = 0;
			return;
		}
		B.st = FEET;
		B.tt = .1;
		Ctl T = p->i ? dribble(p) : Ctl{p->M.yaw, 1, 0, false};
		{ // the first touch takes it where he wants to go: out of the way of his man, or into the free grass before him
			const double in = H(B.vx, B.vz), off_ = std::fabs(wrap(T.d - p->M.yaw)), push_ = (e < 2.5 ? 1.3 : 2.3) * (1 - .5 * cl(off_ / PI, 0, 1)) * (1 - .22 * p->touch) + .25 * p->trick, keep_ = cl(.10 + in * .003, 0, .16);
			B.vx = B.vx * keep_ + p->M.vx * .8 + std::sin(T.d) * push_;
			B.vz = B.vz * keep_ + p->M.vz * .8 + std::cos(T.d) * push_;
			B.vy = bust ? .9 : B.y > .5 ? -.4 : 0; // from the chest it hops up a little and falls before him
			if (bust) {
				B.vx = p->M.vx * .9 + std::sin(p->M.yaw) * .9;
				B.vz = p->M.vz * .9 + std::cos(p->M.yaw) * .9;
			}
		}
		T.v = std::min(T.v, 4.4);
		p->C = T;
	}

	// ================================================================ the rules: where the play stops
	void rules() {
		if (!playing || call || B.st == HAND) return;
		const double ax = std::fabs(B.x), az = std::fabs(B.z);
		if (flag && (B.p == flag->q || (flag->now && !busyShot))) {
			const Flag f = *flag;
			flag.reset();
			return stop(Call{C_OFFSIDE, 1 - f.e->s, f.now ? f.x : B.x, f.now ? f.z : B.z, f.q, nullptr, f.e});
		}
		if (az > W + .12 && ax < L + .1) {
			const Man *p = B.p ? B.p : B.by;
			return stop(Call{C_THROWIN, p ? 1 - p->s : 1 - own, cl(B.x, -51, 51), sgn(B.z)});
		}
		if (ax > L + .12 && !busyShot) {
			const double a = sgn(B.x);
			const int s = A(0) == a ? 0 : 1;
			const Man *p = B.p ? B.p : B.by;
			Event *c = open && p && p->s != s ? addEvent(CORNER, s, clock) : next(s, CORNER);
			if (p && p->s != s && c) return stop(Call{C_CORNER, s, 0, sgn(B.z ? B.z : 1), nullptr, nullptr, c});
			return stop(Call{C_GOALKICK, 1 - s});
		}
	}
	void stop(std::optional<Call> c) {
		call = c;
		laid = false;
		what = c ? 1 + int(c->k) : 0;
		if (c && c->k == C_THROWIN) tell("throw", nullptr, nullptr, 0, c->s);
		if (c && c->k == C_GOALKICK) tell("goalkick", nullptr, nullptr, 0, c->s);
		if (c && c->k == C_CORNER) tell("corner", nullptr, nullptr, 0, c->s);
		if (c && c->k == C_OFFSIDE) tell("offside", c->t);
		playing = false;
		for (int s = 0; s < 2; s++)
			for (Man *p : men[s]) {
				p->run.reset();
				p->busy = false;
				if (p->job && p->job->air) p->job.reset();
			}
		press = cover = nullptr;
		go_[0] = go_[1] = nullptr;
	}
	// the referee ends the half. Nobody plays on: the ball is left alone and rolls to a stop, and every man slows down and walks a few steps towards the middle
	void halt() {
		stop(std::nullopt);
		flag.reset();
		beyond.clear();
		busyShot = false;
		B.to = nullptr;
		B.aim.reset();
		B.net = 0;
		if (B.p) {
			B.vx = B.p->M.vx * .35;
			B.vz = B.p->M.vz * .35;
			B.vy = 0;
			B.st = FREE;
			B.p = nullptr;
		}
		const double v = H(B.vx, B.vz);
		if (v > 2) {
			B.vx *= 2 / v;
			B.vz *= 2 / v;
		}
		B.ax = B.az = 0;
		for (Man *p : G_all) {
			Mover &M = p->M;
			const double d0 = H(M.x, M.z), d = d0 ? d0 : 1, k = std::min(d, rn(4, 9)) / d;
			p->run.reset();
			p->mark = nullptr;
			p->C.reset();
			p->aim.reset();
			p->busy = false;
			M.arms = A_NONE;
			M.tch.reset();
			Job j;
			j.x = M.x * (1 - k);
			j.z = M.z * (1 - k);
			j.v = rn(.9, 1.35);
			j.face = std::atan2(-M.x, -M.z);
			p->job = j;
		}
	}
	void place(Man *p, double x, double z, double yaw = NAN) {
		Mover &M = p->M;
		M.act.reset();
		M.arms = A_NONE;
		M.armk = 0;
		M.knees = false;
		M.kneel = M.bust = M.busts = 0;
		M.x = M.sx = x;
		M.z = M.sz = z;
		M.yaw = M.syaw = M.gyaw = std::isnan(yaw) ? std::atan2(B.x - x, B.z - z) : yaw;
		M.vx = M.vz = M.ax = M.az = M.sw = 0;
		M.gx = M.gz = 0;
		std::fill(std::begin(M.or_), std::end(M.or_), 0.f);
		std::fill(std::begin(M.ov), std::end(M.ov), 0.f);
		std::fill(std::begin(M.oh), std::end(M.oh), 0.f);
		M.rate = 1;
		M.run = false;
		M.pitch = M.roll = M.twist = M.since = 0;
		M.real[0] = M.real[1] = M.rest_[0] = M.rest_[1] = 0;
		M.lastdt = -1;
		M.tch.reset();
		for (auto &l : M.lk) l = Mover::Lock{};
		M.start(K("m_idle_neutral_01").a + std::floor(rn(0, 200)), 0);
		p->job.reset();
		p->run.reset();
		p->C.reset();
		p->still = true;
		p->busy = false;
		p->out = 0;
		p->aim.reset();
	}
	// he is on his way to his place when the picture comes back
	void coming(Man *p, double x, double z, double most = 6) {
		Mover &M = p->M;
		double dx = M.x - x, dz = M.z - z, d = H(dx, dz);
		if (d < .5) {
			const double g = rn(-PI, PI);
			dx = std::sin(g);
			dz = std::cos(g);
			d = 1;
		}
		const double back = std::min({std::max(d, .8), rn(.6, most), most}), v = back > 3.6 ? rn(2.9, 3.9) : back > 1.5 ? rn(1.2, 1.9) : rn(.7, 1.2), ux = -dx / d, uz = -dz / d;
		place(p, cl(x - ux * back, -51.5, 51.5), cl(z - uz * back, -33.4, 33.4), std::atan2(ux, uz));
		p->still = false;
		M.vx = ux * v;
		M.vz = uz * v;
		M.want(M.vx, M.vz, M.yaw);
		if (v > 2.7) {
			M.run = true;
			M.rv = v;
			M.ph = rnd();
		} else {
			M.seek(true);
			std::fill(std::begin(M.or_), std::end(M.or_), 0.f);
			std::fill(std::begin(M.ov), std::end(M.ov), 0.f);
			std::fill(std::begin(M.oh), std::end(M.oh), 0.f);
		}
	}
	Go cut(std::function<void()> f) {
		lookAt.reset();
		fade = 1;
		co_yield .17;
		if (TK.size() > 1) TK.resize(1);
		change();
		f();
		snap = true;
		fade = 0;
		co_yield .05;
		co_return true;
	}
	// the bench: men come on and tactics change while nobody sees it
	void change() {
		if (dead) dead();
		for (auto &c : changes) {
			Man *p = P[c.s][c.slot];
			if (std::find(men[c.s].begin(), men[c.s].end(), p) != men[c.s].end()) c.dress(*p);
		}
		changes.clear();
	}
	// everybody at his post for a free ball at this place
	void post(int s, double x, double z, double far) {
		own = s;
		since = time;
		laid = true;
		B.x = bx = x;
		B.z = bz = z;
		B.y = R;
		B.vx = B.vz = B.vy = B.ax = B.az = 0;
		B.net = 0;
		B.p = nullptr;
		B.to = nullptr;
		B.lies = false;
		B.next = 0;
		B.st = DEAD;
		busyShot = false;
		for (int t = 0; t < 2; t++)
			for (Man *p : men[t]) {
				p->att = p->s == s;
				p->sees = 0;
				p->mark = nullptr;
				const auto [X, Z] = spot(p);
				const double e = H(X - x, Z - z), k = p->s != s && e < far + 1.6 ? (far + 1.6) / std::max(.5, e) : 1, px_ = cl(x + (X - x) * k + rn(-1, 1), -51.5, 51.5), pz = cl(z + (Z - z) * k + rn(-1, 1), -33, 33);
				double px = px_;
				if (p->s != s && H(px - x, pz - z) < far) px = cl(x + (X > x ? 1 : -1) * (x + (X > x ? far : -far) > 51.5 || x + (X > x ? far : -far) < -51.5 ? -far : far), -51.5, 51.5); // the touchline has pushed him back to the ball
				if (p->i)
					coming(p, px, pz);
				else
					place(p, px, pz);
			}
	}
	void live(Man *p) {
		B.p = p;
		B.st = FEET;
		B.tt = 0;
		own = p->s;
		playing = true;
		p->got = time;
		p->look = time;
		for (int s = 0; s < 2; s++)
			for (Man *q : men[s]) q->job.reset();
	}
	Man *taker(int s, double x, double z) {
		Man *b = closest(filter(men[s], [](Man *p) { return p->i && p->role != ST; }), x, z);
		return b ? b : near(s, x, z);
	}

	static constexpr double OUT = W + .45; // the thrower's body: both feet are behind the line then, the toes as well
	Go r_throwin(Call c) {
		N.throwin++;
		co_yield .55;
		const double z = c.z * (W + .25), x = c.x;
		auto P_ = std::make_shared<Man *>(nullptr);
		co_await cut([=, this] {
			post(c.s, x, z, 3.5);
			Man *p = *P_ = taker(c.s, x, z);
			place(p, x + rn(-.7, .7), z + c.z * 1.5, c.z > 0 ? PI : 0);
			p->fence = c.z * OUT;
			Job w;
			w.x = x;
			w.z = c.z * (OUT + .06);
			w.v = 1.3;
			w.face = c.z > 0 ? PI : 0;
			p->job = w;
			auto l = filter(men[c.s], [&](Man *q) { return q != p && q->i; });
			std::stable_sort(l.begin(), l.end(), [&](Man *u, Man *v) { return dist(u, x, z) < dist(v, x, z); });
			const double a = A(c.s), S[3][2] = {{x + a * 9, z - c.z * 3}, {x - a * 5, z - c.z * 9}, {x + a * 4, z - c.z * 13}};
			for (size_t i = 0; i < l.size() && i < 3; i++) coming(l[i], cl(S[i][0], -50, 50), S[i][1], 4);
			B.st = HAND;
			B.p = p;
			p->M.arms = A_HOLD;
		});
		Man *p = *P_;
		co_yield rn(.55, .8);
		p->M.arms = A_OVER;
		co_yield rn(.4, .7);
		Man *q = nullptr;
		double bk = -1e9;
		for (Man *m : men[c.s]) {
			if (m == p || !m->i || !(dist(m, x, z) < 19 && dist(m, x, z) > 3)) continue;
			const double k = std::min(6.0, dist(closest(men[1 - c.s], m->M.x, m->M.z), m->M.x, m->M.z)) - dist(m, x, z) * .12 + rn(0, 1);
			if (k > bk) {
				bk = k;
				q = m;
			}
		}
		if (!q) q = near(c.s, x, z, p);
		const double T = cl(dist(q, x, z) / 11, .55, 1.3);
		Job j;
		j.x = x;
		j.z = c.z * (OUT + .06);
		j.v = 1.2;
		j.face = std::atan2(q->M.x - p->M.x, q->M.z - p->M.z);
		p->job = j;
		co_yield .35;
		p->job->easy = true; // where he is now he stands
		p->job->x = p->M.x;
		p->job->z = p->M.z;
		for (int k = 0; k < 16 && (std::max(p->M.foot[1], p->M.foot[4]) > .16 || H(p->M.vx, p->M.vz) > .15); k++) co_yield .05; // both feet on the ground, then he throws
		p->M.arms = A_THROW;
		co_yield .1;
		const double X = q->M.x + q->M.vx * T * .7, Z = cl(q->M.z + q->M.vz * T * .7, -32, 32);
		off(p);
		lob(X, .4, Z, T, 0);
		B.to = q;
		B.aim = std::pair{X, Z};
		B.why = W_THROW;
		playing = true;
		p->look = 0;
		co_yield .3;
		p->M.arms = A_NONE;
		p->fence = 0;
		p->job.reset();
		co_return true;
	}
	Go r_goalkick(Call c) {
		N.goalkick++;
		co_yield .9;
		auto K_ = std::make_shared<Man *>(nullptr);
		co_await cut([=, this] {
			const double a = A(c.s);
			post(c.s, -a * 47, rn(-6, 6), 16);
			Man *k = *K_ = keeper(c.s);
			place(k, B.x - a * rn(3.6, 4.4), B.z + (k->left ? 1 : -1) * a * -rn(1.5, 2.1));
		});
		Man *k = *K_;
		co_yield rn(.7, 1.1);
		B.p = k;
		B.st = FEET;
		B.lies = true;
		own = k->s;
		std::optional<Pass> x;
		for (const Pass &y : passes(k))
			if (y.ok > .85 && !y.high && y.q->role != ST) {
				x = y;
				break;
			}
		const bool near_ = x && rnd() < .5;
		double X, Z;
		if (near_) {
			X = x->X;
			Z = x->Z;
		} else
			std::tie(X, Z) = world(c.s, rn(56, 68), rn(-16, 16));
		co_await runup(k, X, Z, near_ ? 2.6 : 3.7, near_ ? .6 : 1, [=, this] {
			playing = true;
			for (int s = 0; s < 2; s++)
				for (Man *q : men[s]) q->job.reset();
			if (near_) {
				N.pass++;
				send(X, Z, x->v);
				B.to = x->q;
				B.aim = std::pair{X, Z};
				B.why = W_PASS;
				passS = c.s;
				x->q->from = k;
			} else {
				const double T = rn(2.5, 2.9);
				lob(X, 2.0, Z, T, 0);
				B.why = W_LONG;
				run(duel(X, Z, T, nullptr, nullptr));
			}
		});
		if (!playing) live(k);
		co_return true;
	}
	Go r_foul(Call c) {
		Man *t = c.t;
		Event *e = c.e;
		const int s = c.s;
		if (!t) co_return false;
		if (e) {
			view = V_NEAR;
			star = t;
			co_yield .7;
			Job j;
			j.x = t->M.x + t->M.vx * .35;
			j.z = t->M.z + t->M.vz * .35;
			j.v = 2;
			j.easy = true;
			t->job = j;
			t->M.arms = A_OUT; // "what have I done?", for a moment
			const double asks = time + 1.15;
			Man *r = ref;
			const double side = r->M.x > t->M.x ? 1 : -1; // he ends beside him, so that both faces can be seen
			struct Way {
				double off = 2.7, x, z; // he runs until three steps from him and walks the rest
			};
			auto w = std::make_shared<Way>();
			w->x = t->M.x + side * w->off;
			w->z = t->M.z - .2;
			if (H(r->M.x - w->x, r->M.z - w->z) > 9) {
				r->M.x = r->M.sx = w->x + (w->x > t->M.x ? 6 : -6);
				r->M.z = r->M.sz = w->z - 3;
			}
			Job k;
			k.x = w->x;
			k.z = w->z;
			k.v = 5;
			r->job = k;
			co_yield until([=] {
				if (time > asks) t->M.arms = A_NONE;
				const bool n = H(r->M.x - w->x, r->M.z - w->z) < (w->off > 2 ? .8 : .35);
				if (n && w->off > 2) {
					w->off = 1.4;
					r->job->v = 1.7;
				} else if (n)
					return true;
				r->job->x = w->x = t->M.x + side * w->off;
				r->job->z = w->z = t->M.z - .2;
				return false;
			}, 3.6);
			r->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &t->M, 0, 1.62, false}; // in each other's face
			t->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &r->M, 0, 1.68, false};
			t->M.arms = A_NONE;
			r->M.arms = A_CARD;
			cardup = e->k;
			t->booked = true;
			note(e, t);
			j.x = t->M.x;
			j.z = t->M.z;
			j.v = 1;
			j.face = std::atan2(r->M.x - t->M.x, r->M.z - t->M.z);
			t->job = j;
			k.x = w->x;
			k.z = w->z;
			k.v = 1;
			k.face = std::atan2(t->M.x - r->M.x, t->M.z - r->M.z);
			k.easy = true;
			r->job = k;
			co_yield 1.9;
		} else
			co_yield c.set ? .9 : 1.1;
		if (c.set) co_return co_await (c.set->how == 1 ? penalty(c) : direct(c));
		co_await restart(c, e, t);
		co_yield rn(.6, 1.0);
		co_await freekick(starter[0]);
		co_return true;
	}
	// the free kick is played to somebody, short or long
	Go freekick(Man *q) {
		B.p = q;
		B.st = FEET;
		B.lies = true;
		own = q->s;
		const auto O = passes(q);
		const Pass *x = nullptr;
		for (const Pass &y : O)
			if (y.ok > .6) {
				x = &y;
				break;
			}
		if (!x && !O.empty()) x = &O[0];
		if (!x) {
			live(q);
			co_return false;
		}
		const Pass y = *x;
		const bool far = y.high || y.v > 15;
		co_await runup(q, y.X, y.Z, far ? 3.4 : 2.4, far ? 1 : .6, [=, this] {
			playing = true;
			for (int s = 0; s < 2; s++)
				for (Man *m : men[s]) m->job.reset();
			if (y.high)
				lob(y.X, .55, y.Z, y.t, rn(-1, 1));
			else
				send(y.X, y.Z, y.v);
			B.to = y.q;
			B.aim = std::pair{y.X, y.Z};
			B.why = W_PASS;
			y.q->from = q;
			N.pass++;
			passS = q->s;
		});
		if (!playing) live(q);
		co_return true;
	}
	// the referee puts his cards away, and who has seen a red one goes
	void settled(Event *e, Man *t) {
		ref->M.arms = A_NONE;
		lookBall(ref);
		if (t) lookBall(t);
		cardup = 0;
		ref->job.reset();
		view = V_TV;
		if (e && e->k == RED) sendOff(t);
	}

	// ================================================================ penalties and free kicks at the goal
	Man *kicker(const Event *e, int s) const {
		Man *b = nullptr;
		for (Man *p : men[s]) {
			if (!p->i) continue;
			if (e->who >= 0 && p->id == e->who) return p;
			if (!b || p->shoot * 2 + p->pass + (p->role == ST ? .3 : 0) > b->shoot * 2 + b->pass + (b->role == ST ? .3 : 0)) b = p;
		}
		return b;
	}
	static void stay(Man *p, double x, double z, double face) {
		Job j;
		j.x = x;
		j.z = z;
		j.v = .7;
		j.face = face;
		p->job = j;
	}
	void release() { // the ball is in play again: everybody thinks for himself
		playing = true;
		for (int s = 0; s < 2; s++)
			for (Man *q : men[s]) {
				q->job.reset();
				q->set = false;
				if (q->M.arms == A_WALL) q->M.arms = A_NONE;
			}
		ref->M.arms = A_NONE;
		ref->job.reset();
	}
	// how a penalty ends, and what the keeper does about it: he has to make up his mind before the ball is hit
	struct Spot {
		Man *tk = nullptr, *k = nullptr;
		Target T;
		double t = .45, go = 0; // how long the ball flies; when he goes, seconds after the boot has hit it
		bool stays = false;
	};
	void aimSpot(Spot &S, Event *e, double v) {
		Target &T = S.T;
		settle(e);
		const int s = e->s;
		const double a = A(s), gx = a * L;
		const auto known = S.k ? saves(S.k) : std::vector<Saving>();
		if (e->k == SAVE && S.k) {
			double sum = 0;
			T = Target{};
			T.res = SAVE;
			T.a = a;
			for (const Saving &q : known) {
				const double way = (gx - B.x) * a, here = (q.x - B.x) * a;
				if (here < 1 || here > way + .2 || std::fabs(B.z + (q.z - B.z) * (way / here)) > 3.4 || q.y > 2.25) continue;
				const double w = q.e->T ? .12 : std::fabs(q.e->v) > 2.1 ? 1 : std::fabs(q.e->v) > 1.2 ? .7 : .2;
				sum += w;
				if (rnd() * sum < w) T.s = q;
			}
			T.x = T.s.x;
			T.y = T.s.y;
			T.z = T.s.z;
			T.g = T.z < S.k->M.z ? -1 : 1;
			S.t = H(T.x - B.x, T.z - B.z) / v;
			S.go = S.t - T.s.t;
			return;
		}
		if (e->k == GOAL) {
			T = Target{};
			T.res = GOAL;
			T.a = a;
			T.g = rnd() < .5 ? 1 : -1;
			const bool middle = rnd() < .1;
			T.z = middle ? rn(-.5, .5) : T.g * rn(2.2, 3.25);
			T.y = middle ? rn(.5, 1.7) : rnd() < .62 ? rn(.16, .6) : rn(.9, 2.05);
			T.x = gx + a * .1;
		} else {
			T = Target{};
			T.res = WIDE;
			T.a = a;
			T.g = rnd() < .5 ? 1 : -1;
			const double q = rnd();
			T.post = q < .4;
			if (T.post) {
				T.z = T.g * 3.7;
				T.y = rn(.3, 2.1);
			} else if (q < .75) {
				T.z = T.g * rn(.5, 3.2);
				T.y = rn(2.95, 4.4);
			} else {
				T.z = T.g * rn(4.1, 5.2);
				T.y = rn(.3, 1.6);
			}
			T.x = gx + (T.post ? 0 : a * .4);
		}
		S.t = H(T.x - B.x, T.z - B.z) / v;
		if (!S.k) return;
		const double q = rnd();
		S.stays = std::fabs(T.z) > 1 && q > .93; // he stands and hopes
		if (S.stays) return;
		const bool right = std::fabs(T.z) > 1 && q < .5;
		if (std::fabs(T.z) < 1) { // down the middle: he has gone to a corner
			const Saving *b = nullptr;
			for (const Saving &x : known)
				if (!x.e->T && std::fabs(x.e->v) > 2.1 && (x.z - S.k->M.z) * T.g > 0 && (!b || rnd() < .4)) b = &x;
			if (b) T.s = *b;
			S.go = S.t - T.s.t + rn(-.08, .04);
			return;
		}
		tries(T, S.k, right, v);
		S.go = S.t * T.at - T.s.t + (right ? std::max(T.late, .1) : rn(-.12, .05));
	}
	// the men who only watch: along the edge of the box, two sides mixed, nobody nearer than nine metres
	void along(double a, const std::vector<Man *> &us, const std::vector<Man *> &them) {
		std::vector<Man *> q;
		for (size_t i = 0; i < std::max(us.size(), them.size()); i++) {
			if (i < them.size()) q.push_back(them[i]);
			if (i < us.size()) q.push_back(us[i]);
		}
		const double yaw = (a * PI) / 2;
		for (size_t i = 0; i < q.size(); i++) {
			const double sd = i % 2 ? 1 : -1, row = double(i / 2), z = sd * (8.4 + row * 1.75 + rn(-.3, .3)), x = a * (35.6 - rn(0, .9) - (row > 5 ? 3 : 0));
			place(q[i], x, cl(z, -26, 26), yaw + rn(-.2, .2));
			stay(q[i], q[i]->M.x, q[i]->M.z, NAN);
		}
	}
	// up to the ball, and what comes of it
	Go spotkick(std::shared_ptr<Spot> S, Event *e) {
		Man *tk = S->tk, *k = S->k;
		const double v = rn(22, 27) + 1.5 * tk->shoot;
		aimSpot(*S, e, v);
		tk->from = nullptr;
		tk->job.reset();
		B.p = tk;
		own = tk->s;
		const Target T = S->T;
		tell("runup", tk, k, e->how);
		co_await runup(tk, T.x, T.z, rn(3.4, 4.2), 1, [=, this] {
			if (taking < 0) release();
			N.shot++;
			shotT = time;
			busyShot = true;
			shot_ = {B.x, B.z, T.a, time};
			lob(T.x, T.y, T.z, S->t, 0);
			B.why = W_SHOT;
			if (T.res == SAVE) {
				B.endT = time + S->t;
				B.end[0] = T.x;
				B.end[1] = T.y;
				B.end[2] = T.z;
			}
			run(flight(S->t, tk, e, T, k));
			if (S->T.post) run(woodwork(S->t, T));
		}, [=, this](double soon) {
			if (k && !S->stays && T.s.e) run(dive(k, T.s, soon + S->go, T.res == SAVE ? std::optional(std::pair{T.x, T.z}) : std::nullopt));
		});
		if (!playing && taking < 0) live(tk);
		co_return true;
	}
	// off the post, back into play or away
	Go woodwork(double t, Target T) {
		co_yield t;
		B.x = T.x - T.a * .2;
		B.vx = -T.a * rn(5, 9);
		B.vz = (rnd() < .5 ? -1 : 1) * rn(1, 5);
		B.vy = rn(0, 2);
		B.ax = B.az = B.dip = 0;
		B.byT = time;
		stale = true;
		sound("post");
		co_return true;
	}
	// eleven metres, one after the other, all at the same goal. The two teams wait on the halfway line. Whoever plays the match says who comes next
	Go shootout() {
		noMore = false;
		while (true) {
			co_yield std::function<bool()>([this] { return noMore || nextKick(); });
			Event *e = nextKick();
			if (!e) break;
			auto S = std::make_shared<Spot>();
			const int s = e->s;
			co_await cut([=, this] {
				taking = s;
				B.x = 41.5;
				post(s, 41.5, 0, 9.5);
				Man *tk = S->tk = kicker(e, s), *k = S->k = keeper(1 - s);
				const double sd = tk->left ? 1 : -1;
				for (int t = 0; t < 2; t++) {
					int n = 0;
					for (Man *q : men[t]) {
						if (q == tk || q == k) continue;
						if (!q->i) { // the other keeper waits beside the box
							place(q, 47.5, -23, -PI / 2);
							stay(q, 47.5, -23, -PI * .35);
							continue;
						}
						const double z = (t ? 1 : -1) * (2.6 + n * .92), x = rn(-.08, .08); // side by side
						place(q, x, z, PI / 2);
						stay(q, x, z, PI / 2);
						q->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &tk->M, 0, 1.4, false};
						n++;
					}
				}
				tell("spot", tk, k, 3);
				place(tk, rn(37.2, 37.8), sd * -rn(1.6, 2.2));
				stay(tk, tk->M.x, tk->M.z, NAN);
				if (k) {
					place(k, 52.25, 0, -PI / 2);
					k->set = true;
					stay(k, k->M.x, 0, -PI / 2);
				}
				place(ref, 44.6, sd * 9.5);
				stay(ref, ref->M.x, ref->M.z, NAN);
				star = tk;
				view = V_FACE;
			});
			co_yield 1.5;
			view = V_SPOT;
			snap = true;
			co_yield rn(.8, 1.2);
			sound("whistle");
			co_yield rn(.5, .9);
			co_await spotkick(S, e);
			co_yield until([e] { return e->done; }, 2.0);
			note(e, S->tk);
			playing = false;
			Man *glad = e->k == GOAL ? S->tk : e->k == SAVE ? S->k : nullptr;
			co_yield .8;
			if (glad) {
				run(joy(glad));
				star = glad;
				view = V_FACE;
				snap = true;
			}
			co_yield 1.7;
			out.push_back({"kicked", "", s, e});
		}
		taking = -1;
		co_return true;
	}
	Event *nextKick() {
		for (auto &e : ev)
			if (!e->done && e->how == 3) return e.get();
		return nullptr;
	}
	Go penalty(Call c) {
		Event *e = c.set;
		const int s = c.s;
		const double a = A(s);
		cap("Penalty", s);
		ref->M.arms = A_SPOT;
		stay(ref, ref->M.x, ref->M.z, std::atan2(a * 41.5 - ref->M.x, -ref->M.z));
		co_yield 1.3;
		auto S = std::make_shared<Spot>();
		co_await cut([=, this] {
			settled(c.e, c.t);
			post(s, a * 41.5, 0, 9.5);
			Man *tk = S->tk = kicker(e, s), *k = S->k = keeper(1 - s);
			tell("spot", tk, k);
			const double sd = tk->left ? 1 : -1; // he comes from the side of his other foot
			place(tk, a * rn(37.2, 37.8), a * sd * -rn(1.6, 2.2));
			stay(tk, tk->M.x, tk->M.z, NAN);
			if (k) {
				place(k, a * 52.42, 0, (-a * PI) / 2);
				k->set = true;
				stay(k, k->M.x, 0, (-a * PI) / 2);
			}
			auto us = filter(men[s], [&](Man *p) { return p->i && p != tk && p->role != CB; }), them = filter(men[1 - s], [](Man *p) { return p->i && p->role != ST; });
			along(a, us, them);
			place(ref, a * 44.6, a * sd * 9.5);
			stay(ref, ref->M.x, ref->M.z, NAN);
			star = tk;
			view = V_FACE;
		});
		co_yield 1.5;
		view = V_SPOT;
		snap = true;
		co_yield rn(.9, 1.3);
		sound("whistle");
		co_yield rn(.5, .9);
		co_await spotkick(S, e);
		co_yield .9;
		if (!call) view = V_TV;
		co_return true;
	}
	// a free kick at the goal: over the wall, round it or into it
	Go direct(Call c) {
		Event *e = c.set;
		const int s = c.s;
		const double a = A(s), far_ = cl(L - c.x * a, 17.4, 29), X = a * (L - far_), Z = cl(c.z, -18, 18), near_ = Z ? sgn(Z) : 1;
		auto S = std::make_shared<Spot>();
		auto wall = std::make_shared<std::vector<Man *>>();
		co_yield .3;
		co_await cut([=, this] {
			settled(c.e, c.t);
			post(s, X, Z, 9.5);
			Man *tk = S->tk = kicker(e, s), *k = S->k = keeper(1 - s);
			tell("free", tk, k, far_);
			const double D = H(a * L - X, near_ * 3.66 - Z), dx = (a * L - X) / D, dz = (near_ * 3.66 - Z) / D, yaw = std::atan2(dx, dz), sd = tk->left ? 1 : -1;
			const double gy = std::atan2(a * L - X, -Z); // to the middle of the goal
			place(tk, X - std::sin(gy + sd * .42) * rn(3.3, 4), Z - std::cos(gy + sd * .42) * rn(3.3, 4));
			stay(tk, tk->M.x, tk->M.z, NAN);
			// the wall: from just outside the near post inwards
			const int n = (far_ < 20.5 ? 5 : far_ < 23.5 ? 4 : far_ < 26.5 ? 3 : 2) - (std::fabs(Z) > 13);
			auto them = filter(men[1 - s], [](Man *p) { return p->i != 0; });
			std::stable_sort(them.begin(), them.end(), [](Man *p, Man *q) { return (p->role == CB) < (q->role == CB); });
			const double px = dz * -near_ * a, pz = -dx * -near_ * a, in = (px * 0 + pz * -near_) > 0 ? 1 : -1; // along the wall, towards the middle of the goal
			for (int i = 0; i < n && i < int(them.size()); i++) {
				Man *p = them[i];
				const double o = (-.35 + i * .53) * in;
				place(p, X + dx * 9.2 + px * o, Z + dz * 9.2 + pz * o, wrap(yaw + PI));
				stay(p, p->M.x, p->M.z, wrap(yaw + PI));
				p->M.arms = A_WALL;
				wall->push_back(p);
			}
			them.erase(them.begin(), them.begin() + std::min(size_t(n), them.size()));
			if (k) {
				place(k, a * 51.8, -near_ * rn(.7, 1.2));
				k->set = true;
				stay(k, k->M.x, k->M.z, NAN);
			}
			// the others at the edge of the box, each with somebody beside him
			auto us = filter(men[s], [&](Man *p) { return p->i && p != tk && p->role != CB && p->role != DM && p->role != HM; });
			const double lx = std::max(far_ - 9.2, 11.5);
			for (size_t i = 0; i < us.size(); i++) {
				const double z = -near_ * (1.5 + double(i) * 3.4) + rn(-.6, .6), x = a * (L - lx - rn(.2, 1.4));
				place(us[i], x, z);
				stay(us[i], x, z, NAN);
				if (i < them.size()) {
					place(them[i], x + a * rn(.7, 1.1), z + rn(-.6, .6));
					stay(them[i], them[i]->M.x, them[i]->M.z, NAN);
				}
			}
			place(ref, X - a * 3, Z - near_ * 8);
			stay(ref, ref->M.x, ref->M.z, NAN);
			star = tk;
			view = V_SPOT;
		});
		co_yield rn(1.5, 2.0);
		sound("whistle");
		co_yield rn(.5, .8);
		// how it ends
		Man *tk = S->tk, *k = S->k;
		Target &T = S->T;
		const double D9 = 9.2;
		bool block = false;
		double dip = 5, bend = 0;
		tk->from = nullptr;
		tk->job.reset();
		settle(e);
		if (e->k == SAVE) {
			aimSpot(*S, e, 22);
		} else {
			T.res = e->k;
			T.a = a;
			T.g = rnd() < .62 ? near_ : -near_;
			T.x = a * (L + .1);
			if (e->k == GOAL) {
				T.z = T.g * rn(2.3, 3.3);
				T.y = T.g == near_ ? rn(1.2, 2.15) : rn(.3, 2.1);
			} else {
				block = !wall->empty() && rnd() < .4;
				const bool over = rnd() < .55;
				T.z = over ? T.g * rn(.4, 3.4) : T.g * rn(4.2, 5.6);
				T.y = over ? rn(2.9, 4.2) : rn(.6, 2.3);
				S->T.post = !block && rnd() < .2;
				if (S->T.post) {
					T.z = T.g * 3.7;
					T.y = rn(.8, 2.2);
					T.x = a * L;
				}
			}
		}
		{ // high enough over the wall, whatever that costs in speed
			const double D = H(T.x - X, T.z - Z), u = cl(D9 / D, .2, .8), over = wall->size() ? rn(2.42, 2.62) : 1.2, q = (over - R - (T.y - R) * u) / ((4.9 + dip / 2) * u * (1 - u));
			S->t = std::max(D / 25, std::sqrt(std::max(.25, q)));
			bend = (T.g == near_ ? 1 : -1) * a * near_ * rn(2, 5);
			if (e->k == SAVE)
				S->go = S->t - T.s.t;
			else if (k) {
				tries(T, k, true, D / S->t);
				S->go = S->t * T.at - T.s.t + T.late;
				S->stays = rnd() < .12;
			}
		}
		B.p = tk;
		own = s;
		const Target G = T;
		const bool block_ = block;
		const double bend_ = bend, dip_ = dip;
		co_await runup(tk, T.x, T.z, rn(3.2, 3.9), 1, [=, this] {
			Man *f = block_ ? (*wall)[size_t(pick(int(wall->size())))] : nullptr;
			release();
			for (Man *p : *wall) run(leap(p, f == p));
			N.shot++;
			shotT = time;
			busyShot = true;
			shot_ = {B.x, B.z, a, time};
			B.why = W_SHOT;
			if (f) {
				const double t = H(f->M.x - B.x, f->M.z - B.z) / 24;
				lob(f->M.x, rn(1.0, 1.7), f->M.z, t, 0);
				run(bounce(t, tk, e, f));
				return;
			}
			lob(G.x, G.y, G.z, S->t, bend_, dip_);
			if (G.res == SAVE) {
				B.endT = time + S->t;
				B.end[0] = G.x;
				B.end[1] = G.y;
				B.end[2] = G.z;
			}
			run(flight(S->t, tk, e, G, k));
			if (S->T.post) run(woodwork(S->t, G));
		}, [=, this](double soon) {
			if (k && !S->stays && !block_ && G.s.e) run(dive(k, G.s, soon + S->go, G.res == SAVE ? std::optional(std::pair{G.x, G.z}) : std::nullopt));
		});
		if (!playing) live(tk);
		co_yield 1.5;
		if (!call) view = V_TV;
		co_return true;
	}
	// a man in the wall jumps as the ball is hit
	Go leap(Man *p, bool low) {
		co_yield rn(0, .07);
		if (low || !DB.hop || p->M.act || rnd() < .1) co_return false;
		Play o;
		o.wt = .3;
		p->M.play(*DB.hop, o);
		co_return true;
	}
	// a free ball where the whistle went
	Go restart(Call c, Event *e, Man *t) {
		const double x = cl(c.x, -47, 47), z = c.k == C_FOUL ? cl(c.z, -32, 32) : cl(c.z, -31, 31);
		co_return co_await cut([=, this] {
			if (c.k == C_FOUL) settled(e, t);
			post(c.s, x, z, 9.2);
			Man *q = starter[0] = taker(c.s, x, z);
			place(q, x - A(c.s) * rn(2.2, 3.2), z + rn(-1.2, 1.2));
		});
	}
	Go r_offside(Call c) {
		sound("whistle");
		note(c.e, c.t);
		c.t->C = Ctl{c.t->M.yaw, 1, 0, false};
		B.p = c.t;
		co_yield 1.2;
		if (wantReplay && off_.q == c.t && time - off_.t < 8) { // on the screens: where he stood when the ball was played
			rp = off_.on = true;
			co_yield std::function<bool()>([this] { return !rp; });
			off_.on = false;
		}
		co_await restart(c, nullptr, nullptr);
		co_yield rn(.6, 1.0);
		co_await freekick(starter[0]);
		co_return true;
	}
	// the picture shows the box, not the flag, when he starts his run
	Go box_(double a, double f) {
		co_yield .45;
		view = V_TV;
		lookAt = std::pair{a * 46, f * 11};
		co_return true;
	}
	Go cornerFree(double T) {
		co_yield T - .7;
		for (int s = 0; s < 2; s++)
			for (Man *p : men[s])
				if (p->job && !p->job->air) p->job.reset();
		co_yield .8;
		lookAt.reset();
		co_return true;
	}
	Go r_corner(Call c) {
		const int s = c.s;
		const double a = A(s), f = c.z;
		Event *e = c.e;
		co_yield .6;
		struct Set {
			Man *tk = nullptr, *mate = nullptr;
			double Z[2] = {0, 0};
		};
		auto S_ = std::make_shared<Set>();
		const bool shorts = open && tactic[s].shorts && rnd() < .85;
		co_await cut([=, this] {
			post(s, a * 52.1, f * 33.6, 9.2);
			Man *tk = closest(filter(men[s], [](Man *p) { return p->role == CM || p->role == AM || p->role == HM || p->role == WG || p->role == WM; }), a * 40, f * 30);
			for (Man *p : men[s])
				if (p->i && cornerMan[s][a * f > 0] >= 0 && p->id == cornerMan[s][a * f > 0]) tk = p;
			if (!tk) tk = near(s, a * 40, f * 30);
			S_->tk = tk;
			tell("cornerman", tk);
			place(tk, a * rn(53.6, 54.6), f * rn(36.4, 37.2));
			static const double S[5][2] = {{46.8, 1}, {45, -3.2}, {43, 2.8}, {41.5, -1}, {47.5, -4.6}}, E[4][2] = {{50.8, 3.2}, {44.5, .2}, {39, 5}, {38, -4}};
			auto up = filter(men[s], [&](Man *p) { return p != tk && p->i && p->role != FB && p->role != HM && p->role != DM && p->role != WB; });
			if (shorts) { // one comes close: he gets it to his feet
				S_->mate = closest(filter(men[s], [&](Man *p) { return p != tk && p->i && p->role != CB && p->role != ST; }), a * 43, f * 27);
				if (S_->mate) {
					up = filter(up, [&](Man *p) { return p != S_->mate; });
					place(S_->mate, a * rn(43.5, 45.5), f * rn(25.5, 27.5));
				}
			}
			if (up.size() > 5) up.erase(up.begin(), up.end() - 5);
			for (size_t i = 0; i < up.size(); i++) place(up[i], a * S[i][0], S[i][1] * f);
			const auto D = filter(men[1 - s], [](Man *p) { return p->i && p->role != ST; });
			for (size_t i = 0; i < D.size(); i++) {
				double q0, q1;
				if (i < 5) {
					q0 = S[i][0] + 1.1;
					q1 = S[i][1] + rn(-.5, .5);
				} else {
					q0 = E[(i - 5) % 4][0];
					q1 = E[(i - 5) % 4][1];
				}
				place(D[i], a * q0, q1 * f);
			}
			if (Man *k = keeper(1 - s)) place(k, a * 51.4, f * .6);
			S_->Z[0] = a * rn(44.5, 47);
			S_->Z[1] = f * rn(-3, 2);
			view = V_CORNER;
			star = tk;
			for (int t = 0; t < 2; t++)
				for (Man *p : men[t])
					if (p != tk) {
						Job j;
						j.x = p->M.x + rn(-.8, .8);
						j.z = p->M.z + rn(-.8, .8);
						j.v = 1.4;
						p->job = j;
					}
		});
		note(e, S_->tk);
		co_yield 1.1;
		Man *tk = S_->tk;
		Event *end = open ? nullptr : ending(s, .15, 9);
		if (Man *m = S_->mate) {
			N.shortc++;
			m->job.reset();
			own = s;
			const double T1 = .8;
			run(box_(a, f)); // the picture goes back to the stand
			co_await runup(tk, m->M.x, m->M.z, 2.2, .5, [=, this] {
				playing = true;
				B.vx = (m->M.x - B.x) / T1;
				B.vz = (m->M.z - B.z) / T1;
				B.vy = .4;
				B.to = m;
				B.aim = std::pair{m->M.x, m->M.z};
				B.why = W_PASS;
				run(cornerFree(T1));
			});
			co_return true;
		}
		if (open) {
			const auto up = filter(men[s], [&](Man *p) { return p->i && p != tk && p->M.x * a > 37 && std::fabs(p->M.z) < 12; });
			double x = S_->Z[0], z = S_->Z[1];
			if (meant(s, up, a, x, z, .3 * (1 - .4 * tk->cross))) {
				S_->Z[0] = x;
				S_->Z[1] = z;
			}
		}
		const double X = S_->Z[0], Z = S_->Z[1];
		Man *h = closest(filter(men[s], [&](Man *p) { return p->i && p != tk; }), X, Z), *def = closest(filter(men[1 - s], [](Man *p) { return p->i != 0; }), X, Z);
		const double T = cl(H(X - B.x, Z - B.z) / 18, 1.3, 1.9);
		const bool his = open && rises(h, def, X, Z, T);
		for (Man *p : men[s])
			if (p != tk && p->job) {
				Job j;
				j.x = p->job->x + a * rn(.5, 2);
				j.z = p->job->z + rn(-1.5, 1.5);
				j.v = 4.5;
				p->job = j;
			}
		own = s;
		run(box_(a, f));
		co_await runup(tk, X, Z, 3.3, 1, [=, this] {
			playing = true;
			lob(X, 2.02, Z, T, -f * a * rn(1, 4));
			B.why = W_CROSS;
			run(cornerFree(T));
			run(duel(X, Z, T, end || his ? h : def, [=, this](Man *w) {
				if (end || w->s == s) {
					tell("header", w);
					skill(w, Man::K_AIR);
					w->from = tk;
					return aimed(w, end ? end : fate(s, w, chance(X, Z, a), true), rn(13, 17), nullptr);
				}
				const auto [u, v] = local(w->s, X, Z);
				const double u1 = u + rn(14, 26), v1 = v + rn(-14, 14);
				const auto [x, z] = world(w->s, u1, v1);
				lob(x, .3, cl(z, -31, 31), rn(1.2, 1.7), 0);
				B.why = W_CLEAR;
			}));
		});
		co_return true;
	}
	Go r_goal(Call c) {
		Man *help = c.p->from && c.p->from->s == c.s && c.p->from != c.p ? c.p->from : nullptr;
		note(c.e, c.p, help);
		sound("goal");
		hero[c.s] = c.p;
		co_yield .55;
		co_await party(c.p, c.s);
		if (wantReplay) {
			rp = true;
			out.push_back({"replay", "", c.s, c.e});
			co_yield std::function<bool()>([this] { return !rp; });
		}
		const int s = 1 - c.s;
		co_await cut([this, s] { kickoff(s); });
		co_await begin(s);
		co_return true;
	}
	void sendOff(Man *t) {
		// a red card: he leaves, and the holding midfielder or the second striker covers the gap
		const int s = t->s;
		t->off = true;
		homeAgain(s);
		t->job.reset();
		t->run.reset();
		t->mark = nullptr;
		t->C.reset();
		place(t, 0, -43);
		men[s] = filter(men[s], [&](Man *q) { return q != t; });
		auto fwd = [](Role r) { return r == S2 || r == AM || r == CM || r == ST; };
		Man *h = nullptr;
		if (!fwd(t->role))
			for (Man *q : men[s])
				if (fwd(q->role)) {
					h = q;
					break;
				}
		if (h) {
			h->role = t->role;
			h->side = t->side;
			h->ou = t->ou;
			h->ov = t->ov;
		}
		if (t->i == 0)
			for (Man *q : men[s])
				if (q->i) {
					q->i = 0;
					q->role = GK;
					break;
				}
	}

	// ---- goal! He runs to the corner, the others after him
	Go sulk(Man *q) {
		co_yield rn(.8, 1.6);
		if (!q->M.act) {
			Play o;
			o.still = true;
			q->M.play(K("m_idle_angry_01"), o);
		}
		co_return true;
	}
	Go join(Man *q, Man *p) {
		co_yield until([=] { return dist(q, q->job ? q->job->x : q->M.x, q->job ? q->job->z : q->M.z) < .7; }, 2.4);
		q->M.arms = A_NONE;
		Job j;
		j.x = q->M.x + q->M.vx * .2;
		j.z = q->M.z + q->M.vz * .2;
		j.v = 1.5;
		j.face = std::atan2(p->M.x - q->M.x, p->M.z - q->M.z);
		q->job = j;
		co_yield until([=] { return H(q->M.vx, q->M.vz) < .9; }, .9);
		if (!q->M.act) {
			static const char *C[3] = {"m_cheer_03", "m_cheer_04", "m_claphands_01"};
			Play o;
			o.still = true;
			q->M.play(K(C[pick(3)]), o);
		}
		co_return true;
	}
	// ---- nobody is happy like the man beside him. Every scorer has his own way and mostly keeps to it
	enum Joy : int { SLIDES, FLIES, LISTENS, BADGE, FOLDS, LOUDER, LEAPS, SKY, CHEERS, JOYS };
	int joyful[2] = {-1, -1}; // how each side was happy the last time
	int way(const Man *p) {
		if (glee >= 0) return glee % JOYS;
		uint32_t h = uint32_t(p->id * 2654435761u);
		h ^= h >> 15;
		int k = int(h % JOYS);
		if (rnd() > .62 || (k == joyful[p->s] && hero[p->s] != p)) k = pick(JOYS);
		if (k == joyful[p->s] && rnd() < .8) k = (k + 1 + pick(JOYS - 1)) % JOYS;
		return joyful[p->s] = k;
	}
	// it is his moment: they come up behind him and wait a few steps away
	Go follow(std::vector<Man *> F, Man *p, double g) {
		const double sx = std::sin(g), sz = std::cos(g);
		while (view == V_PARTY || view == V_TV) {
			for (size_t i = 0; i < F.size(); i++) {
				Man *q = F[i];
				const double back = 3.6 + double(i) * .55, aside = (i % 2 ? 1 : -1) * (.9 + double(i) * .35);
				Job j;
				j.x = p->M.x - sx * back + sz * aside;
				j.z = p->M.z - sz * back - sx * aside;
				const double d = dist(q, j.x, j.z), near_ = dist(q, p->M.x, p->M.z);
				j.v = d < .8 || near_ < back - .4 ? 0 : cl(d * 1.5, 0, 5.9);
				j.fast = true;
				if (j.v < 1) j.face = std::atan2(p->M.x - q->M.x, p->M.z - q->M.z);
				q->job = j;
			}
			co_yield .1;
		}
		co_return true;
	}
	// he runs away from the goal; then from close by, he alone: his own way of being happy; and then the others are there, behind him and beside him
	Go party(Man *p, int s) {
		const int how = way(p);
		const double a = A(s), c = sgn(p->M.z ? p->M.z : rn(-1, 1)), X = a * rn(42.5, 45.5), Z = c * rn(25.5, 28);
		star = p;
		for (int t = 0; t < 2; t++)
			for (Man *q : men[t]) {
				q->job.reset();
				q->run.reset();
				q->mark = nullptr;
				q->M.look = q == p ? Look{Look::MAN, nullptr, nullptr, nullptr, &q->M, 8, 3.2, false} : Look{Look::MAN, nullptr, nullptr, nullptr, t == s ? &p->M : &q->M, t == s ? 0.0 : 2.0, t == s ? 1.6 : 0.0, false};
			}
		for (Man *q : men[1 - s])
			if (q->i && rnd() < .4) run(sulk(q));
		co_yield until([=] { return !p->M.act; }, .6);
		if (p->M.act) p->M.stop();
		auto to = [](Man *q, double x, double z, double v, double face = NAN) {
			Job j;
			j.x = x;
			j.z = z;
			j.v = v;
			j.fast = v > 3;
			j.face = face;
			q->job = j;
		};
		to(p, X, Z, 6.2);
		static const Arms AR[JOYS] = {A_OUT, A_OUT, A_ONE, A_CHEST, A_NONE, A_UP, A_ONE, A_SKY, A_FISTS};
		p->M.arms = AR[how];
		auto F = filter(men[s], [&](Man *q) { return q->i && q != p; });
		std::stable_sort(F.begin(), F.end(), [&](Man *u, Man *v) { return dist(u, X, Z) < dist(v, X, Z); });
		if (F.size() > 5) F.resize(5);
		for (Man *q : F) to(q, X - a * 2, Z - c * 2, rn(5.4, 6.4));
		co_yield .35;
		lookAt = std::pair{(p->M.x + X) * .5, (p->M.z + Z) * .5};
		co_yield 1.35;
		// from close by: nine metres before the place he comes running, the others well behind him
		const double way_ = std::atan2(X - p->M.x, Z - p->M.z), sx = std::sin(way_), sz = std::cos(way_);
		co_await cut([=, this] {
			auto set = [&](Man *q, double back, double aside, double v) {
				place(q, X - sx * back + sz * aside, Z - sz * back - sx * aside, way_);
				q->M.vx = sx * v;
				q->M.vz = sz * v;
			};
			set(p, 9, 0, 6);
			for (size_t i = 0; i < F.size(); i++) set(F[i], 16 + double(i) * 1.3, (i % 2 ? 1 : -1) * (1.3 + double(i) * .5), 5.4);
			view = V_PARTY;
		});
		p->M.arms = AR[how];
		to(p, X + sx * 3, Z + sz * 3, how == FLIES ? 5.4 : 6);
		run(follow(F, p, way_));
		auto up = [p](double y, bool far) { p->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &p->M, 8, y, far}; };
		auto halt_ = [&] { to(p, p->M.x + p->M.vx * .24, p->M.z + p->M.vz * .24, 1.5, way_); p->job->easy = true; };
		auto still = [=] { return H(p->M.vx, p->M.vz) < .8; };
		if (how == SLIDES) {
			co_yield until([=] { return dist(p, X, Z) < 4.6; }, 1.6);
			// he drops onto his knees, sits back and lets the grass take his speed. All the while he looks the way he slides
			const double side = pick(2) ? .30 : -.30;
			p->M.knees = true;
			p->M.sits = 1;
			p->M.arms = pick(3) ? A_WIDE : A_FISTS;
			up(1.3, false);
			double v = std::max(4.8, H(p->M.vx, p->M.vz));
			for (int k = 0; k < 30 && v > .25; k++) {
				to(p, p->M.x + sx * (v * .35 + .2), p->M.z + sz * (v * .35 + .2), v, way_ + side);
				co_yield .05;
				v -= .05 * 4.1;
				if (v < 2.2) p->M.sits = cl(p->M.sits - .035, .45, 1);
			}
			to(p, p->M.x, p->M.z, .3, way_ + side);
			p->M.arms = pick(2) ? A_FISTS : A_OUT;
			co_yield .35;
		} else if (how == FLIES) {
			for (int k = 0; k < 4; k++) { // like an aeroplane, from one bend into the next
				const double g = way_ + (k % 2 ? .55 : -.55), r = 3.2;
				to(p, p->M.x + std::sin(g) * r, p->M.z + std::cos(g) * r, 5.2);
				p->M.tilt = k % 2 ? .26 : -.26;
				co_yield .52;
			}
			p->M.tilt = 0;
			halt_();
			co_yield until(still, .8);
			p->M.arms = A_UP;
			co_yield .6;
		} else {
			co_yield until([=] { return dist(p, X, Z) < 3.2; }, 1.6);
			if (how == LEAPS) { // up he goes, his fist in the air
				for (int k = 0; k < 2; k++) {
					p->M.arms = A_ONE;
					Play o;
					p->M.play(K("header_leap"), o);
					co_yield until([=] { return !p->M.act; }, 1.5);
					co_yield .12;
				}
				halt_();
				p->M.arms = A_FISTS;
				co_yield until(still, .8);
				co_yield .4;
			} else {
				halt_();
				co_yield until(still, .9);
				if (how == LISTENS) {
					p->M.arms = A_EAR;
					up(3.4, true);
					co_yield 2.1;
				} else if (how == BADGE) {
					for (int k = 0; k < 2; k++) {
						p->M.arms = A_CHEST;
						co_yield .55;
						p->M.arms = k ? A_CHEST : A_FISTS;
						co_yield .18;
					}
					p->M.arms = A_ONE;
					up(5, true);
					co_yield .95;
				} else if (how == FOLDS) {
					p->M.arms = A_FOLD;
					up(2.2, true);
					co_yield 2.1;
				} else if (how == LOUDER) {
					up(4.4, true);
					for (int k = 0; k < 3; k++) {
						p->M.arms = A_RAISE;
						co_yield .36;
						p->M.arms = A_UP;
						co_yield .36;
					}
				} else if (how == SKY) {
					p->M.arms = A_SKY;
					up(9, true);
					co_yield 2.0;
				} else {
					p->M.arms = A_NONE;
					Play o;
					o.still = true;
					p->M.play(K(pick(2) ? "m_cheer_05" : "m_cheer_03"), o);
					up(5, true);
					co_yield 2.1;
				}
			}
		}
		// the others: in half a circle behind him, everybody on the side he comes from. In front of him nobody stands, so that he is seen
		view = V_PILE;
		const double px = p->M.x, pz = p->M.z, back_ = p->M.yaw + PI;
		auto from = [&](Man *q) { return wrap(std::atan2(q->M.x - px, q->M.z - pz) - back_); };
		std::stable_sort(F.begin(), F.end(), [&](Man *u, Man *v) { return from(u) < from(v); });
		const double mid = (double(F.size()) - 1) / 2;
		// they brake before him and put their arms around him when they are there
		auto close = [&] {
			int n = 0;
			for (size_t i = 0; i < F.size(); i++) {
				const double o = double(i) - mid, g = back_ + o * .80, r = std::fabs(o) < .6 ? .48 : .58, x = px + std::sin(g) * r, z = pz + std::cos(g) * r, d = dist(F[i], x, z);
				const double turned = std::fabs(wrap(std::atan2(F[i]->M.x - px, F[i]->M.z - pz) - g)), out = d > 1.2 && turned > .8 ? .7 : 0; // round him, not through him
				to(F[i], x + std::sin(g) * out, z + std::cos(g) * out, d < .16 ? 0 : cl(std::sqrt(5.2 * d) - .2, .5, 5.6), d < 1.6 ? g + PI : NAN);
				if (d < 1.3) F[i]->M.arms = std::fabs(o) < .6 ? A_HUG : o > 0 ? (i % 2 ? A_WAIST : A_HUG) : A_ROUND;
				n += d < .5;
			}
			to(p, px, pz, 0, back_ + PI);
			p->job->easy = true;
			return n;
		};
		for (int k = 0; k < 44 && close() < 3; k++) co_yield .05;
		for (int k = 0; k < 8; k++) {
			close();
			co_yield .05;
		}
		if (p->M.act) p->M.stop();
		p->M.sits = 0;
		p->M.knees = false; // they pull him up
		p->M.arms = pick(2) ? A_FISTS : A_UP;
		for (size_t i = 0; i < F.size(); i++)
			if (i % 3 == 2) F[i]->M.arms = A_ONE;
		up(1.8, false);
		for (int k = 0; k < 8; k++) { // all together they go up and down
			for (Man *q : F) q->job->v = dist(q, q->job->x, q->job->z) < .3 ? 0 : 1.2;
			for (Man *q : F) q->M.ready = k % 2 ? 0 : .55;
			p->M.ready = k % 2 ? 0 : .45;
			co_yield .21;
		}
		for (int t = 0; t < 2; t++)
			for (Man *q : men[t]) {
				if (q->i) q->M.ready = 0;
				q->M.arms = A_NONE;
				q->M.knees = false;
				q->M.sits = q->M.tilt = 0;
				q->job.reset();
				lookBall(q);
			}
		co_return true;
	}

	void kickoff(int s) {
		const double a = A(s);
		post(s, 0, 0, 9.5);
		for (int t = 0; t < 2; t++)
			for (Man *p : men[t]) {
				const double b = A(p->s);
				const auto [u, w] = p->i ? defend(p->role, 54, 0, p->side) : std::pair{3., 0.};
				const auto [x, z] = world(p->s, p->i ? std::min(51.0, u + 4) : u, w * 1.25);
				double X = x;
				if (p->s != s && H(X, z) < 9.6) X = -b * 9.7;
				place(p, X, z);
			}
		Man *f = nullptr;
		for (Man *p : men[s])
			if (p->role == ST) {
				f = p;
				break;
			}
		if (!f) f = men[s].back();
		Man *m = near(s, -a * 9, 4, f);
		place(f, -a * .6, .15, (a * PI) / 2);
		place(m, -a * 9, -a * 5, (a * PI) / 2);
		place(ref, a * 3, -8);
		view = V_TV;
		starter[0] = f;
		starter[1] = m;
	}
	Go begin(int s) {
		(void)s;
		Man *f = starter[0], *m = starter[1];
		co_yield .9;
		sound("whistle");
		tell("kickoff", f, m, clock);
		live(f);
		f->busy = true;
		f->C = Ctl{f->M.yaw, 0, 0, false};
		const double D = dist(m, B.x, B.z), v = rollSpeed(D, 6);
		f->busy = false;
		Pass x{m, m->M.x, m->M.z, v, rollTime(v, D), 0, 0, 1, 0};
		co_await give(f, x);
		running = true;
		co_return true;
	}
	Go joy(Man *p) {
		co_yield rn(.2, 1.4);
		if (!p->M.act) {
			static const char *C[4] = {"m_cheer_03", "m_cheer_04", "m_cheer_05", "m_claphands_01"};
			Play o;
			o.still = true;
			p->M.play(K(C[pick(4)]), o);
		}
		co_return true;
	}
	// before the match: both teams in one row in front of the main stand, the referee between them
	Go parade() {
		view = V_ROW;
		snap = true;
		for (int s = 0; s < 2; s++) {
			auto row = men[s];
			std::stable_sort(row.begin(), row.end(), [](Man *a, Man *b) { return (a->i ? a->num : 0) < (b->i ? b->num : 0); }); // the keeper stands beside the referee
			for (int k = 0; k < int(row.size()); k++) {
				const double x = (s ? 1 : -1) * (1.5 + k * .95), z = 9 + rn(-.06, .06);
				place(row[k], x, z, rn(-.08, .08));
				stay(row[k], x, z, rn(-.08, .08));
				static const char *HOW[5] = {"m_idle_neutral_01", "m_idle_neutral_02", "m_idle_neutral_03", "m_idle_neutral_05", "m_idle_breathe_01"}; // nobody stands there like the man beside him
				const Clip &c = K(HOW[(k * 2 + s * 3) % 5]);
				row[k]->M.start(c.a + std::floor(rn(0, std::max(1.0, c.l - 60.0))), 0);
				row[k]->M.look = Look{Look::NONE, nullptr, nullptr, nullptr, nullptr, 0, 0, false};
			}
		}
		place(ref, 0, 9, 0);
		stay(ref, 0, 9, 0);
		showing = true;
		co_yield std::function<bool()>([this] { return !showing; });
		co_return true;
	}
	// he walks already when the picture comes: from x, z to a place beside the pitch
	void stroll(Man *q, double x, double z, double tx, double tz, double v) {
		const double yaw = std::atan2(tx - x, tz - z);
		Mover &M = q->M;
		place(q, x, z, yaw);
		q->still = false;
		M.vx = std::sin(yaw) * v;
		M.vz = std::cos(yaw) * v;
		M.want(M.vx, M.vz, yaw);
		M.seek(true);
		std::fill(std::begin(M.or_), std::end(M.or_), 0.f);
		std::fill(std::begin(M.ov), std::end(M.ov), 0.f);
		std::fill(std::begin(M.oh), std::end(M.oh), 0.f);
		Job j;
		j.x = tx;
		j.z = tz;
		j.v = v;
		j.face = yaw;
		q->job = j;
		M.look = Look{Look::NONE, nullptr, nullptr, nullptr, nullptr, 0, 0, false};
	}
	// he jumps, claps and shouts, again and again
	Go revel(Man *p) {
		static const char *C[4] = {"m_cheer_03", "m_cheer_04", "m_cheer_05", "m_claphands_01"};
		co_yield rn(.0, .8);
		while (true) {
			if (!p->M.act) {
				Play o;
				o.still = true;
				p->M.play(K(C[pick(4)]), o);
			}
			if (p->M.arms != A_SHOW && p->M.arms != A_LIFT) p->M.arms = rnd() < .55 ? (pick(2) ? A_UP : A_ONE) : A_NONE;
			co_yield rn(1.1, 2.6);
		}
	}
	// after a final: the winners stand around their captain in front of the main stand. He takes the cup and lifts it, then the best man of the day does
	Go feast(int w) {
		std::vector<Man *> row;
		Man *first = P[w][chief];
		if (first->off) first = men[w][0];
		for (Man *q : men[w])
			if (q != first && !q->off) row.push_back(q);
		Man *second = hero[w] && hero[w] != first && !hero[w]->off ? hero[w] : row.empty() ? first : row.back();
		for (int turn = 0; turn < 2; turn++) {
			Man *k = turn ? second : first;
			co_await cut([=, this] {
				B.st = DEAD;
				B.p = B.to = nullptr;
				B.x = -24;
				B.z = -20;
				B.y = R;
				B.vx = B.vy = B.vz = 0;
				auto stand = [&](Man *q, double x, double z, double yaw) {
					q->job.reset();
					q->run.reset();
					q->M.arms = A_NONE;
					place(q, x, z, yaw);
					stay(q, x, z, yaw);
					q->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &k->M, 0, 2.1, true};
				};
				stand(k, 0, 9.4, 0);
				k->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &k->M, 9, 2.6, false};
				k->M.arms = A_SHOW;
				// the others: a bow on both sides of him and a second one behind, everybody seen between two heads
				std::vector<Man *> rest;
				for (Man *q : men[w])
					if (q != k && !q->off) rest.push_back(q);
				std::stable_sort(rest.begin(), rest.end(), [](Man *a, Man *b) { return a->M.sz < b->M.sz; });
				for (int i = 0; i < int(rest.size()); i++) {
					const double s = i % 2 ? 1 : -1;
					const int n = i / 2;
					const double x = n < 3 ? s * (.80 + .62 * n) : s * (.42 + .68 * (n - 3)), z = n < 3 ? 9.2 - .10 * n * n : 8.45 - .08 * (n - 3);
					stand(rest[i], x + rn(-.06, .06), z + rn(-.06, .06), std::atan2(-x * .55, 3.2));
					run(revel(rest[i]));
				}
				// the losers stand apart and look on
				int n = 0;
				for (Man *q : men[1 - w]) {
					if (q->off) continue;
					const double x = -11 - (n % 4) * 1.5 + rn(-.3, .3), z = 3.5 - (n / 4) * 1.7 + rn(-.3, .3);
					n++;
					stand(q, x, z, rn(.9, 1.8));
					q->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &q->M, 2.2, .3, false};
				}
				place(ref, 13, 2, -1.2);
				stay(ref, 13, 2, -1.2);
				star = k;
				pal = nullptr;
				view = V_FEAST;
			});
			co_yield turn ? 1.0 : 2.3;
			k->M.arms = A_LIFT;
			out.push_back({"lift", "", w});
			co_yield turn ? 6.5 : 6.0;
		}
		co_return true;
	}
	// half time and the end: they walk off towards the main stand. First two side by side, from in front; then one of the others, alone with his thoughts
	Go leave(bool last) {
		const int d = won >= 0 ? (won ? -1 : 1) : sc[0] - sc[1], w = last && d ? (d > 0 ? 0 : 1) : mine;
		const bool glad = last && d != 0;
		auto stop_ = [this, last] { return !last && !holdHalf; };
		co_await cut([=, this] {
			auto one = [&](int s, Man *no) {
				Man *best = nullptr;
				double c = -1;
				for (Man *q : men[s]) {
					if (!q->i || q == no) continue;
					const double x = (q == hero[s] ? 3 : q->role == ST || q->role == S2 || q->role == AM || q->role == WG ? .8 : .3) + rnd() - (no && no->face == q->face ? 2 : 0); // no twins side by side
					if (x > c) {
						c = x;
						best = q;
					}
				}
				return best;
			};
			B.st = DEAD;
			B.p = B.to = nullptr;
			B.x = -14;
			B.z = -16;
			B.y = R;
			B.vx = B.vy = B.vz = 0;
			Man *a = one(w, nullptr), *b = one(w, a), *c = one(1 - w, nullptr);
			const double x0 = rn(-6, 6), side = x0 > 0 ? -1 : 1, v = 1.24;
			stroll(a, x0 - .30, 13, x0 - .30, 45, v);
			stroll(b, x0 + .30, 13.02, x0 + .30, 45, v);
			b->M.f = a->M.f; // they keep step
			b->M.mir = a->M.mir;
			b->M.clip = a->M.clip;
			stroll(c, x0 + side * 9.5, 12.5, x0 + side * 8.5, 45, 1.08);
			if (glad) {
				a->M.arms = A_ROUND;
				b->M.arms = A_WAIST;
			}
			a->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &b->M, 0, 1.62, false};
			b->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &a->M, 0, 1.62, false};
			c->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &c->M, 2.2, .3, false};
			std::vector<std::pair<double, double>> at;
			auto rest = all();
			rest.push_back(ref);
			for (Man *q : rest) {
				if (q == a || q == b || q == c || q->off) continue;
				double x = 0, z = 0;
				for (int t = 0; t < 30; t++) { // nobody in front of the three, nobody inside another
					x = rn(-17, 17);
					z = rn(-6, 10.6);
					bool ok = std::fabs(x - x0) > (z > 9 ? 1.5 : .9);
					for (auto &e : at) ok = ok && H(e.first - x, e.second - z) > 1.3;
					if (ok) break;
				}
				at.push_back({x, z});
				if (glad && q->s == w && rnd() < .45) { // some of the winners stay and thank the people
					const double yaw = rnd() < .5 ? rn(-.5, .5) + PI : sgn(x) * rn(1.2, 1.9);
					place(q, x, z, yaw);
					stay(q, x, z, yaw);
					q->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &q->M, 8, 5, false};
					run(joy(q));
				} else {
					stroll(q, x, z, x * .8, 45, rn(1.0, 1.32));
					if (last && d && q->s == 1 - w) q->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &q->M, 2.2, .3, false};
				}
			}
			star = a;
			pal = b;
			view = V_OFF;
			alone_ = c;
		});
		co_yield until(stop_, 2.4);
		if (star && pal) { // now they look where they go
			star->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &star->M, 9, 2.2, false};
			pal->M.look = Look{Look::MAN, nullptr, nullptr, nullptr, &pal->M, 9, glad ? 3.2 : 1.6, false};
		}
		co_yield until(stop_, 2.9);
		if (!stop_() && alone_) {
			star = alone_;
			pal = nullptr;
			snap = true;
			co_yield until(stop_, 4.4);
		}
		pal = nullptr;
		co_return true;
	}
	Go story() {
		if (wantShow) {
			co_await parade();
			co_await cut([this] {
				for (Man *p : G_all) {
					p->job.reset();
					lookBall(p);
				}
				kickoff(0);
			});
		} else
			kickoff(0);
		co_await begin(0);
		while (true) {
			if (open && playing && !busyShot && half != 1 && half != 3 && clock >= limit()) {
				// the time is up. An attack may still come to its end, but not for long
				if (!endT) endT = time;
			} else if (clock < limit())
				endT = 0;
			if (open && half != 1 && half != 3 && clock >= limit() && call && call->k != C_GOAL && !(call->k == C_FOUL && call->set && call->set->how == 1)) call.reset(); // no throw-in and no corner any more
			const bool c = call.has_value(), quiet = open && half != 1 && half != 3 ? !busyShot && (!playing || time - endT > 4.5 || !(B.p && local(B.p->s, B.x, 0).first > 70)) : !busyShot && B.st != FREE && !(B.p && local(B.p->s, B.x, 0).first > 72);
			if (half == 1 && clock >= 45 && !c && quiet) {
				sound("whistle");
				halt();
				running = false;
				ht = true;
				cap("Half time", -1);
				co_yield until([=, this] { return !holdHalf; }, 1.5);
				if (holdHalf) co_await leave(false);
				if (holdHalf) co_yield std::function<bool()>([this] { return !holdHalf; });
				co_await cut([this] {
					half = 2;
					ht = false;
					kickoff(1);
				});
				co_await begin(1);
				continue;
			}
			if (half == 3 && clock >= 105 && !c && quiet) { // they change ends at once
				sound("whistle");
				halt();
				running = false;
				cap("Change of ends", -1);
				co_yield 2.2;
				co_await cut([this] {
					half = 4;
					kickoff(1);
				});
				co_await begin(1);
				continue;
			}
			if (half != 1 && clock >= limit() && !c && quiet && !must()) {
				running = false;
				halt();
				if (asks) { // a cup match: is it decided?
					then_ = -1;
					out.push_back({"ask"});
					co_yield std::function<bool()>([this] { return then_ >= 0; });
					if (then_ == 1) {
						sound("whistle");
						ht = true;
						co_yield 2.0;
						if (holdHalf) co_await leave(false);
						if (holdHalf) co_yield std::function<bool()>([this] { return !holdHalf; });
						co_await cut([this] {
							half = 3;
							if (open) clock = 90;
							ht = false;
							kickoff(0);
						});
						co_await begin(0);
						continue;
					}
					if (then_ == 2) {
						sound("whistle");
						co_yield 2.6;
						co_await shootout();
					}
				}
				if (then_ != 2) sound("end");
				const int w = won >= 0 ? won : sc[0] > sc[1] ? 0 : sc[1] > sc[0] ? 1 : -1;
				if (w >= 0)
					for (Man *p : men[w]) run(joy(p));
				done = true;
				out.push_back({"end"});
				co_yield 3.0;
				if (crown >= 0)
					co_await feast(crown);
				else
					co_await leave(true);
				view = V_TV;
				star = nullptr;
				lookAt = std::pair{0., 0.};
				snap = gone = true;
				co_return true;
			}
			if (c) {
				const Call x = *call;
				call.reset();
				const bool hold = x.k == C_GOAL || (x.k == C_FOUL && (x.e || x.set));
				if (hold) running = false;
				switch (x.k) {
					case C_THROWIN: co_await r_throwin(x); break;
					case C_GOALKICK: co_await r_goalkick(x); break;
					case C_FOUL: co_await r_foul(x); break;
					case C_OFFSIDE: co_await r_offside(x); break;
					case C_CORNER: co_await r_corner(x); break;
					case C_GOAL: co_await r_goal(x); break;
				}
				running = true;
				continue;
			}
			co_yield 0.0;
		}
	}

public:
	void homeAgain(int s) { roam_[s] = Pair{}; } // they have been given new places
	static void ground(int kind) { // 0 dry, 1 wet, 2 snow
		C0 = kind == 1 ? .44 : kind == 2 ? 1.25 : .6;
		C1 = kind == 1 ? .15 : kind == 2 ? .26 : .18;
	}
	Man *alone_ = nullptr; // who walks off alone
	bool gone = false; // the match is over and the men have walked off
	bool wantReplay = false, holdHalf = false, wantShow = false, showing = false;
	bool asks = false, noMore = false; // a cup match: at the end somebody has to say how it goes on
	int crown = -1, chief = 0; // a final: who gets the cup, and which of them is the captain
	int then_ = 0, won = -1, taking = -1; // 0 it is over, 1 half an hour more, 2 penalties; who has won; whose penalty it is in the shoot-out
};

} // namespace pm
