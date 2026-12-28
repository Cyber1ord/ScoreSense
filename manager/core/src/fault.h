#pragma once
// If the app breaks, this writes down where, before it closes: the kind of fault, the library and the place in it, and who had called it.
// The next start shows it. Nothing here asks for memory: at that moment nothing can be trusted any more
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#ifndef _WIN32
#include <csignal>
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#ifdef __APPLE__ // the same things, under Apple's names
#include <TargetConditionals.h>
#include <mach/mach.h>
#include <pthread.h>
#include <sys/ucontext.h>
#if TARGET_OS_IPHONE
#include <os/proc.h>
#endif
#else
#include <sys/prctl.h>
#include <ucontext.h>
#endif
#endif

namespace fault {
static char path[512] = "";
#ifndef _WIN32
static const int KINDS[] = {SIGSEGV, SIGABRT, SIGBUS, SIGILL, SIGFPE, SIGTRAP};
static struct sigaction before[6];
static volatile sig_atomic_t busy = 0;
static volatile sig_atomic_t leaving = 0; // everything is saved and the game is closing: what breaks now, while the engine tidies up, hurts nobody

static void put(int f, const char *s) {
	if (write(f, s, strlen(s)) < 0) return;
}
static void hex(int f, uintptr_t v) {
	char b[20];
	int n = 19;
	b[n] = 0;
	do {
		b[--n] = "0123456789abcdef"[v & 15];
		v >>= 4;
	} while (v && n > 0);
	put(f, b + n);
}
// "libGLES_mali.so+1a2b3c name"
static void place(int f, uintptr_t pc) {
	Dl_info d;
	if (dladdr(reinterpret_cast<void *>(pc), &d) && d.dli_fname) {
		const char *n = strrchr(d.dli_fname, '/');
		put(f, n ? n + 1 : d.dli_fname);
		put(f, "+");
		hex(f, pc - reinterpret_cast<uintptr_t>(d.dli_fbase));
		if (d.dli_sname) {
			put(f, " ");
			char s[41];
			strncpy(s, d.dli_sname, 40);
			s[40] = 0;
			put(f, s);
		}
	} else
		hex(f, pc);
	put(f, "\n");
}
static void caught(int sig, siginfo_t *i, void *c) {
	if (leaving) _exit(0);
	int k = 0;
	while (k < 5 && KINDS[k] != sig) k++;
	if (!busy) {
		busy = 1;
		const int f = open(path, O_CREAT | O_WRONLY | O_TRUNC, 0600);
		if (f >= 0) {
			char name[64] = "";
#ifdef __APPLE__
			pthread_getname_np(pthread_self(), name, sizeof(name));
#else
			prctl(PR_GET_NAME, name, 0, 0, 0);
#endif
			put(f, sig == SIGSEGV ? "SEGV" : sig == SIGABRT ? "ABRT" : sig == SIGBUS ? "BUS" : sig == SIGILL ? "ILL" : sig == SIGFPE ? "FPE" : "TRAP");
			put(f, " at ");
			hex(f, reinterpret_cast<uintptr_t>(i->si_addr));
			put(f, " in ");
			put(f, name);
			put(f, "\n");
			const ucontext_t *u = static_cast<const ucontext_t *>(c);
			uintptr_t pc = 0, lr = 0, fp = 0, sp = 0;
#if defined(__APPLE__) && defined(__aarch64__)
			pc = uintptr_t(arm_thread_state64_get_pc(u->uc_mcontext->__ss));
			lr = uintptr_t(arm_thread_state64_get_lr(u->uc_mcontext->__ss));
			fp = uintptr_t(arm_thread_state64_get_fp(u->uc_mcontext->__ss));
			sp = uintptr_t(arm_thread_state64_get_sp(u->uc_mcontext->__ss));
#elif defined(__APPLE__)
			(void)u;
#elif defined(__aarch64__)
			pc = u->uc_mcontext.pc;
			lr = u->uc_mcontext.regs[30];
			fp = u->uc_mcontext.regs[29];
			sp = u->uc_mcontext.sp;
#elif defined(__x86_64__)
			pc = uintptr_t(u->uc_mcontext.gregs[REG_RIP]);
			fp = uintptr_t(u->uc_mcontext.gregs[REG_RBP]);
			sp = uintptr_t(u->uc_mcontext.gregs[REG_RSP]);
#endif
			place(f, pc);
			if (lr) place(f, lr);
			// from frame to frame, only upwards and never far: the stack of a thread is one piece
			for (int n = 0; n < 14 && fp > sp && fp - sp < (1u << 20) && !(fp & 7); n++) {
				const uintptr_t *q = reinterpret_cast<const uintptr_t *>(fp);
				if (q[1] < 4096) break;
				if (q[1] != lr) place(f, q[1]);
				if (q[0] <= fp) break;
				fp = q[0];
			}
			fsync(f);
			close(f);
		}
	}
	sigaction(sig, &before[k], nullptr); // and now what would have happened anyway
	if (sig == SIGABRT || i->si_code <= 0) raise(sig);
}
#endif
static bool watch(const char *file) {
#ifndef _WIN32
	leaving = 0;
	static bool on = false;
	strncpy(path, file, sizeof(path) - 1);
	if (on) return true;
	on = true;
	static char stack[65536];
	stack_t s = {};
	s.ss_sp = stack;
	s.ss_size = sizeof(stack);
	stack_t old = {};
	if (sigaltstack(nullptr, &old) == 0 && (old.ss_flags & SS_DISABLE)) sigaltstack(&s, nullptr);
	for (int k = 0; k < 6; k++) {
		struct sigaction a = {};
		a.sa_sigaction = caught;
		a.sa_flags = SA_SIGINFO | SA_ONSTACK;
		sigemptyset(&a.sa_mask);
		sigaction(KINDS[k], &a, &before[k]);
	}
	return true;
#else
	return false;
#endif
}
static void leave() {
#ifndef _WIN32
	leaving = 1;
#endif
}
// megabytes the app holds, and megabytes the phone still has
static void memory(int out[2]) {
	out[0] = out[1] = -1;
#ifdef __APPLE__
	task_vm_info_data_t v = {};
	mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
	if (task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&v), &n) == KERN_SUCCESS) out[0] = int(v.phys_footprint / 1048576);
#if TARGET_OS_IPHONE
	out[1] = int(os_proc_available_memory() / 1048576); // what this app may still take before the phone closes it
#endif
#else
	if (FILE *f = fopen("/proc/self/status", "r")) {
		char l[160];
		while (fgets(l, sizeof(l), f))
			if (!strncmp(l, "VmRSS:", 6)) out[0] = atoi(l + 6) / 1024;
		fclose(f);
	}
	if (FILE *f = fopen("/proc/meminfo", "r")) {
		char l[160];
		while (fgets(l, sizeof(l), f))
			if (!strncmp(l, "MemAvailable:", 13)) out[1] = atoi(l + 13) / 1024;
		fclose(f);
	}
#endif
}
} // namespace fault
