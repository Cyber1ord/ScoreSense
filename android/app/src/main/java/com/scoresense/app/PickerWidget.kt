package com.scoresense.app

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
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
            ACTION_SHUFFLE -> { reshuffle(context); refreshAll(context) }
            ACTION_SLIP -> openSlip(context)
        }
    }

    companion object {
        const val ACTION_SHUFFLE = "com.scoresense.app.PICKER_SHUFFLE"
        const val ACTION_SLIP = "com.scoresense.app.PICKER_SLIP"
        private const val PREFS = "picker"

        fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

        fun refreshAll(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, PickerWidget::class.java))
            for (id in ids) draw(context, manager, id)
        }

        /** Picks a new random set with the saved total and number of games, and keeps it with a short note. */
        fun reshuffle(context: Context) {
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
            val res = Picker.pick(pool, target, count, Random())
            val edit = p.edit()
            if (res == null) {
                edit.putString("picks", "")
                edit.putString("msg", if (pool.isEmpty()) "Open ProofPick once to load games" else "Only " + pool.size + " games to pick from")
            } else {
                val arr = JSONArray()
                for (l in res.legs) {
                    arr.put(
                        JSONObject().put("sport", l.sport).put("d", l.d).put("h", l.h).put("a", l.a)
                            .put("team", l.team).put("label", l.label).put("odds", l.odds).put("letter", l.letter)
                    )
                }
                edit.putString("picks", arr.toString())
                edit.putString("msg", if (res.close) "" else "Nearest I could find to " + String.format(Locale.US, "%.2f", target))
            }
            edit.apply()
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

        private fun draw(context: Context, manager: AppWidgetManager, id: Int) {
            val p = prefs(context)
            if ((p.getString("picks", "") ?: "").isEmpty()) reshuffle(context)
            val raw = p.getString("picks", "") ?: ""
            val legs = if (raw.isEmpty()) emptyList() else Picker.parse(JSONArray(raw))
            val views = RemoteViews(context.packageName, R.layout.widget_picker)
            val clock = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date())
            val target = p.getString("target", "5.00") ?: "5.00"
            views.setTextViewText(R.id.hdr, "ProofPick · " + p.getInt("count", 4) + " games · odds " + target + " · " + clock)
            views.removeAllViews(R.id.list)
            for (l in legs) {
                val row = RemoteViews(context.packageName, R.layout.widget_row)
                row.setTextViewText(R.id.team, l.team)
                row.setTextViewText(R.id.odds, String.format(Locale.US, "%.2f", l.odds))
                views.addView(R.id.list, row)
            }
            val note = p.getString("msg", "") ?: ""
            val totalText = if (legs.isEmpty()) note else
                "Total odds " + String.format(Locale.US, "%.2f", Picker.total(legs)) + (if (note.isEmpty()) "" else " · $note")
            views.setTextViewText(R.id.total, totalText)
            views.setOnClickPendingIntent(R.id.btn_shuffle, broadcast(context, ACTION_SHUFFLE, 1))
            views.setOnClickPendingIntent(R.id.btn_slip, broadcast(context, ACTION_SLIP, 2))
            val set = Intent(context, PickerSettingsActivity::class.java)
            set.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id)
            views.setOnClickPendingIntent(
                R.id.btn_set,
                PendingIntent.getActivity(context, 3, set, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            )
            manager.updateAppWidget(id, views)
        }
    }
}
