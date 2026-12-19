package com.scoresense.app

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/** Where you type the total odds and the number of games for the picker widget. Also opens when the widget is first added. */
class PickerSettingsActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val widgetId = intent?.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID)
            ?: AppWidgetManager.INVALID_APPWIDGET_ID
        if (widgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
            setResult(RESULT_CANCELED, Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widgetId))
        }
        val p = PickerWidget.prefs(this)
        val pad = (20 * resources.displayMetrics.density).toInt()
        val box = LinearLayout(this)
        box.orientation = LinearLayout.VERTICAL
        box.setPadding(pad, pad * 2, pad, pad)

        val title = TextView(this)
        title.text = "ProofPick picker"
        title.textSize = 20f
        box.addView(title)

        val l1 = TextView(this)
        l1.text = "Total odds I want"
        l1.setPadding(0, pad, 0, 0)
        box.addView(l1)
        val target = EditText(this)
        target.inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL
        target.setText(p.getString("target", "5.00"))
        box.addView(target)

        val l2 = TextView(this)
        l2.text = "Number of games"
        l2.setPadding(0, pad / 2, 0, 0)
        box.addView(l2)
        val count = EditText(this)
        count.inputType = InputType.TYPE_CLASS_NUMBER
        count.setText(p.getInt("count", 4).toString())
        box.addView(count)

        val note = TextView(this)
        note.text = "Games are picked at random from upcoming football and basketball games with a bookmaker price, graded A to C by My model."
        note.textSize = 12f
        note.setPadding(0, pad / 2, 0, pad / 2)
        box.addView(note)

        val save = Button(this)
        save.text = "Save and pick"
        save.gravity = Gravity.CENTER
        save.setOnClickListener {
            val t = target.text.toString().trim().toDoubleOrNull()
            val n = count.text.toString().trim().toIntOrNull()
            if (t == null || t <= 1.0 || t > 10000.0) {
                Toast.makeText(this, "Enter total odds above 1.00", Toast.LENGTH_SHORT).show()
            } else if (n == null || n < 1 || n > 12) {
                Toast.makeText(this, "Enter 1 to 12 games", Toast.LENGTH_SHORT).show()
            } else {
                p.edit().putString("target", String.format(java.util.Locale.US, "%.2f", t)).putInt("count", n).apply()
                PickerWidget.reshuffle(this)
                PickerWidget.refreshAll(this)
                if (widgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
                    setResult(RESULT_OK, Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widgetId))
                }
                finish()
            }
        }
        box.addView(save)
        setContentView(box)
    }
}
