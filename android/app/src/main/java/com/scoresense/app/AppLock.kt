package com.scoresense.app

import android.app.AlertDialog
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.GridLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import org.json.JSONObject
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec

/**
 * ProofPick's own lock: a PIN (4 to 6 digits) with fingerprint as the quick way in, and a recovery code shown once.
 * Only salted hashes are kept, in the app's private storage; the PIN itself is never written down.
 * After 5 wrong tries the lock makes you wait (30 seconds, doubling each further 5 tries, at most an hour).
 */
class AppLock(private val act: FragmentActivity, private val host: FrameLayout) {
    private val prefs = act.getSharedPreferences("applock", Context.MODE_PRIVATE)
    private var overlay: View? = null
    private var cancel: (() -> Unit)? = null
    private var leftAt = 0L
    private var locked = false
    private var biometricBusy = false

    fun enabled(): Boolean = prefs.getBoolean("on", false) && prefs.getString("hash", null) != null
    fun fingerprintOn(): Boolean = prefs.getBoolean("fp", true)
    fun timeoutMs(): Long = prefs.getLong("timeout", 60_000L)
    fun showing(): Boolean = overlay != null
    fun cancellable(): Boolean = cancel != null

    fun backPressed() { cancel?.invoke() }

    fun stateJson(): String {
        val ok = BiometricManager.from(act).canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_WEAK) == BiometricManager.BIOMETRIC_SUCCESS
        return JSONObject().put("on", enabled()).put("fp", fingerprintOn()).put("timeout", timeoutMs()).put("bio", ok).toString()
    }

    fun setFingerprint(on: Boolean) { prefs.edit().putBoolean("fp", on).apply() }
    fun setTimeout(ms: Long) { prefs.edit().putLong("timeout", ms).apply() }

    // ------------------------------------------------------------------ life cycle (called by the activity)
    fun onCreate() { if (enabled()) { locked = true; showUnlock() } }
    fun onStop() { leftAt = System.currentTimeMillis() }
    fun onStart() {
        if (enabled() && !locked && leftAt != 0L && System.currentTimeMillis() - leftAt >= timeoutMs()) locked = true
        if (enabled() && locked && overlay == null) showUnlock()
    }

    // ------------------------------------------------------------------ hashing
    private fun hash(secret: String, salt: ByteArray): ByteArray =
        SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(PBEKeySpec(secret.toCharArray(), salt, 100_000, 256)).encoded

    private fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it) }
    private fun unhex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }

    private fun store(prefix: String, secret: String) {
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        prefs.edit().putString("${prefix}salt", hex(salt)).putString("${prefix}hash", hex(hash(secret, salt))).apply()
    }

    private fun matches(prefix: String, secret: String): Boolean {
        val s = prefs.getString("${prefix}salt", null) ?: return false
        val h = prefs.getString("${prefix}hash", null) ?: return false
        return MessageDigest.isEqual(hash(secret, unhex(s)), unhex(h))
    }

    private fun waitLeft(): Long = Math.max(0L, prefs.getLong("until", 0L) - System.currentTimeMillis())

    /** True when the secret is right. A wrong one counts towards the waiting time. */
    private fun check(prefix: String, secret: String): Boolean {
        if (waitLeft() > 0) return false
        if (matches(prefix, secret)) { prefs.edit().putInt("fails", 0).putLong("until", 0L).apply(); return true }
        val fails = prefs.getInt("fails", 0) + 1
        val e = prefs.edit().putInt("fails", fails)
        if (fails % 5 == 0) e.putLong("until", System.currentTimeMillis() + Math.min(3_600_000L, 30_000L shl Math.min(7, fails / 5 - 1)))
        e.apply()
        return false
    }

    private fun newRecoveryCode(): String {
        val letters = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        val r = SecureRandom()
        return (0 until 12).map { letters[r.nextInt(letters.length)] }.joinToString("")
    }

    private fun normalise(code: String) = code.uppercase().filter { it.isLetterOrDigit() }

    // ------------------------------------------------------------------ screens
    private fun dp(v: Int) = (v * act.resources.displayMetrics.density).toInt()

    private fun hide() {
        overlay?.let { host.removeView(it) }
        overlay = null
        cancel = null
    }

    private class Pad(val view: View, val title: TextView, val note: TextView, val dots: TextView, val extra: LinearLayout)

    /** One PIN screen. onEntered gets the digits. */
    private fun buildPad(title: String, note: String, autoLen: Int, onEntered: (String) -> Boolean, allowCancel: Boolean): Pad {
        val col = LinearLayout(act)
        col.orientation = LinearLayout.VERTICAL
        col.gravity = Gravity.CENTER_HORIZONTAL
        col.setBackgroundColor(Color.parseColor("#0b1117"))
        col.setPadding(dp(24), dp(40), dp(24), dp(20))
        col.isClickable = true
        val logo = ImageView(act)
        logo.setImageResource(R.mipmap.ic_launcher)
        col.addView(logo, LinearLayout.LayoutParams(dp(88), dp(88)))
        fun text(s: String, size: Float, color: String, bold: Boolean = false) = TextView(act).apply {
            this.text = s; textSize = size; setTextColor(Color.parseColor(color)); gravity = Gravity.CENTER
            if (bold) setTypeface(typeface, Typeface.BOLD)
        }
        val t = text(title, 22f, "#f2f5f7", true)
        t.setPadding(0, dp(12), 0, dp(4))
        col.addView(t)
        val n = text(note, 14f, "#9fb0bc")
        n.minLines = 2
        col.addView(n)
        val dots = text("", 26f, "#1fa89a")
        dots.setPadding(0, dp(10), 0, dp(10))
        col.addView(dots)
        val entered = StringBuilder()
        fun refresh() {
            dots.text = if (entered.isEmpty()) " " else "●".repeat(entered.length)
        }
        refresh()
        fun submit() {
            if (entered.length < 4) { n.text = "Use at least 4 digits."; return }
            val pin = entered.toString()
            entered.clear(); refresh()
            if (!onEntered(pin)) { /* the caller shows the reason */ }
        }
        val grid = GridLayout(act)
        grid.columnCount = 3
        val keys = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK")
        for (k in keys) {
            val b = Button(act)
            b.text = k
            b.textSize = 22f
            b.setTextColor(Color.parseColor("#f2f5f7"))
            b.setBackgroundColor(Color.parseColor("#1c2a35"))
            b.setOnClickListener {
                when (k) {
                    "⌫" -> if (entered.isNotEmpty()) entered.deleteCharAt(entered.length - 1)
                    "OK" -> { submit(); return@setOnClickListener }
                    else -> if (entered.length < 6) entered.append(k)
                }
                refresh()
                if (k != "⌫" && autoLen > 0 && entered.length == autoLen) submit()
            }
            val lp = GridLayout.LayoutParams()
            lp.width = dp(92); lp.height = dp(62)
            lp.setMargins(dp(6), dp(6), dp(6), dp(6))
            grid.addView(b, lp)
        }
        col.addView(grid)
        val extra = LinearLayout(act)
        extra.orientation = LinearLayout.VERTICAL
        extra.gravity = Gravity.CENTER_HORIZONTAL
        col.addView(extra)
        if (allowCancel) {
            val c = Button(act)
            c.text = "Cancel"
            c.setOnClickListener { cancel?.invoke() }
            extra.addView(c)
        }
        return Pad(col, t, n, dots, extra)
    }

    private fun put(view: View) {
        overlay?.let { host.removeView(it) }
        host.addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        overlay = view
    }

    private fun waitNote(): String? {
        val s = (waitLeft() + 999) / 1000
        return if (s > 0) "Too many wrong tries. Wait $s seconds." else null
    }

    fun showUnlock() {
        val len = prefs.getInt("len", 0)
        lateinit var pad: Pad
        pad = buildPad("Enter your PIN", waitNote() ?: "Or touch the fingerprint sensor.", len, { pin ->
            if (waitLeft() > 0) { pad.note.text = waitNote(); false }
            else if (check("", pin)) { locked = false; hide(); true }
            else { pad.note.text = waitNote() ?: "Wrong PIN."; false }
        }, false)
        val forgot = TextView(act)
        forgot.text = "Forgot PIN? Use recovery code"
        forgot.setTextColor(Color.parseColor("#1fa89a"))
        forgot.setPadding(0, dp(10), 0, dp(4))
        forgot.setOnClickListener { askRecovery { setupFlow(false) { locked = false; hide() } } }
        pad.extra.addView(forgot)
        if (enabled() && fingerprintOn()) {
            val fp = TextView(act)
            fp.text = "Use fingerprint"
            fp.setTextColor(Color.parseColor("#f29a2e"))
            fp.setPadding(0, dp(10), 0, dp(4))
            fp.setOnClickListener { fingerprint() }
            pad.extra.addView(fp)
        }
        put(pad.view)
        cancel = null
        if (fingerprintOn()) pad.view.post { fingerprint() }
    }

    private fun fingerprint() {
        if (biometricBusy || !enabled() || !fingerprintOn()) return
        if (BiometricManager.from(act).canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_WEAK) != BiometricManager.BIOMETRIC_SUCCESS) return
        biometricBusy = true
        val prompt = BiometricPrompt(act, ContextCompat.getMainExecutor(act), object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                biometricBusy = false
                locked = false
                hide()
            }
            override fun onAuthenticationError(errorCode: Int, errString: CharSequence) { biometricBusy = false }
        })
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Unlock ProofPick")
            .setNegativeButtonText("Use PIN")
            .setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_WEAK)
            .build()
        prompt.authenticate(info)
    }

    /** Asks for the recovery code; on the right one, runs onOk. */
    private fun askRecovery(onOk: () -> Unit) {
        val box = EditText(act)
        box.hint = "XXXX-XXXX-XXXX"
        box.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        AlertDialog.Builder(act)
            .setTitle("Recovery code")
            .setMessage(waitNote() ?: "Type the 12-character code you were shown when you set the PIN.")
            .setView(box)
            .setPositiveButton("Continue") { _, _ ->
                if (waitLeft() == 0L && check("rec_", normalise(box.text.toString()))) onOk()
                else AlertDialog.Builder(act).setMessage(waitNote() ?: "That code is not right.").setPositiveButton("OK", null).show()
            }
            .setNegativeButton("Cancel", null)
            .show()
    }

    /** Choose a PIN, confirm it, then show a new recovery code. */
    fun setupFlow(allowCancel: Boolean, done: () -> Unit) {
        var first: String? = null
        lateinit var pad: Pad
        pad = buildPad("Choose a PIN", "4 to 6 digits, then press OK.", 0, { pin ->
            val f = first
            if (f == null) {
                first = pin
                pad.title.text = "Enter it again"
                pad.note.text = "Type the same PIN to confirm."
                true
            } else if (f == pin) {
                store("", pin)
                val code = newRecoveryCode()
                store("rec_", code)
                prefs.edit().putBoolean("on", true).putInt("len", pin.length).putInt("fails", 0).putLong("until", 0L).apply()
                hide()
                showRecoveryCode(code)
                done()
                true
            } else {
                first = null
                pad.title.text = "Choose a PIN"
                pad.note.text = "The two PINs were different. Start again."
                false
            }
        }, allowCancel)
        put(pad.view)
        cancel = if (allowCancel) ({ hide() }) else null
    }

    private fun showRecoveryCode(code: String) {
        val shown = code.chunked(4).joinToString("-")
        AlertDialog.Builder(act)
            .setTitle("Your recovery code")
            .setMessage("$shown\n\nWrite this down and keep it somewhere safe. It is shown only once. If you forget your PIN it is the only way back in without erasing the app's data.")
            .setCancelable(false)
            .setPositiveButton("I have written it down", null)
            .show()
    }

    /** Asks for the current PIN; on success runs onOk. Used before changing or removing the lock. */
    private fun verify(onOk: () -> Unit) {
        lateinit var pad: Pad
        pad = buildPad("Enter your PIN", waitNote() ?: "Confirm it is you.", prefs.getInt("len", 0), { pin ->
            if (waitLeft() > 0) { pad.note.text = waitNote(); false }
            else if (check("", pin)) { hide(); onOk(); true }
            else { pad.note.text = waitNote() ?: "Wrong PIN."; false }
        }, true)
        put(pad.view)
        cancel = { hide() }
    }

    // ------------------------------------------------------------------ what the Settings card asks for
    fun startSetup(changed: () -> Unit) { setupFlow(true) { changed() } }
    fun startChange(changed: () -> Unit) { verify { setupFlow(true) { changed() } } }
    fun startDisable(changed: () -> Unit) {
        verify {
            prefs.edit().putBoolean("on", false).remove("hash").remove("salt").remove("rec_hash").remove("rec_salt").remove("len").apply()
            changed()
        }
    }
}
