// The door between the engine and the match: the engine asks for a step, gets the men into their places and hears what happened.
#include "fault.h"
#include "match.h"
#include "net.h"
#include "speak.h"
#include <gdextension_interface.h>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/core/defs.hpp>
#include <godot_cpp/godot.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>
#include <godot_cpp/variant/packed_float32_array.hpp>
#include <godot_cpp/variant/packed_int32_array.hpp>
#include <godot_cpp/variant/packed_vector3_array.hpp>

using namespace godot;

class MatchCore : public RefCounted {
	GDCLASS(MatchCore, RefCounted)

	static pm::Moves &moves() {
		static pm::Moves m;
		return m;
	}
	std::unique_ptr<pm::Match> m;
	// the picture that says where every joint of every man is: a row for a man, three points for a joint (how it turns and shifts whatever hangs on it),
	// then three points for face and hands, then how fast he runs. The shader bends the bodies with it
	static constexpr int WIDE = 72, ROWS = 32;
	std::vector<float> rows = std::vector<float>(size_t(WIDE * ROWS * 4));
	struct Body {
		double x = 0, z = 0, yaw = 0;
		float broad = 1, tall = 1;
		float part[5] = {1, 1, 1, 1, 1}; // how thick: chest, belly and hips, arms, thighs, calves
		bool shown = false;
	};
	std::array<Body, ROWS> body;
	double left = 0;
	// the last seconds, for a replay: 30 pictures a second, 94 numbers a man and 4 for the ball
	static constexpr int PER = 94, KEEP = 300;
	std::vector<std::vector<float>> film;
	std::vector<float> was, now; // everybody and the ball one step ago and at the last step: the picture lies between them
	bool cut = true; // everything stands somewhere else: nothing between
	int beat = 0;

