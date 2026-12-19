package com.scoresense.app

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.widget.RemoteViews
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Home-screen widget: the top teams to win (bookmaker price 1.80+), football and basketball. Reads widget.json written by the app. */
class ProofPickWidget : AppWidgetProvider() {

    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        for (id in ids) draw(context, manager, id)
    }

    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, newOptions: Bundle) {
        draw(context, manager, id)
    }

    companion object {
        private const val FILE = "widget.json"
        private const val STALE_MS = 6L * 60 * 60 * 1000

        /** Redraws every ProofPick widget on the home screen (called when you leave the app, after a refresh). */
        fun refreshAll(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, ProofPickWidget::class.java))
            for (id in ids) draw(context, manager, id)
        }

        private fun list(feed: JSONObject?, key: String): JSONArray =
            feed?.optJSONArray(key) ?: JSONArray()

        private fun draw(context: Context, manager: AppWidgetManager, id: Int) {
            val opts = manager.getAppWidgetOptions(id)
            val widthDp = opts.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 110)
            val heightDp = opts.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, 110)
            val wide = widthDp >= 250
            val rows = when {
                heightDp < 150 -> if (wide) 3 else 2
                heightDp < 230 -> 3
                else -> 5
            }
            val file = File(context.filesDir, FILE)
            var feed: JSONObject? = null
            try {
                if (file.exists()) feed = JSONObject(file.readText())
            } catch (e: Exception) {
                feed = null
            }
            val views = RemoteViews(context.packageName, if (wide) R.layout.widget_wide else R.layout.widget_narrow)
            val stamp = if (feed == null) "open ProofPick to fill this"
            else {
                val clock = SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(file.lastModified()))
                val old = System.currentTimeMillis() - file.lastModified() > STALE_MS
                "ProofPick · to win, 1.80+ · " + (if (old) "old, " else "") + "updated " + clock
            }
            views.setTextViewText(R.id.hdr, stamp)
            fill(context, views, R.id.f_list, list(feed, "football"), rows)
            fill(context, views, R.id.b_list, list(feed, "basketball"), rows)
            val open = PendingIntent.getActivity(
                context, 0, Intent(context, MainActivity::class.java),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
            views.setOnClickPendingIntent(R.id.root, open)
            manager.updateAppWidget(id, views)
        }

        private fun fill(context: Context, views: RemoteViews, container: Int, items: JSONArray, rows: Int) {
            views.removeAllViews(container)
            val n = if (items.length() < rows) items.length() else rows
            if (n == 0) {
                val row = RemoteViews(context.packageName, R.layout.widget_row)
                row.setTextViewText(R.id.team, "none in 24 h")
                row.setTextViewText(R.id.odds, "")
                views.addView(container, row)
                return
            }
            for (i in 0 until n) {
                val item = items.getJSONObject(i)
                val row = RemoteViews(context.packageName, R.layout.widget_row)
                row.setTextViewText(R.id.team, item.optString("team"))
                row.setTextViewText(R.id.odds, String.format(Locale.US, "%.2f", item.optDouble("odds")))
                views.addView(container, row)
            }
        }
    }
}
