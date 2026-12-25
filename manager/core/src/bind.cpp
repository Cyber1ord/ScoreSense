// The door between the engine and the match: the engine asks for a step, gets the men into their places and hears what happened.
#include "match.h"
#include <gdextension_interface.h>
#include <godot_cpp/classes/node3d.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/classes/skeleton3d.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/core/defs.hpp>
#include <godot_cpp/godot.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>
#include <godot_cpp/variant/packed_float32_array.hpp>

using namespace godot;

class MatchCore : public RefCounted {
	GDCLASS(MatchCore, RefCounted)

	static pm::Moves &moves() {
		static pm::Moves m;
		return m;
	}
	std::unique_ptr<pm::Match> m;
	std::vector<Node3D *> body;
	std::vector<Skeleton3D *> bones;
	double left = 0;
	// the last seconds, for a replay: 30 pictures a second, 94 numbers a man and 4 for the ball
	static constexpr int PER = 94, KEEP = 300;
	std::vector<std::vector<float>> film;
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
		p.energy = num(d, "energy", 100);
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
	void record() {
		std::vector<float> f(m->G_all.size() * PER + 4);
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
		film.push_back(std::move(f));
		if (int(film.size()) > KEEP) film.erase(film.begin());
	}
	static void put(Node3D *n, Skeleton3D *s, double x, double z, double yaw, const float *h, const float *q) {
		n->set_transform(Transform3D(Basis(Vector3(0, 1, 0), real_t(yaw)), Vector3(real_t(x), 0, real_t(z))));
		s->set_bone_pose_position(0, Vector3(h[0], h[1], h[2]));
		for (int b = 0; b < pm::NB; b++) s->set_bone_pose_rotation(b, Quaternion(q[b * 4 + 1], q[b * 4 + 2], q[b * 4 + 3], q[b * 4]));
	}

protected:
	static void _bind_methods() {
		ClassDB::bind_static_method("MatchCore", D_METHOD("load_moves", "bytes"), &MatchCore::load_moves);
		ClassDB::bind_method(D_METHOD("start", "seed", "setup"), &MatchCore::start);
		ClassDB::bind_method(D_METHOD("add_event", "kind", "side", "minute", "id"), &MatchCore::add_event);
		ClassDB::bind_method(D_METHOD("open_events"), &MatchCore::open_events);
		ClassDB::bind_method(D_METHOD("step", "dt"), &MatchCore::step);
		ClassDB::bind_method(D_METHOD("bind", "bodies", "skeletons"), &MatchCore::bind);
		ClassDB::bind_method(D_METHOD("place"), &MatchCore::place);
		ClassDB::bind_method(D_METHOD("place_film", "at"), &MatchCore::place_film);
		ClassDB::bind_method(D_METHOD("film_span"), &MatchCore::film_span);
		ClassDB::bind_method(D_METHOD("film_over"), &MatchCore::film_over);
		ClassDB::bind_method(D_METHOD("state"), &MatchCore::state);
		ClassDB::bind_method(D_METHOD("man", "index"), &MatchCore::man);
		ClassDB::bind_method(D_METHOD("head", "index"), &MatchCore::head);
		ClassDB::bind_method(D_METHOD("messages"), &MatchCore::messages);
		ClassDB::bind_method(D_METHOD("set_tactic", "side", "values"), &MatchCore::set_tactic);
		ClassDB::bind_method(D_METHOD("set_formation", "side", "name"), &MatchCore::set_formation);
		ClassDB::bind_method(D_METHOD("change", "side", "slot", "man"), &MatchCore::change);
		ClassDB::bind_method(D_METHOD("set_values", "side", "slot", "man"), &MatchCore::set_values);
		ClassDB::bind_method(D_METHOD("hold_half", "on"), &MatchCore::hold_half);
		ClassDB::bind_method(D_METHOD("finish"), &MatchCore::finish);
	}

public:
	static bool load_moves(const PackedByteArray &b) { return moves().n > 0 || moves().load(b.ptr(), size_t(b.size())); }

