package com.scoresense.app

import android.app.Activity
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** The picker's menu: today's shuffle count, the total odds and number of games, and every set each shuffle made today. */
class PickerMenuActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        build()
    }

    override fun onResume() {
        super.onResume()
        build()
    }

    private fun label(text: String, size: Float, color: Int, bold: Boolean = false): TextView {
        val t = TextView(this)
        t.text = text
        t.textSize = size
        t.setTextColor(color)
        if (bold) t.setTypeface(t.typeface, android.graphics.Typeface.BOLD)
        return t
    }

    private fun why(w: String): String = when (w) {
        "shuffle" -> "Shuffle"
        "settings" -> "Settings changed"
        "game started" -> "Replaced: a game had started"
        else -> "First pick"
    }

    private fun build() {
        val d = resources.displayMetrics.density
        val pad = (16 * d).toInt()
        val text = getColor(R.color.wc_text)
        val sub = getColor(R.color.wc_sub)
        val accent = getColor(R.color.wc_accent)
        val green = getColor(R.color.wc_odds)
        val p = PickerWidget.prefs(this)

        val scroll = ScrollView(this)
        scroll.setBackgroundColor(getColor(R.color.menu_bg))
        val box = LinearLayout(this)
        box.orientation = LinearLayout.VERTICAL
        box.setPadding(pad, pad * 2, pad, pad * 2)
        scroll.addView(box)

        box.addView(label("Shuffle picks", 22f, text, true))
        box.addView(label("Shuffled " + PickerWidget.shuffleCount(this) + " times today · the list starts again every new day", 12f, sub))

        val l1 = label("Total odds I want", 12f, sub)
        l1.setPadding(0, pad, 0, 0)
        box.addView(l1)
        val target = EditText(this)
        target.inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        target.setText(p.getString("target", "5.00"))
        target.setTextColor(text)
        box.addView(target)

        box.addView(label("Number of games", 12f, sub))
        val count = EditText(this)
        count.inputType = InputType.TYPE_CLASS_NUMBER
        count.setText(p.getInt("count", 4).toString())
        count.setTextColor(text)
        box.addView(count)

        val buttons = LinearLayout(this)
        buttons.orientation = LinearLayout.HORIZONTAL
        val save = Button(this)
        save.text = "Save and pick"
        save.setOnClickListener {
            val t = target.text.toString().trim().toDoubleOrNull()
            val n = count.text.toString().trim().toIntOrNull()
            if (t == null || t <= 1.0 || t > 1000.0) {
                Toast.makeText(this, "Enter total odds above 1.00", Toast.LENGTH_SHORT).show()
            } else if (n == null || n < 1 || n > 12) {
                Toast.makeText(this, "Enter 1 to 12 games", Toast.LENGTH_SHORT).show()
            } else {
                p.edit().putString("target", String.format(Locale.US, "%.2f", t)).putInt("count", n).apply()
                PickerWidget.reshuffle(this, "settings")
                PickerWidget.refreshAll(this)
                build()
            }
        }
        val shuffle = Button(this)
        shuffle.text = "Shuffle now"
        shuffle.setOnClickListener {
            PickerWidget.reshuffle(this, "shuffle")
            PickerWidget.refreshAll(this)
            build()
        }
        buttons.addView(save, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        buttons.addView(shuffle, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        box.addView(buttons)

        val sets = PickerWidget.history(this).getJSONArray("shuffles")
        val head = label("Sets made today", 16f, text, true)
        head.setPadding(0, pad, 0, pad / 2)
        box.addView(head)
        if (sets.length() == 0) box.addView(label("Nothing yet today. Press Shuffle on the widget.", 13f, sub))
        val now = System.currentTimeMillis()
        val clock = SimpleDateFormat("HH:mm", Locale.getDefault())
        for (i in sets.length() - 1 downTo 0) {
            val s = sets.getJSONObject(i)
            val card = LinearLayout(this)
            card.orientation = LinearLayout.VERTICAL
            val bg = GradientDrawable()
            bg.setColor(getColor(R.color.menu_card))
            bg.cornerRadius = 12 * d
            card.background = bg
            card.setPadding(pad, pad / 2, pad, pad / 2)
            card.addView(label("#" + (i + 1) + " · " + s.optString("time") + " · " + why(s.optString("why")), 11f, sub))
            card.addView(
                label(
                    "Total " + String.format(Locale.US, "%.2f", s.optDouble("total")) + " · " +
                        String.format(Locale.US, "%.0f", s.optDouble("chance") * 100) + "% all win" +
                        (if (s.has("ev")) " · back " + String.format(Locale.US, "%.0f", s.optDouble("ev") * 100) + "% of stake" else ""), 13f, accent, true
                )
            )
            val picks = s.getJSONArray("picks")
            for (j in 0 until picks.length()) {
                val g = picks.getJSONObject(j)
                val k = g.optLong("k")
                val started = k <= now
                val line = LinearLayout(this)
                line.orientation = LinearLayout.HORIZONTAL
                val name = label(g.optString("team") + "  (" + g.optString("letter") + ", " +
                    String.format(Locale.US, "%.0f", g.optDouble("p") * 100) + "%, " + clock.format(Date(k)) + ")" +
                    (if (g.optString("lg").isEmpty()) "" else " · " + g.optString("lg")) +
                    (if (started) "  started" else ""), 12f, if (started) sub else text)
                val odds = label(String.format(Locale.US, "%.2f", g.optDouble("odds")), 12f, green, true)
                line.addView(name, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
                line.addView(odds)
                card.addView(line)
            }
            val lp = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            lp.bottomMargin = pad / 2
            box.addView(card, lp)
        }
        setContentView(scroll)
    }
}
