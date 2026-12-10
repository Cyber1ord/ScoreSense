package com.scoresense.app

import android.annotation.SuppressLint
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import android.webkit.JavascriptInterface
import android.os.Looper
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import com.chaquo.python.Python
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import org.json.JSONObject
import com.chaquo.python.android.AndroidPlatform

class MainActivity : ComponentActivity() {
    private lateinit var web: WebView
    private var leaving = false
    private var historyCleared = false
    private val startedAt = System.currentTimeMillis()
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private val picker = registerForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        fileCallback?.onReceiveValue(if (uris.isEmpty()) null else uris.toTypedArray())   // pictures chosen in a page's file box (slip screenshots)
        fileCallback = null
    }

    /** Reads text from a picture on the phone (page calls AndroidOCR.read(id, dataUrl); the answer goes to window.__ocrDone). */
    inner class OcrBridge {
        @JavascriptInterface
        fun read(id: String, dataUrl: String) {
            val reply = { text: String, err: String? ->
                runOnUiThread { web.evaluateJavascript("window.__ocrDone(${JSONObject.quote(id)},${JSONObject.quote(text)},${if (err == null) "null" else JSONObject.quote(err)})", null) }
            }
            try {
                val bytes = Base64.decode(dataUrl.substringAfter(","), Base64.DEFAULT)
                val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size) ?: return reply("", "That picture could not be opened.")
                TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS).process(InputImage.fromBitmap(bmp, 0))
                    .addOnSuccessListener { reply(it.text, null) }
                    .addOnFailureListener { reply("", "The phone could not read that picture. Pick Claude in Settings, or type the legs.") }
            } catch (e: Exception) {
                reply("", "The phone could not read that picture.")
            }
        }
    }

    private fun leave() {   // closing screen, then close
        if (leaving) return
        leaving = true
        web.loadUrl("file:///android_asset/goodbye.html")
        Handler(Looper.getMainLooper()).postDelayed({ finish() }, 1800)
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#1c1c1c"))
        web.settings.javaScriptEnabled = true
        web.webViewClient = object : WebViewClient() {   // keeps every link and redirect inside the app
            override fun onPageFinished(view: WebView?, url: String?) {
                if (!historyCleared && url != null && url.startsWith("http://127.0.0.1")) {
                    historyCleared = true
                    view?.clearHistory()   // Back must not return to the startup screen
                }
            }
        }
        web.settings.domStorageEnabled = true
        web.addJavascriptInterface(OcrBridge(), "AndroidOCR")
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(view: WebView?, callback: ValueCallback<Array<Uri>>?, params: FileChooserParams?): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                picker.launch("image/*")
                return true
            }
        }
        web.loadUrl("file:///android_asset/splash.html")   // startup screen
        setContentView(web)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (leaving) return
                if (web.canGoBack()) web.goBack() else leave()
            }
        })
        Thread {
            if (!Python.isStarted()) Python.start(AndroidPlatform(this))
            val port = Python.getInstance().getModule("android_entry").callAttr("start", filesDir.absolutePath).toInt()
            val wait = 2200 - (System.currentTimeMillis() - startedAt)   // show the startup screen for at least 2 seconds
            if (wait > 0) Thread.sleep(wait)
            runOnUiThread { web.loadUrl("http://127.0.0.1:$port/") }
        }.start()
    }
}