	void start(int64_t seed, const Dictionary &d) {
		m = std::make_unique<pm::Match>(moves(), uint32_t(seed));
		film.clear();
		left = 0;
		const Array f = d.get("formations", Array()), sides = d.get("sides", Array()), t = d.get("tactics", Array());
		auto name = [&](int s) { return f.size() > s ? std::string(String(f[s]).utf8().get_data()) : std::string(); };
		m->rate = num(d, "rate", .32);
		m->share = num(d, "share", .5);
		m->live_list = bool(d.get("live", false));
		m->wantReplay = bool(d.get("replay", false));
		m->setup(name(0), name(1));
		for (int s = 0; s < 2; s++) {
			if (t.size() > s) tactic_(m->tactic[s], t[s]);
			if (sides.size() <= s) continue;
			const Array a = sides[s];
			for (int i = 0; i < 11 && i < a.size(); i++) dress(*m->P[s][i], a[i]);
		}
	}
	void add_event(int kind, int side, double minute, int id) { m->addEvent(pm::Kind(kind), side, minute, id); }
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
			m->step(1 / 60.);
			if (++beat % 2 == 0) record();
		}
	}
	void bind(const Array &b, const Array &s) {
		body.clear();
		bones.clear();
		for (int i = 0; i < b.size(); i++) {
			body.push_back(Object::cast_to<Node3D>(b[i]));
			bones.push_back(Object::cast_to<Skeleton3D>(s[i]));
		}
	}
	void place() {
		for (size_t i = 0; i < body.size() && i < m->G_all.size(); i++) {
			const pm::Man *p = m->G_all[i];
			body[i]->set_visible(!p->off);
			if (!p->off) put(body[i], bones[i], p->M.x, p->M.z, p->M.yaw, p->M.h, p->M.q);
		}
	}
	// the film of the last seconds. at = seconds of the match
	Vector3 place_film(double at) {
		if (film.empty()) return Vector3();
		size_t k = 0;
		while (k + 1 < film.size() && film[k + 1].back() <= at) k++;
		const auto &a = film[k], &b = film[std::min(k + 1, film.size() - 1)];
		const float ta = a.back(), tb = b.back(), u = tb > ta ? std::clamp(float((at - ta) / (tb - ta)), 0.f, 1.f) : 0;
		for (size_t i = 0; i < body.size() && i < m->G_all.size(); i++) {
			if (m->G_all[i]->off) continue;
			const float *x = &a[i * PER], *y = &b[i * PER];
			float v[PER];
			for (int j = 0; j < 6; j++) v[j] = x[j] + (y[j] - x[j]) * u;
			v[2] = x[2] + float(pm::wrap(y[2] - x[2])) * u;
			if (std::fabs(y[0] - x[0]) + std::fabs(y[1] - x[1]) > 1.5) v[0] = x[0], v[1] = x[1];
			for (int j = 6; j < PER; j += 4) {
				const float s = pm::qdot(x + j, y + j) < 0 ? -u : u;
				for (int c = 0; c < 4; c++) v[j + c] = x[j + c] * (1 - u) + y[j + c] * s;
				pm::qn(v + j);
			}
			put(body[i], bones[i], v[0], v[1], v[2], v + 3, v + 6);
		}
		const float *p = &a[a.size() - 4], *q = &b[b.size() - 4];
		return Vector3(p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u);
	}
	Vector2 film_span() const { return film.empty() ? Vector2() : Vector2(film.front().back(), film.back().back()); }
	void film_over() {
		m->rp = false;
		film.clear();
	}
	Dictionary state() {
		Dictionary d;
		d["ball"] = Vector3(real_t(m->B.x), real_t(m->B.y), real_t(m->B.z));
		d["speed"] = Vector3(real_t(m->B.vx), real_t(m->B.vy), real_t(m->B.vz));
		d["middle"] = Vector2(real_t(m->bx), real_t(m->bz));
		d["clock"] = m->clock;
		d["time"] = m->time;
		d["half"] = m->half;
		d["score"] = Vector2i(m->sc[0], m->sc[1]);
		d["fade"] = m->fade;
		d["view"] = int(m->view);
		d["snap"] = m->snap;
		m->snap = false;
		d["star"] = index(m->star);
		d["owner"] = m->B.p ? index(m->B.p) : -1;
		d["own"] = m->own;
		d["play"] = m->playing;
		d["done"] = m->done;
		d["pause"] = m->ht;
		d["card"] = m->cardup;
		d["film"] = m->rp;
		d["attack"] = m->A(0);
		d["push"] = Vector2(real_t(m->push[0]), real_t(m->push[1]));
		if (m->lookAt) d["look"] = Vector2(real_t(m->lookAt->first), real_t(m->lookAt->second));
		d["shot"] = Vector4(real_t(m->shot_.x), real_t(m->shot_.z), real_t(m->shot_.a), real_t(m->shot_.t));
		for (int g = 0; g < 2; g++)
			if (m->nets[g]) {
				d[g ? "net1" : "net0"] = Vector3(real_t(m->nets[g]->y), real_t(m->nets[g]->z), real_t(m->nets[g]->a));
				m->nets[g].reset();
			}
		return d;
	}
	int index(const pm::Man *p) const {
		for (size_t i = 0; i < m->G_all.size(); i++)
			if (m->G_all[i] == p) return int(i);
		return -1;
	}
	// one man: where he is, how fast, which way, his number in the squad, what he is doing
	Dictionary man(int i) const {
		const pm::Man *p = m->G_all[size_t(i)];
		Dictionary d;
		d["at"] = Vector2(real_t(p->M.x), real_t(p->M.z));
		d["speed"] = Vector2(real_t(p->M.vx), real_t(p->M.vz));
		d["yaw"] = p->M.yaw;
		d["id"] = p->id;
		d["off"] = p->off;
		d["act"] = p->M.act ? String(p->M.act->e->k.c_str()) : String();
		return d;
	}
	Vector3 head(int i) const {
		const auto j = m->G_all[size_t(i)]->M.joint(5);
		return Vector3(real_t(j[0]), real_t(j[1]), real_t(j[2]));
	}
	Array messages() {
		Array a;
		for (const pm::Msg &x : m->out) {
			Dictionary d;
			d["k"] = String(x.k.c_str());
			d["text"] = String(x.text.c_str());
			d["side"] = x.s;
			if (x.e) {
				d["kind"] = int(x.e->k);
				d["id"] = x.e->id;
				d["by"] = x.e->by;
				d["help"] = x.e->help;
				d["minute"] = x.e->m;
			}
			a.push_back(d);
		}
		m->out.clear();
		return a;
	}
	void set_tactic(int s, const Array &v) { tactic_(m->tactic[s], v); }
	void set_formation(int s, const String &f) {
		const std::string n = f.utf8().get_data();
		m->formation[s] = n;
		const auto &p = pm::Match::plan(n);
		for (int i = 0; i < 11; i++) {
			m->P[s][i]->role = m->P[s][i]->i == 0 ? pm::GK : p[i].r;
			m->P[s][i]->side = p[i].side;
		}
	}
	void change(int s, int slot, const Dictionary &d) {
		m->changes.push_back({s, slot, [d](pm::Man &p) { dress(p, d); }});
	}
	void set_values(int s, int slot, const Dictionary &d) { dress(*m->P[s][slot], d); }
	void hold_half(bool on) { m->holdHalf = on; }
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

static void init_core(ModuleInitializationLevel l) {
	if (l == MODULE_INITIALIZATION_LEVEL_SCENE) ClassDB::register_class<MatchCore>();
}
static void end_core(ModuleInitializationLevel) {}

extern "C" GDExtensionBool GDE_EXPORT pmcore_init(GDExtensionInterfaceGetProcAddress get, const GDExtensionClassLibraryPtr lib, GDExtensionInitialization *out) {
	GDExtensionBinding::InitObject o(get, lib, out);
	o.register_initializer(init_core);
	o.register_terminator(end_core);
	o.set_minimum_library_initialization_level(MODULE_INITIALIZATION_LEVEL_SCENE);
	return o.init();
}
