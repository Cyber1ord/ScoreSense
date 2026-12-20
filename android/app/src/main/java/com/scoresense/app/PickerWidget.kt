package com.scoresense.app

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.view.View
import android.widget.RemoteViews
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.Random

/** Home-screen picker: you set a total price and a number of games; it picks that many random games (grade A to C) from the app's list. */
class PickerWidget : AppWidgetProvider() {

    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        for (id in ids) draw(context, manager, id)
    }

    override fun onReceive(context: Context, intent: Intent) {
        super.onReceive(context, intent)
        when (intent.action) {
            ACTION_SHUFFLE -> { reshuffle(context, "shuffle"); refreshAll(context) }
            ACTION_SLIP -> openSlip(context)
            ACTION_TOGGLE -> {
                val p = prefs(context)
                p.edit().putBoolean("open", !p.getBoolean("open", true)).apply()
                refreshAll(context)
            }
            ACTION_ODDS_UP, ACTION_ODDS_DOWN, ACTION_GAMES_UP, ACTION_GAMES_DOWN -> {
                change(context, intent.action ?: "")
                reshuffle(context, "settings")
                refreshAll(context)
            }
        }
    }

    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, newOptions: android.os.Bundle) {
        draw(context, manager, id)
    }

    companion object {
        const val ACTION_SHUFFLE = "com.scoresense.app.PICKER_SHUFFLE"
        const val ACTION_SLIP = "com.scoresense.app.PICKER_SLIP"
        const val ACTION_TOGGLE = "com.scoresense.app.PICKER_TOGGLE"
        const val ACTION_ODDS_UP = "com.scoresense.app.PICKER_ODDS_UP"
        const val ACTION_ODDS_DOWN = "com.scoresense.app.PICKER_ODDS_DOWN"
        const val ACTION_GAMES_UP = "com.scoresense.app.PICKER_GAMES_UP"
        const val ACTION_GAMES_DOWN = "com.scoresense.app.PICKER_GAMES_DOWN"
        private const val ROW_DP = 18
        private const val CHROME_DP = 52
        private const val SETTINGS_DP = 84
        private const val PREFS = "picker"

        fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

        fun refreshAll(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, PickerWidget::class.java))
            for (id in ids) draw(context, manager, id)
        }

        private fun today(): String = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date())

        /** Today's shuffles. A new day starts an empty list. */
        fun history(context: Context): JSONObject {
            val raw = prefs(context).getString("history", "") ?: ""
            try {
                if (raw.isNotEmpty()) {
                    val h = JSONObject(raw)
                    if (h.optString("day") == today()) return h
                }
            } catch (e: Exception) {
            }
            return JSONObject().put("day", today()).put("shuffles", JSONArray())
        }

        private fun legJson(l: Picker.Leg): JSONObject =
            JSONObject().put("sport", l.sport).put("d", l.d).put("h", l.h).put("a", l.a)
                .put("team", l.team).put("label", l.label).put("odds", l.odds).put("letter", l.letter)
                .put("p", l.p).put("k", l.k).put("lg", l.lg)

        private fun record(context: Context, legs: List<Picker.Leg>, why: String) {
            val h = history(context)
            val list = h.getJSONArray("shuffles")
            val picks = JSONArray()
            for (l in legs) picks.put(legJson(l))
            val entry = JSONObject()
                .put("time", SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date()))
                .put("why", why)
                .put("total", Picker.total(legs))
                .put("chance", Picker.chance(legs))
                .put("ev", Picker.ev(legs))
                .put("picks", picks)
            val keep = JSONArray()
            val from = if (list.length() >= 150) list.length() - 149 else 0
            for (i in from until list.length()) keep.put(list.get(i))
            keep.put(entry)
            h.put("shuffles", keep)
            prefs(context).edit().putString("history", h.toString()).apply()
            saveForApp(context, h.optString("day"), entry)
        }

        /** One line per set in widget_shuffles.jsonl: the app reads it into its shuffle log (scored when the games finish). Old lines are trimmed. */
        private fun saveForApp(context: Context, day: String, entry: JSONObject) {
            try {
                val f = File(context.filesDir, "widget_shuffles.jsonl")
                if (f.exists() && f.length() > 300000) {
                    val keep = f.readLines().takeLast(500)
                    f.writeText(keep.joinToString("\n") + "\n")
                }
                val line = JSONObject(entry.toString()).put("day", day)
                f.appendText(line.toString() + "\n")
            } catch (e: Exception) {
            }
        }

        /** Picks a new set with the saved total and number of games (games already started are never used) and writes it into today's history. why: shuffle, settings, game started. */
        fun reshuffle(context: Context, why: String = "shuffle") {
            val p = prefs(context)
            val target = p.getString("target", "5.00")?.toDoubleOrNull() ?: 5.0
            val count = p.getInt("count", 4)
            val file = File(context.filesDir, "widget.json")
            var pool: List<Picker.Leg> = emptyList()
            try {
                if (file.exists()) pool = Picker.parse(JSONObject(file.readText()).optJSONArray("pool") ?: JSONArray())
            } catch (e: Exception) {
                pool = emptyList()
            }
            val res = Picker.pick(pool, target, count, Random(), System.currentTimeMillis())
            val edit = p.edit()
            if (res == null) {
                edit.putString("picks", "")
                edit.putString("msg", if (pool.isEmpty()) "Open ProofPick once to load games" else "Not enough different leagues left to pick " + count + " games")
                edit.apply()
            } else {
                val arr = JSONArray()
                for (l in res.legs) arr.put(legJson(l))
                edit.putString("picks", arr.toString())
                edit.putString("msg", if (res.close) "" else "Nearest I could find to " + String.format(Locale.US, "%.2f", target))
                edit.apply()
                record(context, res.legs, why)
            }
        }

        /** Today's count of presses of the Shuffle button. */
        fun shuffleCount(context: Context): Int {
            val list = history(context).getJSONArray("shuffles")
            var n = 0
            for (i in 0 until list.length()) if (list.getJSONObject(i).optString("why") == "shuffle") n++
            return n
        }

        private fun step(t: Double): Double = if (t < 10.0) 0.5 else if (t < 50.0) 2.0 else 10.0

        /** The + and - buttons on the widget: total odds in steps of 0.50 (bigger above 10), games 1 to 12. */
        private fun change(context: Context, action: String) {
            val p = prefs(context)
            var t = p.getString("target", "5.00")?.toDoubleOrNull() ?: 5.0
            var n = p.getInt("count", 4)
            when (action) {
                ACTION_ODDS_UP -> t += step(t)
                ACTION_ODDS_DOWN -> t -= step(t - 0.01)
                ACTION_GAMES_UP -> n += 1
                ACTION_GAMES_DOWN -> n -= 1
            }
            if (t < 1.5) t = 1.5
            if (t > 1000.0) t = 1000.0
            if (n < 1) n = 1
            if (n > 12) n = 12
            p.edit().putString("target", String.format(Locale.US, "%.2f", t)).putInt("count", n).apply()
        }

        private fun openSlip(context: Context) {
            val raw = prefs(context).getString("picks", "") ?: ""
            if (raw.isEmpty()) return
            val picks = JSONArray(raw)
            val out = JSONArray()
            for (i in 0 until picks.length()) {
                val o = picks.getJSONObject(i)
                out.put(
                    JSONObject().put("sport", o.optString("sport")).put("d", o.optString("d"))
                        .put("h", o.optString("h")).put("a", o.optString("a")).put("label", o.optString("label"))
                )
            }
            File(context.filesDir, "widget_slip.json").writeText(out.toString())
            val i = Intent(context, MainActivity::class.java)
            i.putExtra("slip", true)
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(i)
        }

        private fun broadcast(context: Context, action: String, code: Int): PendingIntent {
            val i = Intent(context, PickerWidget::class.java)
            i.action = action
            return PendingIntent.getBroadcast(context, code, i, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        }

        private fun legRow(context: Context, l: Picker.Leg): RemoteViews {
            val row = RemoteViews(context.packageName, R.layout.widget_row)
            row.setTextViewText(R.id.team, l.team)
            row.setTextViewText(R.id.odds, String.format(Locale.US, "%.2f", l.odds))
            return row
        }

        private fun draw(context: Context, manager: AppWidgetManager, id: Int) {
            val p = prefs(context)
            var raw = p.getString("picks", "") ?: ""
            var legs = if (raw.isEmpty()) emptyList() else Picker.parse(JSONArray(raw))
            if (legs.isEmpty()) {
                reshuffle(context, "first pick")
            } else if (legs.any { it.k <= System.currentTimeMillis() }) {     // a picked game has kicked off: replace the set
                reshuffle(context, "game started")
            }
            raw = p.getString("picks", "") ?: ""
            legs = if (raw.isEmpty()) emptyList() else Picker.parse(JSONArray(raw))
            val views = RemoteViews(context.packageName, R.layout.widget_picker)
            val open = p.getBoolean("open", true)
            val clock = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date())
            val target = p.getString("target", "5.00") ?: "5.00"
            val count = p.getInt("count", 4)
            views.setTextViewText(R.id.hdr, "ProofPick picker · updated " + clock)
            views.setTextViewText(R.id.btn_toggle, if (open) "Set ▴" else "Set ▾")
            views.setTextViewText(R.id.odds_val, target)
            views.setTextViewText(R.id.games_val, count.toString())
            views.setViewVisibility(R.id.settings, if (open) View.VISIBLE else View.GONE)
            val note = p.getString("msg", "") ?: ""
            val totalText = if (legs.isEmpty()) note else
                "Total " + String.format(Locale.US, "%.2f", Picker.total(legs)) + " · " + legs.size + " games · " + String.format(Locale.US, "%.0f", Picker.chance(legs) * 100) + "% all win · back " + String.format(Locale.US, "%.0f", Picker.ev(legs) * 100) + "% of stake" + (if (note.isEmpty()) "" else " · $note")
            views.setTextViewText(R.id.total, totalText)

            // as many rows as fit; when there are more games than that, the list slides up a page at a time
            val opts = manager.getAppWidgetOptions(id)
            val portrait = context.resources.configuration.orientation != android.content.res.Configuration.ORIENTATION_LANDSCAPE
            val heightDp = if (portrait) opts.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT, 180)
                           else opts.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 180)
            val room = heightDp - CHROME_DP - (if (open) SETTINGS_DP else 0)
            val perPage = if (room / ROW_DP < 1) 1 else room / ROW_DP
            views.removeAllViews(R.id.list)
            views.removeAllViews(R.id.flipper)
            if (legs.size <= perPage) {
                views.setViewVisibility(R.id.list, View.VISIBLE)
                views.setViewVisibility(R.id.flipper, View.GONE)
                for (l in legs) views.addView(R.id.list, legRow(context, l))
            } else {
                views.setViewVisibility(R.id.list, View.GONE)
                views.setViewVisibility(R.id.flipper, View.VISIBLE)
                // a window of rows that moves up one game at a time, wrapping round: several games are always on show
                for (start in 0 until legs.size) {
                    val page = RemoteViews(context.packageName, R.layout.widget_page)
                    for (k in 0 until perPage) page.addView(R.id.page, legRow(context, legs[(start + k) % legs.size]))
                    views.addView(R.id.flipper, page)
                }
            }
            views.setOnClickPendingIntent(R.id.btn_shuffle, broadcast(context, ACTION_SHUFFLE, 1))
            views.setOnClickPendingIntent(R.id.btn_slip, broadcast(context, ACTION_SLIP, 2))
            views.setOnClickPendingIntent(R.id.btn_toggle, broadcast(context, ACTION_TOGGLE, 3))
            val menu = PendingIntent.getActivity(
                context, 8, Intent(context, PickerMenuActivity::class.java),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            views.setOnClickPendingIntent(R.id.btn_menu, menu)
            views.setOnClickPendingIntent(R.id.total, menu)
            views.setOnClickPendingIntent(R.id.list, menu)
            views.setOnClickPendingIntent(R.id.flipper, menu)
            views.setOnClickPendingIntent(R.id.odds_plus, broadcast(context, ACTION_ODDS_UP, 4))
            views.setOnClickPendingIntent(R.id.odds_minus, broadcast(context, ACTION_ODDS_DOWN, 5))
            views.setOnClickPendingIntent(R.id.games_plus, broadcast(context, ACTION_GAMES_UP, 6))
            views.setOnClickPendingIntent(R.id.games_minus, broadcast(context, ACTION_GAMES_DOWN, 7))
            manager.updateAppWidget(id, views)
        }
    }
}