	static double num(const Dictionary &d, const char *k, double or_) { return d.has(k) ? double(d[k]) : or_; }
	static void dress(pm::Man &p, const Dictionary &d) {
		p.id = int(num(d, "id", p.id));
		p.num = int(num(d, "num", p.num));
		p.top = num(d, "top", 7.7) + pm::Match::extra(p.role);
		p.pass = num(d, "pass", 0);
		p.shoot = num(d, "shoot", 0);
		p.trick = num(d, "trick", 0);
		p.stop = num(d, "stop", 0);
		p.sure = num(d, "sure", 0);
		p.air = num(d, "air", 0);
		p.eye = num(d, "eye", 1);
		p.cross = num(d, "cross", p.pass);
		p.vision = num(d, "vision", 0);
		p.touch = num(d, "touch", 0);
		p.cool = num(d, "cool", 0);
		p.far_ = num(d, "far", p.shoot);
		p.heat = num(d, "heat", 1);
		const Array k = d.get("skills", Array());
		for (int i = 0; i < pm::Man::K_ALL; i++) p.sk[i] = i < k.size() ? double(k[i]) : 0;
		p.energy = num(d, "energy", 100);
		p.face = int(num(d, "face", -1));
		if (d.has("left")) p.left = bool(d["left"]);
	}
	static void tactic_(pm::Tactic &t, const Array &a) {
		if (a.size() < 5) return;
		t.attitude = a[0];
		t.press = a[1];
		t.tempo = a[2];
		t.width = a[3];
		t.line = a[4];
	}
	void write(std::vector<float> &f) const {
		f.resize(m->G_all.size() * PER + 4);
		size_t o = 0;
		for (const pm::Man *p : m->G_all) {
			f[o++] = float(p->M.x);
			f[o++] = float(p->M.z);
			f[o++] = float(p->M.yaw);
			std::copy(p->M.h, p->M.h + 3, &f[o]);
			o += 3;
			std::copy(p->M.q, p->M.q + 88, &f[o]);
			o += 88;
		}
		f[o++] = float(m->B.x);
		f[o++] = float(m->B.y);
		f[o++] = float(m->B.z);
		f[o++] = float(m->time);
	}
	void record() {
		film.push_back(now);
		if (int(film.size()) > KEEP) film.erase(film.begin());
	}
	// a man between two pictures of him: u = 0 the first, 1 the second
	static void between(const float *x, const float *y, float u, float *v) {
		for (int j = 0; j < 6; j++) v[j] = x[j] + (y[j] - x[j]) * u;
		v[2] = x[2] + float(pm::wrap(y[2] - x[2])) * u;
		for (int j = 6; j < PER; j += 4) {
			const float s = pm::qdot(x + j, y + j) < 0 ? -u : u;
			for (int c = 0; c < 4; c++) v[j + c] = x[j + c] * (1 - u) + y[j + c] * s;
			pm::qn(v + j);
		}
	}
	Vector3 ball_now() const {
		const Vector3 b(real_t(m->B.x), real_t(m->B.y), real_t(m->B.z));
		if (cut || was.size() != now.size() || now.size() < 4) return b;
		const float *p = &was[was.size() - 4], *q = &now[now.size() - 4], u = std::clamp(float(left * 60), 0.f, 1.f);
		if (std::fabs(q[0] - p[0]) + std::fabs(q[2] - p[2]) > 1.3) return b;
		return Vector3(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u);
	}
	void put(size_t i, double x, double z, double yaw, const float *h, const float *q, double dt) {
		Body &o = body[i];
		float *R = &rows[i * WIDE * 4];
		if (dt > 1e-4) {
			const float vx = float((x - o.x) / dt), vz = float((z - o.z) / dt), k = o.shown && vx * vx + vz * vz < 150 ? float(1 - std::exp(-dt * 9)) : 0;
			R[69 * 4] += (vx - R[69 * 4]) * k;
			R[69 * 4 + 2] += (vz - R[69 * 4 + 2]) * k;
			R[69 * 4 + 3] = float(std::fmod(double(R[69 * 4 + 3]) + dt, 600));
		}
		o.x = x;
		o.z = z;
		o.yaw = yaw;
		o.shown = true;
		const pm::Moves &D = moves();
		float W[88], P[66], v[3];
		std::memcpy(W, q, 16);
		std::memcpy(P, h, 12);
		for (int b = 1; b < pm::NB; b++) {
			const int p = pm::PAR[b];
			pm::qv(v, W + p * 4, D.off[b * 3], D.off[b * 3 + 1], D.off[b * 3 + 2]);
			for (int k = 0; k < 3; k++) P[b * 3 + k] = P[p * 3 + k] + v[k];
			pm::qm(W + b * 4, W + p * 4, q + b * 4);
		}
		const float c = float(std::cos(yaw)), s = float(std::sin(yaw));
		for (int b = 0; b < pm::NB; b++) {
			pm::qn(W + b * 4);
			const float w = W[b * 4], a = W[b * 4 + 1], e = W[b * 4 + 2], g = W[b * 4 + 3];
			float m[3][4] = {{1 - 2 * (e * e + g * g), 2 * (a * e - g * w), 2 * (a * g + e * w), 0},
				{2 * (a * e + g * w), 1 - 2 * (a * a + g * g), 2 * (e * g - a * w), 0},
				{2 * (a * g - e * w), 2 * (e * g + a * w), 1 - 2 * (a * a + e * e), 0}};
			static constexpr int PART[pm::NB] = {1, 1, 0, 0, -1, -1, 0, 2, 2, -1, 0, 2, 2, -1, 3, 4, -1, -1, 3, 4, -1, -1};
			if (const int n = PART[b]; n >= 0 && o.part[n] != 1.f) { // thicker across the bone, as long as before along it
				float ax[3] = {0, 1, 0};
				if (n >= 2) {
					float l = 0;
					for (int k = 0; k < 3; k++) {
						ax[k] = float(D.bind[b + 1][k] - D.bind[b][k]);
						l += ax[k] * ax[k];
					}
					l = std::sqrt(l);
					for (float &k : ax) k /= l;
				}
				const float u = o.part[n];
				for (auto &r : m) {
					const float d = (r[0] * ax[0] + r[1] * ax[1] + r[2] * ax[2]) * (1 - u);
					for (int j = 0; j < 3; j++) r[j] = r[j] * u + d * ax[j];
				}
			}
			for (int k = 0; k < 3; k++) {
				m[k][3] = P[b * 3 + k] - (m[k][0] * D.bind[b][0] + m[k][1] * D.bind[b][1] + m[k][2] * D.bind[b][2]);
				for (int j = 0; j < 4; j++) m[k][j] *= k == 1 ? o.tall : o.broad;
			}
			float *t = R + b * 12;
			for (int j = 0; j < 4; j++) {
				t[j] = c * m[0][j] + s * m[2][j];
				t[4 + j] = m[1][j];
				t[8 + j] = -s * m[0][j] + c * m[2][j];
			}
			t[3] += float(x);
			t[11] += float(z);
		}
	}

protected:
	static void _bind_methods() {
		ClassDB::bind_static_method("MatchCore", D_METHOD("watch", "file"), &MatchCore::watch);
		ClassDB::bind_static_method("MatchCore", D_METHOD("leave"), &MatchCore::leave);
		ClassDB::bind_static_method("MatchCore", D_METHOD("memory"), &MatchCore::memory);
		ClassDB::bind_static_method("MatchCore", D_METHOD("load_moves", "bytes"), &MatchCore::load_moves);
		ClassDB::bind_method(D_METHOD("start", "seed", "setup"), &MatchCore::start);
		ClassDB::bind_method(D_METHOD("add_event", "kind", "side", "minute", "id", "how", "who", "chance", "held"), &MatchCore::add_event, DEFVAL(0), DEFVAL(-1), DEFVAL(0.0), DEFVAL(0.0));
		ClassDB::bind_method(D_METHOD("set_joy", "kind"), &MatchCore::set_joy);
		ClassDB::bind_method(D_METHOD("set_strength", "home", "away", "share"), &MatchCore::set_strength);
		ClassDB::bind_method(D_METHOD("open_events"), &MatchCore::open_events);
		ClassDB::bind_method(D_METHOD("step", "dt"), &MatchCore::step);
		ClassDB::bind_method(D_METHOD("build", "index", "broad", "tall"), &MatchCore::build);
		ClassDB::bind_method(D_METHOD("shape", "index", "parts"), &MatchCore::shape);
		ClassDB::bind_method(D_METHOD("place", "dt"), &MatchCore::place);
		ClassDB::bind_method(D_METHOD("place_film", "at", "dt"), &MatchCore::place_film);
		ClassDB::bind_method(D_METHOD("spots"), &MatchCore::spots);
		ClassDB::bind_method(D_METHOD("sheet", "faces"), &MatchCore::sheet);
		ClassDB::bind_method(D_METHOD("joint", "man", "joint", "beside"), &MatchCore::joint);
		ClassDB::bind_method(D_METHOD("film_span"), &MatchCore::film_span);
		ClassDB::bind_method(D_METHOD("keep_film", "from", "to"), &MatchCore::keep_film);
		ClassDB::bind_method(D_METHOD("load_film", "clip"), &MatchCore::load_film);
		ClassDB::bind_method(D_METHOD("film_over"), &MatchCore::film_over);
		ClassDB::bind_method(D_METHOD("state"), &MatchCore::state);
		ClassDB::bind_method(D_METHOD("man", "index"), &MatchCore::man);
		ClassDB::bind_method(D_METHOD("head", "index"), &MatchCore::head);
		ClassDB::bind_method(D_METHOD("messages"), &MatchCore::messages);
		ClassDB::bind_method(D_METHOD("set_tactic", "side", "values"), &MatchCore::set_tactic);
		ClassDB::bind_method(D_METHOD("set_calls", "side", "calls"), &MatchCore::set_calls);
		ClassDB::bind_method(D_METHOD("set_orders", "side", "orders"), &MatchCore::set_orders);
		ClassDB::bind_method(D_METHOD("set_corner_man", "side", "right", "id"), &MatchCore::set_corner_man);
		ClassDB::bind_method(D_METHOD("set_formation", "side", "name"), &MatchCore::set_formation);
		ClassDB::bind_method(D_METHOD("set_places", "side", "places"), &MatchCore::set_places);
		ClassDB::bind_method(D_METHOD("change", "side", "slot", "man"), &MatchCore::change);
		ClassDB::bind_method(D_METHOD("set_values", "side", "slot", "man"), &MatchCore::set_values);
		ClassDB::bind_method(D_METHOD("hold_half", "on"), &MatchCore::hold_half);
		ClassDB::bind_method(D_METHOD("set_ground", "kind"), &MatchCore::set_ground);
		ClassDB::bind_method(D_METHOD("ask_end", "on"), &MatchCore::ask_end);
		ClassDB::bind_method(D_METHOD("go_on", "how", "winner"), &MatchCore::go_on);
		ClassDB::bind_method(D_METHOD("no_more", "winner"), &MatchCore::no_more);
		ClassDB::bind_method(D_METHOD("finish"), &MatchCore::finish);
		ClassDB::bind_method(D_METHOD("end_show"), &MatchCore::end_show);
		ClassDB::bind_method(D_METHOD("crown", "side", "captain"), &MatchCore::crown);
	}

public:
	static void leave() { fault::leave(); }
	static bool watch(const String &file) { return fault::watch(file.utf8().get_data()); }
	static Array memory() {
		int m[2];
		fault::memory(m);
		return Array::make(m[0], m[1]);
	}
	static bool load_moves(const PackedByteArray &b) { return moves().n > 0 || moves().load(b.ptr(), size_t(b.size())); }

