package com.scoresense.app

import android.annotation.SuppressLint
import android.graphics.Color
import android.os.Bundle
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

class MainActivity : ComponentActivity() {
    private lateinit var web: WebView

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#1c1c1c"))
        web.settings.javaScriptEnabled = true
        web.webViewClient = WebViewClient()  // keeps every link and redirect inside the app
        web.settings.domStorageEnabled = true
        web.loadData("<body style='background:#1c1c1c;color:#ffd400;font:18px sans-serif;padding:24px'>Starting ScoreSense…</body>", "text/html", "utf-8")
        setContentView(web)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (web.canGoBack()) web.goBack() else finish()
            }
        })
        Thread {
            if (!Python.isStarted()) Python.start(AndroidPlatform(this))
            val port = Python.getInstance().getModule("android_entry").callAttr("start", filesDir.absolutePath).toInt()
            runOnUiThread { web.loadUrl("http://127.0.0.1:$port/") }
        }.start()
    }
}
