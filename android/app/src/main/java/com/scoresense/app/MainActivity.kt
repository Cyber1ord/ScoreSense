package com.scoresense.app

import android.annotation.SuppressLint
import android.content.res.Configuration
import android.graphics.Color
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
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
import androidx.fragment.app.FragmentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import com.chaquo.python.Python
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import org.json.JSONObject
import com.chaquo.python.android.AndroidPlatform

class MainActivity : FragmentActivity() {
    private lateinit var lock: AppLock
    private lateinit var web: WebView
    // In-app browser: a second web view beside the app's own pages (stacked in portrait, side by side in landscape), or full screen.
    private lateinit var root: LinearLayout
    private lateinit var bpane: LinearLayout
    private lateinit var bweb: WebView
    private lateinit var divider: LinearLayout
    private lateinit var addr: EditText
    private lateinit var fullBar: LinearLayout
    private var appPort = 0
    private val token: String = java.security.SecureRandom().let { r -> ByteArray(24).also { r.nextBytes(it) } }.joinToString("") { "%02x".format(it) }   // new secret every launch: only this app's pages can talk to the local server
    private var browserOpen = false
    private var browserFull = false
    private var appShare = 0.5f          // share of the screen the app's own pages keep in split view
    private var browserStarted = false
    private var leaving = false
    private var historyCleared = false
    private val startedAt = System.currentTimeMillis()
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private val picker = registerForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        fileCallback?.onReceiveValue(if (uris.isEmpty()) null else uris.toTypedArray())   // what was chosen in a page's file box (slip screenshots, a backup)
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
                    .addOnSuccessListener { reply(it.text + "\u0001" + rowText(it), null) }
                    .addOnFailureListener { reply("", "The phone could not read that picture. Pick Claude in Settings, or type the legs.") }
            } catch (e: Exception) {
                reply("", "The phone could not read that picture.")
            }
        }
    }

    /** The same text rebuilt row by row (a label and its value that sit side by side become one line), because the reader otherwise lists a column of labels apart from the column of values. */
    private fun rowText(t: com.google.mlkit.vision.text.Text): String {
        class Piece(val top: Int, val bottom: Int, val left: Int, val text: String)
        val pieces = t.textBlocks.flatMap { b -> b.lines.mapNotNull { l -> l.boundingBox?.let { Piece(it.top, it.bottom, it.left, l.text) } } }
            .sortedBy { (it.top + it.bottom) / 2 }
        val rows = mutableListOf<MutableList<Piece>>()
        for (p in pieces) {
            val row = rows.lastOrNull()
            if (row != null) {
                val first = row[0]
                val gap = Math.abs((p.top + p.bottom) / 2 - (first.top + first.bottom) / 2)
                if (gap <= 0.6 * Math.max(p.bottom - p.top, first.bottom - first.top)) { row.add(p); continue }
            }
            rows.add(mutableListOf(p))
        }
        return rows.joinToString("\n") { r -> r.sortedBy { it.left }.joinToString(" ") { it.text } }
    }

    /** The Settings page's App lock card talks to the lock through this (window.AndroidLock). */
    inner class LockBridge {
        private fun changed() { runOnUiThread { web.evaluateJavascript("window.__lockChanged&&window.__lockChanged()", null) } }
        @JavascriptInterface fun state(): String = lock.stateJson()
        @JavascriptInterface fun setup() { runOnUiThread { lock.startSetup { changed() } } }
        @JavascriptInterface fun change() { runOnUiThread { lock.startChange { changed() } } }
        @JavascriptInterface fun disable() { runOnUiThread { lock.startDisable { changed() } } }
        @JavascriptInterface fun setFingerprint(on: Boolean) { lock.setFingerprint(on); changed() }
        @JavascriptInterface fun setTimeout(ms: Int) { lock.setTimeout(ms.toLong()); changed() }
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    private fun landscape(): Boolean = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE

    private fun label(text: String, onTap: () -> Unit): TextView = TextView(this).apply {
        this.text = text
        setTextColor(Color.parseColor("#eeeeee"))
        textSize = 12f
        gravity = Gravity.CENTER
        setPadding(dp(10), dp(4), dp(10), dp(4))
        setOnClickListener { onTap() }
    }

    /** Typed address or search words -> a page address. */
    private fun toUrl(raw: String): String {
        val t = raw.trim()
        if (t.isEmpty()) return "https://www.google.com"
        if (t.startsWith("http://") || t.startsWith("https://")) return t
        val looksLikeSite = !t.contains(" ") && t.contains(".")
        return if (looksLikeSite) "https://$t" else "https://www.google.com/search?q=" + Uri.encode(t)
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun buildBrowser() {
        bweb = WebView(this)
        bweb.setBackgroundColor(Color.WHITE)
        bweb.settings.javaScriptEnabled = true
        bweb.settings.domStorageEnabled = true
        bweb.settings.allowFileAccess = false            // the browser may open websites only, never files on the phone
        bweb.settings.allowContentAccess = false
        bweb.settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
        bweb.settings.setSupportZoom(true)
        bweb.settings.builtInZoomControls = true
        bweb.settings.displayZoomControls = false
        bweb.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: android.webkit.WebResourceRequest?): Boolean {
                val u = request?.url?.toString() ?: return false
                return !(u.startsWith("http://") || u.startsWith("https://"))      // anything but a web address (app links, file:) is refused
            }
            override fun onPageStarted(view: WebView?, url: String?, favicon: android.graphics.Bitmap?) {
                if (url != null && !addr.hasFocus()) addr.setText(url)
            }
        }
        bweb.webChromeClient = WebChromeClient()
        val back = label("‹") { if (bweb.canGoBack()) bweb.goBack() }
        val fwd = label("›") { if (bweb.canGoForward()) bweb.goForward() }
        val reload = label("⟳") { bweb.reload() }
        addr = EditText(this).apply {
            setSingleLine(true)
            setTextColor(Color.parseColor("#dddddd"))
            setHintTextColor(Color.parseColor("#888888"))
            hint = "Search or type a web address"
            textSize = 13f
            setBackgroundColor(Color.parseColor("#101010"))
            setPadding(dp(12), dp(6), dp(12), dp(6))
            imeOptions = EditorInfo.IME_ACTION_GO
            setOnEditorActionListener { v, actionId, event ->
                if (actionId == EditorInfo.IME_ACTION_GO || (event != null && event.keyCode == KeyEvent.KEYCODE_ENTER)) {
                    bweb.loadUrl(toUrl(v.text.toString()))
                    v.clearFocus()
                    (getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager).hideSoftInputFromWindow(v.windowToken, 0)
                    true
                } else false
            }
        }
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(Color.parseColor("#1c1c1c"))
            setPadding(dp(4), dp(4), dp(4), dp(4))
            addView(back); addView(fwd)
            addView(addr, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            addView(reload)
        }
        bpane = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            addView(bar, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
            addView(bweb, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        }
        // the strip between the two panes: drag the grip to resize, or tap Full / Close
        val grip = View(this).apply { setBackgroundColor(Color.parseColor("#555555")) }
        divider = LinearLayout(this).apply {
            gravity = Gravity.CENTER
            setBackgroundColor(Color.parseColor("#101010"))
            visibility = View.GONE
        }
        fullBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setBackgroundColor(Color.parseColor("#1c1c1c"))
            visibility = View.GONE
            for ((name, path) in listOf("🎯 My model" to "/", "⚽ Football" to "/fixtures", "🏀 Basketball" to "/basketball", "⚙ Settings" to "/settings")) {
                addView(label(name) { browserFull = false; applyLayout(); web.loadUrl("http://127.0.0.1:$appPort$path") }, LinearLayout.LayoutParams(0, dp(48), 1f))
            }
            addView(label("⧉ Split") { browserFull = false; applyLayout() }, LinearLayout.LayoutParams(0, dp(48), 1f))
        }
        divider.addView(label("⛶ Full") { browserFull = true; applyLayout() })
        divider.addView(grip, LinearLayout.LayoutParams(dp(44), dp(4)).apply { setMargins(dp(14), 0, dp(14), 0) })
        divider.addView(label("✕ Close") { closeBrowser() })
        divider.setOnTouchListener { v, e ->
            if (e.action == MotionEvent.ACTION_MOVE || e.action == MotionEvent.ACTION_DOWN) {
                val loc = IntArray(2); root.getLocationOnScreen(loc)
                val frac = if (landscape()) (e.rawX - loc[0]) / root.width else (e.rawY - loc[1]) / root.height
                appShare = frac.coerceIn(0.2f, 0.8f)
                applyLayout()
            }
            true
        }
    }

    /** Sizes the panes for the current state: app only, split (stacked or side by side), or browser full screen. */
    private fun applyLayout() {
        val land = landscape()
        root.orientation = if (land) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
        fun lp(weight: Float) = if (land) LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, weight)
                                else LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, weight)
        if (!browserOpen) {
            bpane.visibility = View.GONE; divider.visibility = View.GONE; fullBar.visibility = View.GONE
            web.visibility = View.VISIBLE
            web.layoutParams = lp(1f)
        } else if (browserFull) {
            web.visibility = View.GONE; divider.visibility = View.GONE
            bpane.visibility = View.VISIBLE; fullBar.visibility = View.VISIBLE
            bpane.layoutParams = lp(1f)
            fullBar.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(48))
        } else {
            fullBar.visibility = View.GONE
            web.visibility = View.VISIBLE; bpane.visibility = View.VISIBLE; divider.visibility = View.VISIBLE
            web.layoutParams = lp(appShare)
            bpane.layoutParams = lp(1f - appShare)
            divider.layoutParams = if (land) LinearLayout.LayoutParams(dp(34), ViewGroup.LayoutParams.MATCH_PARENT) else LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(34))
        }
        root.requestLayout()
    }

    private fun openBrowser() {
        browserOpen = true
        browserFull = false
        applyLayout()
        if (!browserStarted) {
            browserStarted = true
            bweb.loadUrl("https://www.google.com")
        }
    }

    private fun closeBrowser() {
        browserOpen = false
        browserFull = false
        applyLayout()
    }

    override fun onStart() { super.onStart(); if (::lock.isInitialized) lock.onStart() }
    override fun onStop() { super.onStop(); if (::lock.isInitialized) lock.onStop(); try { ProofPickWidget.refreshAll(this); PickerWidget.refreshAll(this) } catch (e: Exception) { } }
    override fun onPause() {      // with the lock on, the recent-apps picture is blank (screenshots while using the app still work)
        super.onPause()
        if (::lock.isInitialized && lock.enabled()) window.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
    }
    override fun onResume() {
        super.onResume()
        window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
        // the picker widget's "Open in slip" leaves a file with its games; the app picks it up here and shows the slip
        if (appPort > 0 && java.io.File(filesDir, "widget_slip.json").exists()) web.loadUrl("http://127.0.0.1:$appPort/widgetslip?k=$token")
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        if (::root.isInitialized) applyLayout()
    }

    // The start and closing screens are small pages in assets; {{VERSION}} in them becomes "Version 0.4 · build 57" (same numbers as Settings).
    private fun versionLabel(): String = try {
        val info = packageManager.getPackageInfo(packageName, 0)
        val build = (if (android.os.Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()) - 100
        "Version ${info.versionName} · build $build"
    } catch (e: Exception) { "" }

    private fun showAsset(name: String) {
        val html = assets.open(name).bufferedReader().use { it.readText() }.replace("{{VERSION}}", versionLabel())
        web.loadDataWithBaseURL("file:///android_asset/", html, "text/html", "utf-8", null)
    }

    private fun leave() {   // closing screen, then close
        if (leaving) return
        leaving = true
        browserOpen = false; browserFull = false; applyLayout()
        showAsset("goodbye.html")
        Handler(Looper.getMainLooper()).postDelayed({ finish() }, 1800)
    }

    @SuppressLint("SetJavaScriptEnabled")
    /** Saves a file the app's own server offers (the graded-games CSV, say) into the phone's Downloads folder. Only this app's own address is accepted. */
    private fun saveDownload(url: String, disposition: String?, mime: String?) {
        val u = Uri.parse(url)
        if (u.host != "127.0.0.1") return
        Thread {
            try {
                val name = android.webkit.URLUtil.guessFileName(url, disposition, mime)
                val c = java.net.URL(url).openConnection() as java.net.HttpURLConnection
                c.setRequestProperty("Cookie", android.webkit.CookieManager.getInstance().getCookie(url) ?: "")
                val bytes = c.inputStream.use { it.readBytes() }
                val where: String
                var stored: Uri? = null
                if (android.os.Build.VERSION.SDK_INT >= 29) {
                    val v = android.content.ContentValues()
                    v.put(android.provider.MediaStore.Downloads.DISPLAY_NAME, name)
                    v.put(android.provider.MediaStore.Downloads.MIME_TYPE, mime ?: "text/csv")
                    val target = contentResolver.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: throw java.io.IOException("could not create the file")
                    (contentResolver.openOutputStream(target) ?: throw java.io.IOException("could not write the file")).use { it.write(bytes) }
                    stored = target
                    where = "Downloads"
                } else {
                    val dir = getExternalFilesDir(android.os.Environment.DIRECTORY_DOWNLOADS) ?: filesDir
                    java.io.File(dir, name).writeBytes(bytes)
                    where = dir.absolutePath
                }
                val file = stored
                runOnUiThread {
                    android.widget.Toast.makeText(this, "Saved $name to $where", android.widget.Toast.LENGTH_LONG).show()
                    if (name.startsWith("proofpick-backup")) {
                        web.evaluateJavascript("window.backupSaved&&window.backupSaved()", null)   // the file is stored: only now does it count as the last backup
                        if (file != null) sendOn(file)
                    }
                }
            } catch (e: Exception) {
                runOnUiThread { android.widget.Toast.makeText(this, "Download failed: ${e.message}", android.widget.Toast.LENGTH_LONG).show() }
            }
        }.start()
    }

    /** The phone's own list of places to send a backup to: a file that stays on this phone is lost with the phone. */
    private fun sendOn(file: Uri) {
        val send = android.content.Intent(android.content.Intent.ACTION_SEND).setType("application/zip")
            .putExtra(android.content.Intent.EXTRA_STREAM, file).addFlags(android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try {
            startActivity(android.content.Intent.createChooser(send, "Send your backup to a safe place"))
        } catch (e: Exception) {   // no app can take it: the file is in Downloads all the same
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#1c1c1c"))
        web.settings.javaScriptEnabled = true
        web.webViewClient = object : WebViewClient() {   // keeps every link and redirect inside the app
            override fun shouldOverrideUrlLoading(view: WebView?, request: android.webkit.WebResourceRequest?): Boolean {
                val u = request?.url ?: return true
                if (u.host == "127.0.0.1" && u.path == "/browser") {     // the bottom bar's Browser tab opens the native browser pane
                    runOnUiThread { openBrowser() }
                    return true
                }
                if (u.host == "127.0.0.1" || u.scheme == "file" || u.scheme == "about" || u.scheme == "data") return false
                // any other website opens in the browser pane, never in the app's own view (which can reach the OCR bridge and the local server)
                val s = u.scheme
                if (s == "http" || s == "https") runOnUiThread { openBrowser(); bweb.loadUrl(u.toString()) }
                return true
            }
            override fun onPageFinished(view: WebView?, url: String?) {
                if (!historyCleared && url != null && url.startsWith("http://127.0.0.1")) {
                    historyCleared = true
                    view?.clearHistory()   // Back must not return to the startup screen
                }
            }
        }
        web.settings.domStorageEnabled = true
        web.settings.allowContentAccess = false
        web.settings.mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
        web.addJavascriptInterface(OcrBridge(), "AndroidOCR")
        web.addJavascriptInterface(LockBridge(), "AndroidLock")
        web.setDownloadListener { url, _, disposition, mime, _ -> saveDownload(url, disposition, mime) }   // a WebView does nothing with a download link unless told to: this saves the file to Downloads
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(view: WebView?, callback: ValueCallback<Array<Uri>>?, params: FileChooserParams?): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                val zip = params?.acceptTypes?.any { it.contains("zip") } == true      // a backup: phones disagree on what kind of file a .zip is, so every file is offered
                picker.launch(if (zip) "*/*" else "image/*")
                return true
            }
        }
        showAsset("splash.html")   // startup screen (shows the version)
        buildBrowser()
        root = LinearLayout(this)
        root.setBackgroundColor(Color.parseColor("#1c1c1c"))
        root.addView(web)
        root.addView(divider)
        root.addView(bpane)
        root.addView(fullBar)
        val frame = android.widget.FrameLayout(this)
        frame.addView(root, android.widget.FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        setContentView(frame)
        lock = AppLock(this, frame)
        lock.onCreate()
        applyLayout()
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (leaving) return
                if (lock.showing()) { if (lock.cancellable()) lock.backPressed() else moveTaskToBack(true); return }
                if (browserOpen && bpane.visibility == View.VISIBLE && bweb.canGoBack()) bweb.goBack()
                else if (!browserFull && web.canGoBack()) web.goBack()
                else if (browserOpen) closeBrowser()
                else leave()
            }
        })
        Thread {
            if (!Python.isStarted()) Python.start(AndroidPlatform(this))
            val port = Python.getInstance().getModule("android_entry").callAttr("start", filesDir.absolutePath, token).toInt()
            val wait = 2200 - (System.currentTimeMillis() - startedAt)   // show the startup screen for at least 2 seconds
            if (wait > 0) Thread.sleep(wait)
            appPort = port
            val start = if (intent?.getBooleanExtra("slip", false) == true) "widgetslip" else ""
            runOnUiThread { web.loadUrl("http://127.0.0.1:$port/$start?k=$token") }
        }.start()
    }
}