	void start(int64_t seed, const Dictionary &d) {
		m = std::make_unique<pm::Match>(moves(), uint32_t(seed));
		film.clear();
		was.clear();
		now.clear();
		cut = true;
		left = 0;
		const Array f = d.get("formations", Array()), sides = d.get("sides", Array()), t = d.get("tactics", Array());
		auto name = [&](int s) { return f.size() > s ? std::string(String(f[s]).utf8().get_data()) : std::string(); };
		m->rate = num(d, "rate", .32);
		m->share = num(d, "share", .5);
		m->live_list = bool(d.get("live", false));
		m->open = bool(d.get("open", false));
		m->added = num(d, "added", 0);
		m->wantReplay = bool(d.get("replay", false));
		m->wantShow = bool(d.get("show", false));
		m->mine = int(d.get("mine", 0));
		m->setup(name(0), name(1));
		for (int s = 0; s < 2; s++) {
			if (t.size() > s) tactic_(m->tactic[s], t[s]);
			if (sides.size() <= s) continue;
			const Array a = sides[s];
			for (int i = 0; i < 11 && i < a.size(); i++) dress(*m->P[s][i], a[i]);
		}
	}
	void add_event(int kind, int side, double minute, int id, int how, int who, double q, double held) {
		pm::Event *e = m->addEvent(pm::Kind(kind), side, minute, id, how, who);
		e->q = q;
		e->held = held;
	}
	// an open match: how strong both sides are now, as goals in ninety minutes, and how much of the ball the first one has
	void set_strength(double a, double b, double share) {
		m->goalsIn90[0] = std::max(.05, a);
		m->goalsIn90[1] = std::max(.05, b);
		m->share = share;
	}
	size_t at(int i) const { return i >= 0 && size_t(i) < m->G_all.size() ? size_t(i) : 0; } // nobody reads beyond the list, whatever is asked
	int open_events() const {
		int n = 0;
		for (auto &e : m->ev) n += !e->done;
		return n;
	}
	void step(double dt) {
		left += dt;
		while (left >= 1 / 60. - 1e-9) {
			left -= 1 / 60.;
			if (m->rp) continue;
			if (now.empty()) write(now);
			std::swap(was, now);
			m->step(1 / 60.);
			write(now);
			cut = m->snap || was.size() != now.size();
			if (++beat % 2 == 0) record();
		}
	}
	// how broad and tall a man is
	void build(int i, double broad, double tall) {
		body[size_t(i)].broad = float(broad);
		body[size_t(i)].tall = float(tall);
	}
	void shape(int i, const PackedFloat32Array &p) {
		for (int k = 0; k < 5; k++) body[size_t(i)].part[k] = k < p.size() ? std::clamp(p[k], .75f, 1.35f) : 1.f;
	}
	void place(double dt) {
		for (size_t i = 0; i < m->G_all.size() && i < ROWS; i++) {
			const pm::Man *p = m->G_all[i];
			if (p->off)
				body[i].shown = false;
			else if (cut || was.size() != now.size() || now.size() < (i + 1) * PER)
				put(i, p->M.x, p->M.z, p->M.yaw, p->M.h, p->M.q, dt);
			else {
				const float *x = &was[i * PER], *y = &now[i * PER];
				float v[PER];
				between(x, y, std::fabs(y[0] - x[0]) + std::fabs(y[1] - x[1]) > .5f ? 1.f : std::clamp(float(left * 60), 0.f, 1.f), v);
				put(i, v[0], v[1], v[2], v + 3, v + 6, dt);
			}
		}
	}
	// for every man: x, z, the way he faces, 1 if he is on the pitch
	PackedFloat32Array spots() const {
		PackedFloat32Array a;
		a.resize(int64_t(m->G_all.size()) * 4);
		float *o = a.ptrw();
		for (size_t i = 0; i < m->G_all.size() && i < ROWS; i++) {
			*o++ = float(body[i].x);
			*o++ = float(body[i].z);
			*o++ = float(body[i].yaw);
			*o++ = body[i].shown;
		}
		return a;
	}
	// the whole picture. faces = twelve numbers a man: ten for the face, two for the hands
	PackedByteArray sheet(const PackedFloat32Array &faces) {
		for (int i = 0; i < ROWS && (i + 1) * 12 <= faces.size(); i++) std::memcpy(&rows[size_t((i * WIDE + 66) * 4)], faces.ptr() + i * 12, 48);
		PackedByteArray a;
		a.resize(int64_t(rows.size() * 4));
		std::memcpy(a.ptrw(), rows.data(), rows.size() * 4);
		return a;
	}
	// where a joint is, or a place beside it that moves with it
	Vector3 joint(int i, int b, const Vector3 &q) const {
		if (i < 0 || size_t(i) >= ROWS || b < 0 || b > 21) return Vector3();
		const float *t = &rows[size_t((i * WIDE + b * 3) * 4)], *o = moves().bind[b], x = o[0] + float(q.x), y = o[1] + float(q.y), z = o[2] + float(q.z);
		return Vector3(t[0] * x + t[1] * y + t[2] * z + t[3], t[4] * x + t[5] * y + t[6] * z + t[7], t[8] * x + t[9] * y + t[10] * z + t[11]);
	}
	// the film of the last seconds. at = seconds of the match
	Vector3 place_film(double at, double dt) {
		if (film.empty()) return Vector3();
		size_t k = 0;
		while (k + 1 < film.size() && film[k + 1].back() <= at) k++;
		const auto &a = film[k], &b = film[std::min(k + 1, film.size() - 1)];
		const float ta = a.back(), tb = b.back(), u = tb > ta ? std::clamp(float((at - ta) / (tb - ta)), 0.f, 1.f) : 0;
		for (size_t i = 0; i < ROWS && i < m->G_all.size(); i++) {
			if (m->G_all[i]->off) continue;
			const float *x = &a[i * PER], *y = &b[i * PER];
			float v[PER];
			between(x, y, u, v);
			if (std::fabs(y[0] - x[0]) + std::fabs(y[1] - x[1]) > 1.5) v[0] = x[0], v[1] = x[1];
			put(i, v[0], v[1], v[2], v + 3, v + 6, dt);
		}
		const float *p = &a[a.size() - 4], *q = &b[b.size() - 4];
		return Vector3(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u);
	}
	Vector2 film_span() const { return film.empty() ? Vector2() : Vector2(film.front().back(), film.back().back()); }
	// a piece of the film to keep, every second picture of it: the place between two of them is worked out anyway
	PackedFloat32Array keep_film(double from, double to) const {
		PackedFloat32Array out;
		if (film.empty()) return out;
		const size_t n = film.front().size();
		std::vector<size_t> some;
		for (size_t k = 0; k < film.size(); k++)
			if (film[k].size() == n && film[k].back() >= from && film[k].back() <= to && (some.empty() || k - some.back() >= 2)) some.push_back(k);
		out.resize(int64_t(n * some.size()));
		float *p = out.ptrw();
		for (size_t k : some) {
			std::copy(film[k].begin(), film[k].end(), p);
			p += n;
		}
		return out;
	}
	void load_film(const PackedFloat32Array &a) {
		const size_t n = m->G_all.size() * PER + 4;
		film.clear();
		for (size_t k = 0; (k + 1) * n <= size_t(a.size()); k++) film.emplace_back(a.ptr() + k * n, a.ptr() + (k + 1) * n);
	}
	void film_over() {
		m->rp = false;
		film.clear();
	}
	Dictionary state() {
		Dictionary d;
		d["ball"] = ball_now();
		d["speed"] = Vector3(real_t(m->B.vx), real_t(m->B.vy), real_t(m->B.vz));
		d["middle"] = Vector2(real_t(m->bx), real_t(m->bz));
		d["clock"] = m->clock;
		d["time"] = m->time;
		d["half"] = m->half;
		d["xg"] = Vector2(real_t(m->xg[0]), real_t(m->xg[1]));
		d["score"] = Vector2i(m->sc[0], m->sc[1]);
		d["fade"] = m->fade;
		d["view"] = int(m->view);
		d["snap"] = m->snap;
		m->snap = false;
		d["star"] = index(m->star);
		d["pal"] = m->pal ? index(m->pal) : -1;
		d["owner"] = m->B.p ? index(m->B.p) : -1;
		d["own"] = m->own;
		d["play"] = m->playing;
		d["why"] = m->playing ? 0 : m->what;
		d["done"] = m->done;
		d["pause"] = m->ht;
		d["left"] = m->gone;
		d["card"] = m->cardup;
		d["film"] = m->rp;
		d["attack"] = m->A(0);
		d["push"] = Vector2(real_t(m->push[0]), real_t(m->push[1]));
		if (m->lookAt) d["look"] = Vector2(real_t(m->lookAt->first), real_t(m->lookAt->second));
		d["shot"] = Vector4(real_t(m->shot_.x), real_t(m->shot_.z), real_t(m->shot_.a), real_t(m->shot_.t));
		if (m->rp && m->off_.on) d["off"] = Vector3(real_t(m->off_.t), real_t(m->off_.a), real_t(index(m->off_.q)));
		return d;
	}
	int index(const pm::Man *p) const {
		for (size_t i = 0; i < m->G_all.size(); i++)
			if (m->G_all[i] == p) return int(i);
		return -1;
	}
	// one man: where he is, how fast, which way, his number in the squad, what he is doing
	Dictionary man(int i) const {
		const pm::Man *p = m->G_all[at(i)];
		Dictionary d;
		d["at"] = Vector2(real_t(p->M.x), real_t(p->M.z));
		d["speed"] = Vector2(real_t(p->M.vx), real_t(p->M.vz));
		d["yaw"] = p->M.yaw;
		d["id"] = p->id;
		d["num"] = p->num;
		d["off"] = p->off;
		d["act"] = p->M.act ? String(p->M.act->e->k.c_str()) : String();
		return d;
	}
	Vector3 head(int i) const {
		const auto j = m->G_all[at(i)]->M.joint(5);
		return Vector3(real_t(j[0]), real_t(j[1]), real_t(j[2]));
	}
	Array messages() {
		Array a;
		for (const pm::Msg &x : m->out) {
			Dictionary d;
			d["k"] = String(x.k.c_str());
			d["text"] = String(x.text.c_str());
			d["side"] = x.s;
			if (x.k == "talk" || x.k == "skill") {
				d["a"] = x.a;
				d["b"] = x.b;
				d["x"] = x.x;
			}
			if (x.e) {
				d["kind"] = int(x.e->k);
				d["id"] = x.e->id;
				d["by"] = x.e->by;
				d["help"] = x.e->help;
				d["minute"] = x.e->m;
				d["how"] = x.e->how;
			}
			a.push_back(d);
		}
		m->out.clear();
		return a;
	}
	void set_tactic(int s, const Array &v) { tactic_(m->tactic[s], v); }
	void set_calls(int s, const Array &a) {
		pm::Tactic &t = m->tactic[s];
		int *to[13] = {&t.pass, &t.way, &t.ball, &t.stand, &t.shot, &t.loose, &t.range, &t.forwards, &t.shorts, &t.win, &t.tight, &t.backs, &t.trap};
		for (int k = 0; k < 13 && k < a.size(); k++) *to[k] = int(a[k]);
	}
	// for each of the eleven: [what he is asked to do, the number of the man he follows]
	void set_orders(int s, const Array &a) {
		for (int i = 0; i < 11 && i < a.size(); i++) {
			const Array q = a[i];
			m->P[s][i]->duty = int(q[0]);
			m->P[s][i]->prey = int(q[1]);
		}
	}
	void set_corner_man(int s, int right, int id) { m->cornerMan[s][right != 0] = id; }
	void set_formation(int s, const String &f) {
		const std::string n = f.utf8().get_data();
		m->formation[s] = n;
		m->homeAgain(s);
		const auto &p = pm::Match::plan(n);
		for (int i = 0; i < 11; i++) {
			m->P[s][i]->role = m->P[s][i]->i == 0 ? pm::GK : p[i].r;
			m->P[s][i]->side = p[i].side;
			m->P[s][i]->ou = m->P[s][i]->ov = 0;
		}
	}
	// the manager's own formation: for every man his position and where he stands, in percent of the pitch. The role that comes nearest, and how far he is from where it stands
	void set_places(int s, const Array &a) {
		m->formation[s] = "Own";
		m->homeAgain(s);
		int strikers = 0;
		for (int i = 1; i < 11 && i < a.size(); i++) strikers += int(Array(a[i])[0]) == 9;
		int nth = 0;
		for (int i = 1; i < 11 && i < a.size(); i++) {
			const Array q = a[i];
			const int pos = int(q[0]);
			const double x = double(q[1]), y = double(q[2]) - 50;
			const int side = y > 0 ? 1 : -1;
			pm::Role r = pm::CM;
			int d = side;
			double x0 = 58, y0 = 21;
			switch (pos) {
				case 1: case 3: r = x < 38 ? pm::FB : pm::WB; x0 = x < 38 ? 26 : 48; y0 = x < 38 ? 36 : 38; d = pos == 1 ? 1 : -1; break;
				case 2: r = pm::CB; x0 = 22; y0 = 13; if (std::fabs(y) < 6) { d = 0; y0 = 0; } break;
				case 4: r = pm::HM; x0 = 44; y0 = 14; if (std::fabs(y) < 8) { r = pm::DM; d = 0; y0 = 0; } break;
				case 5: break;
				case 6: r = pm::AM; x0 = 64; y0 = 0; d = 0; break;
				case 7: case 8: r = x < 66 ? pm::WM : pm::WG; x0 = x < 66 ? 56 : 80; y0 = x < 66 ? 36 : 35; d = pos == 7 ? 1 : -1; break;
				case 9: r = strikers > 1 && nth++ ? pm::S2 : pm::ST; x0 = 86; y0 = strikers > 1 ? 14 : 0; if (strikers == 1) d = 0; break;
			}
			pm::Man &p = *m->P[s][i];
			if (p.i) p.role = r;
			p.side = d;
			p.ou = pm::cl((x - x0) * .7, -16, 16);
			p.ov = pm::cl((y - d * y0) * .55, -18, 18);
		}
	}
	void change(int s, int slot, const Dictionary &d) {
		m->changes.push_back({s, slot, [d](pm::Man &p) { dress(p, d); }});
	}
	void set_values(int s, int slot, const Dictionary &d) { dress(*m->P[s][slot], d); }
	// a final has been won: this side gets the cup, and its captain is number so and so of the eleven
	void crown(int side, int captain) {
		if (!m || side < 0 || side > 1) return;
		m->crown = side;
		m->chief = std::clamp(captain, 0, 10);
	}
	void end_show() {
		if (m) m->showing = false;
	}
	// 0 dry, 1 wet: the ball runs on, 2 snow: it stops sooner
	void set_ground(int kind) { pm::Match::ground(kind); }
	void set_joy(int kind) { m->glee = kind; }
	void hold_half(bool on) { m->holdHalf = on; }
	// a cup match: "ask" comes at the end, and go_on answers: 0 it is over, 1 extra time, 2 penalties
	void ask_end(bool on) { m->asks = on; }
	void go_on(int how, int winner) {
		m->won = winner;
		m->then_ = how;
		if (how == 1) m->holdHalf = true;
	}
	void no_more(int winner) {
		m->won = winner;
		m->noMore = true;
	}
	Array finish() {
		Array a;
		for (const pm::Event *e : m->finish()) {
			Dictionary d;
			d["kind"] = int(e->k);
			d["side"] = e->s;
			d["id"] = e->id;
			d["minute"] = e->m;
			a.push_back(d);
		}
		return a;
	}
};

// Sets recorded pieces to one sentence. parts: [piece, seconds of silence before it (less than 0: they overlap), pitch, loudness]
// one goal net
class Net : public RefCounted {
	GDCLASS(Net, RefCounted)
	pm::Cloth c;

protected:
	static void _bind_methods() {
		ClassDB::bind_method(D_METHOD("weave", "places", "corners"), &Net::weave);
		ClassDB::bind_method(D_METHOD("step", "from", "to", "side", "dt"), &Net::step);
		ClassDB::bind_method(D_METHOD("still"), &Net::still);
		ClassDB::bind_method(D_METHOD("sheet", "wide", "high"), &Net::sheet);
	}

public:
	void weave(const PackedVector3Array &p, const PackedInt32Array &ix) {
		std::vector<float> v;
		for (int64_t i = 0; i < p.size(); i++) v.push_back(float(p[i].x)), v.push_back(float(p[i].y)), v.push_back(float(p[i].z));
		c.set(v.data(), size_t(p.size()), ix.ptr(), size_t(ix.size()));
	}
	// true while it moves
	bool step(const Vector3 &a, const Vector3 &b, int side, double dt) {
		c.step({float(a.x), float(a.y), float(a.z)}, {float(b.x), float(b.y), float(b.z)}, side, dt);
		return c.moves;
	}
	void still() { c.still(); }
	PackedByteArray sheet(int w, int h) const {
		PackedByteArray o;
		o.resize(int64_t(w) * h * 12);
		if (size_t(w) * size_t(h) < c.of.size()) return PackedByteArray();
		std::memset(o.ptrw(), 0, size_t(o.size()));
		c.write(reinterpret_cast<float *>(o.ptrw()));
		return o;
	}
};
class Speaker : public RefCounted {
	GDCLASS(Speaker, RefCounted)
	pm::Mouth mouth;

protected:
	static void _bind_methods() {
		ClassDB::bind_method(D_METHOD("say", "parts"), &Speaker::say);
		ClassDB::bind_method(D_METHOD("set_early", "samples"), &Speaker::set_early);
	}

public:
	void set_early(int n) { mouth.early = std::max(0, n); }
	PackedByteArray say(const Array &parts) {
		std::vector<float> all;
		for (int i = 0; i < parts.size(); i++) {
			const Array a = parts[i];
			if (a.size() < 4) continue;
			const PackedByteArray b = a[0];
			const double gap = a[1], pitch = a[2];
			const float loud = float(double(a[3]));
			const std::vector<float> x = pm::Mouth::tune(mouth.open(b.ptr(), size_t(b.size())), std::clamp(pitch, .5, 2.0));
			const int64_t at = std::max<int64_t>(0, int64_t(all.size()) + int64_t(gap * pm::Mouth::RATE));
			if (all.size() < size_t(at) + x.size()) all.resize(size_t(at) + x.size(), 0.f);
			for (size_t k = 0; k < x.size(); k++) all[size_t(at) + k] += x[k] * loud;
		}
		PackedByteArray o;
		o.resize(int64_t(all.size()) * 2);
		uint8_t *w = o.ptrw();
		for (size_t k = 0; k < all.size(); k++) {
			float v = all[k];
			const float m = std::fabs(v);
			if (m > .8f) v = std::copysign(.8f + .2f * std::tanh((m - .8f) / .2f), v);
			const int16_t s = int16_t(std::lround(v * 32700.f));
			w[k * 2] = uint8_t(uint16_t(s) & 255);
			w[k * 2 + 1] = uint8_t(uint16_t(s) >> 8);
		}
		return o;
	}
};

static void init_core(ModuleInitializationLevel l) {
	if (l != MODULE_INITIALIZATION_LEVEL_SCENE) return;
	ClassDB::register_class<MatchCore>();
	ClassDB::register_class<Speaker>();
	ClassDB::register_class<Net>();
}
static void end_core(ModuleInitializationLevel) {}

extern "C" GDExtensionBool GDE_EXPORT pmcore_init(GDExtensionInterfaceGetProcAddress get, const GDExtensionClassLibraryPtr lib, GDExtensionInitialization *out) {
	GDExtensionBinding::InitObject o(get, lib, out);
	o.register_initializer(init_core);
	o.register_terminator(end_core);
	o.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);
	return o.init();
}
