package kr.foms.tablet

import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.util.TypedValue
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebMessageCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import kr.foms.tablet.diag.PenGap
import kr.foms.tablet.diag.WinTouch
import kr.foms.tablet.diag.noteEvent
import kr.foms.tablet.diag.noteHover
import kr.foms.tablet.ink.ShellInk
import kr.foms.tablet.rec.Rec
import kr.foms.tablet.save.PageSave
import kr.foms.tablet.update.SelfUpdate
import org.json.JSONObject
import java.io.File

/**
 * 1단계 "ERP 껍데기" — 런처 화면. WebView 한 장이 화면을 가득 채워 생산 화면(ERP)을 연다.
 *
 * 숨은 설정: 화면 왼쪽 위 모서리를 5번 빠르게 두드리면 작은 메뉴(운영 · 스테이징 · 펜 진단 화면)가 뜬다.
 * 앱 → 웹 다리: 문서 시작 시점에 `window.FomsTabletApp = {proto:1, app:'<versionName>'}` 를 넣는다(잉크 다리는 ink/ShellInk.kt).
 */
class ShellActivity : Activity() {

    private lateinit var root: FrameLayout
    private lateinit var webView: WebView
    private lateinit var ink: ShellInk
    private lateinit var selfUpdate: SelfUpdate
    private lateinit var errorView: View
    private lateinit var errorTitle: TextView
    private lateinit var errorBody: TextView

    private var origin: String = ShellConfig.PRODUCTION_ORIGIN
    private var failedUrl: String? = null
    private var webViewDead = false

    // 사진 · 파일 고르기
    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var cameraFile: File? = null

    // 숨은 메뉴: 왼쪽 위 모서리 연속 두드림
    private val cornerTaps = ArrayList<Long>()

    // 뒤로 가기(안드로이드 13 이상은 콜백을 달고 뗀다 — 뗀 상태가 "기본 동작")
    private var backCallback: Any? = null
    private var backRegistered = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        // 안드로이드 15 이후는 화면이 상태 줄 · 단추 줄 밑까지 깔린다. 낮은 버전도 같게 맞추고 아래에서 직접 비켜 준다.
        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = true
            isAppearanceLightNavigationBars = true
        }

        origin = ShellConfig.savedOrigin(this)
        clearOldPhotos()
        selfUpdate = SelfUpdate(this)

        root = FrameLayout(this).apply { setBackgroundColor(Color.WHITE) }
        webView = WebView(this)
        ink = ShellInk(this, webView, appVersion())
        root.addView(ink.view, FrameLayout.LayoutParams(MATCH, MATCH))
        errorView = buildErrorView()
        root.addView(errorView, FrameLayout.LayoutParams(MATCH, MATCH))
        setContentView(root)

        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or
                    WindowInsetsCompat.Type.displayCutout() or
                    WindowInsetsCompat.Type.ime(),
            )
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
        ViewCompat.requestApplyInsets(root)

        setupWebView()
        if (savedInstanceState == null || webView.restoreState(savedInstanceState) == null) {
            webView.loadUrl(ShellConfig.startUrl(origin))
        }
    }

    // ── WebView 설정 ──────────────────────────────────────────────────────────────

    private fun setupWebView() {
        val debuggable = (applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0
        if (debuggable) WebView.setWebContentsDebuggingEnabled(true)

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false // 빨간 멈춤 알람 소리가 손 대기 전에도 울려야 한다
            allowFileAccess = false
            allowContentAccess = false
            setSupportMultipleWindows(false) // target=_blank · window.open 은 같은 화면에서 연다(뒤로 가기로 돌아온다)
            useWideViewPort = true // 크롬과 같은 viewport 해석
            loadWithOverviewMode = false
            setSupportZoom(true)
            builtInZoomControls = true
            displayZoomControls = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = userAgentString + " FomsTabletApp/" + appVersion()
        }

        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(webView, false)
        }

        installBridge()

        webView.webViewClient = ShellClient()
        webView.webChromeClient = ShellChromeClient()
        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            startDownload(url, userAgent, contentDisposition, mimeType)
        }
    }

    /** 문서 시작 스크립트(앱 표식 + window.print 잇기)와 인쇄 다리를 허용 출처 두 곳에만 단다. */
    private fun installBridge() {
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.addWebMessageListener(webView, BRIDGE_NAME, ShellConfig.ALLOWED_ORIGINS) { view, message, sourceOrigin, isMainFrame, _ ->
                val data = if (message.type == WebMessageCompat.TYPE_STRING) message.data else null
                if (data == "print") {
                    if (isMainFrame) printPage(view)
                } else if (data != null && isMainFrame && ShellConfig.isErpUri(sourceOrigin) && pageSave.onMessage(data)) {
                    // 웹이 만든 그림 · 파일 저장(save/PageSave.kt)
                } else if (data != null) {
                    ink.onMessage(data, sourceOrigin, isMainFrame) // 잉크 다리(BRIDGE.md)
                }
            }
        }
        if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
            WebViewCompat.addDocumentStartJavaScript(webView, bridgeScript(), ShellConfig.ALLOWED_ORIGINS)
            documentStartScriptInstalled = true
        }
    }

    private var documentStartScriptInstalled = false
    private val pageSave = PageSave(this)

    private fun bridgeScript(): String {
        val app = JSONObject.quote(appVersion())
        // FomsTabletNative 는 WebMessageListener 가 넣는 객체(허용 출처에서만 보인다). 없으면 window.print 는 그대로 둔다.
        return "(function(){try{" +
            "window.FomsTabletApp={proto:1,app:$app};" +
            "var n=window.FomsTabletNative;" +
            "if(n&&typeof n.postMessage==='function'){window.print=function(){n.postMessage('print');};}" +
            PageSave.SCRIPT +
            "}catch(e){}})();"
    }

    @Suppress("DEPRECATION")
    private fun appVersion(): String =
        try {
            packageManager.getPackageInfo(packageName, 0).versionName ?: "unknown"
        } catch (e: Exception) {
            "unknown"
        }

    private fun printPage(view: WebView) {
        try {
            val manager = getSystemService(Context.PRINT_SERVICE) as PrintManager
            val jobName = "FOMS 작업지시서"
            manager.print(jobName, view.createPrintDocumentAdapter(jobName), PrintAttributes.Builder().build())
        } catch (e: Exception) {
            Toast.makeText(this, "인쇄 화면을 열지 못했습니다.", Toast.LENGTH_LONG).show()
        }
    }

    // ── 화면 이동 · 오류 ──────────────────────────────────────────────────────────

    private inner class ShellClient : WebViewClient() {
        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            if (!request.isForMainFrame) return false
            val uri = request.url
            if (ShellConfig.isErpUri(uri)) return false
            openOutside(uri)
            return true
        }

        override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
            errorView.visibility = View.GONE
            failedUrl = null
            ink.onPageStarted()
            // 문서 시작 스크립트를 못 쓰는 낡은 WebView 만: 페이지가 막 시작될 때 직접 넣는다(허용 출처만).
            if (!documentStartScriptInstalled && ShellConfig.isErpUri(Uri.parse(url))) {
                view.evaluateJavascript(bridgeScript(), null)
            }
            updateBackCallback()
        }

        override fun onPageFinished(view: WebView, url: String) {
            updateBackCallback()
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String, isReload: Boolean) {
            updateBackCallback()
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (request.isForMainFrame) showError(request.url.toString(), serverProblem = false)
        }

        override fun onReceivedHttpError(view: WebView, request: WebResourceRequest, errorResponse: WebResourceResponse) {
            if (request.isForMainFrame && errorResponse.statusCode >= 500) {
                showError(request.url.toString(), serverProblem = true)
            }
        }

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            // 화면 그리는 프로세스가 죽었다(메모리 부족 등). 이 WebView 는 못 쓰니 활동째 다시 만든다.
            webViewDead = true
            root.post { recreate() }
            return true
        }
    }

    private fun showError(url: String, serverProblem: Boolean) {
        failedUrl = url
        if (serverProblem) {
            errorTitle.text = "서버가 잠시 응답하지 않습니다"
            errorBody.text = "잠시 뒤에 [다시 시도]를 눌러 주세요."
        } else {
            errorTitle.text = "인터넷에 연결되지 않았습니다"
            errorBody.text = "와이파이를 확인한 뒤 [다시 시도]를 눌러 주세요."
        }
        errorView.visibility = View.VISIBLE
    }

    private fun retry() {
        errorView.visibility = View.GONE
        webView.loadUrl(failedUrl ?: ShellConfig.startUrl(origin))
    }

    private fun buildErrorView(): View {
        fun sp(v: Float) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, v, resources.displayMetrics)
        errorTitle = TextView(this).apply {
            setTextSize(TypedValue.COMPLEX_UNIT_PX, sp(34f))
            setTextColor(Color.rgb(0x1a, 0x1a, 0x1a))
            typeface = android.graphics.Typeface.DEFAULT_BOLD
            gravity = Gravity.CENTER
        }
        errorBody = TextView(this).apply {
            setTextSize(TypedValue.COMPLEX_UNIT_PX, sp(24f))
            setTextColor(Color.rgb(0x44, 0x44, 0x44))
            gravity = Gravity.CENTER
            setPadding(0, dp(12), 0, dp(32))
        }
        val button = Button(this).apply {
            text = "다시 시도"
            setTextSize(TypedValue.COMPLEX_UNIT_PX, sp(26f))
            minimumHeight = dp(80)
            minimumWidth = dp(260)
            setOnClickListener { retry() }
        }
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(Color.WHITE)
            setPadding(dp(48), dp(48), dp(48), dp(48))
            isClickable = true // 뒤의 WebView 로 손길이 새지 않게
            visibility = View.GONE
            addView(errorTitle, LinearLayout.LayoutParams(MATCH, WRAP))
            addView(errorBody, LinearLayout.LayoutParams(MATCH, WRAP))
            addView(button, LinearLayout.LayoutParams(WRAP, WRAP))
        }
    }

    /** ERP 두 주소 밖의 링크(지도 · 전화 · 다른 사이트)는 바깥 앱(브라우저 등)에 맡긴다. */
    private fun openOutside(uri: Uri) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE))
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "이 링크를 열 앱이 없습니다.", Toast.LENGTH_LONG).show()
        }
    }

    // ── 뒤로 가기 ────────────────────────────────────────────────────────────────

    private fun updateBackCallback() {
        if (Build.VERSION.SDK_INT < 33 || webViewDead) return
        val want = webView.canGoBack()
        if (want == backRegistered) return
        if (want) {
            val callback = OnBackInvokedCallback { if (webView.canGoBack()) webView.goBack() }
            backCallback = callback
            onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback)
        } else {
            (backCallback as? OnBackInvokedCallback)?.let { onBackInvokedDispatcher.unregisterOnBackInvokedCallback(it) }
            backCallback = null
        }
        backRegistered = want
    }

    @Deprecated("안드로이드 12 이하용. 13 이상은 위 콜백이 맡는다.")
    override fun onBackPressed() {
        if (!webViewDead && webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    // ── 사진 · 파일 고르기 ────────────────────────────────────────────────────────

    private inner class ShellChromeClient : WebChromeClient() {
        override fun onShowFileChooser(
            view: WebView,
            callback: ValueCallback<Array<Uri>>,
            params: FileChooserParams,
        ): Boolean {
            filePathCallback?.onReceiveValue(null)
            filePathCallback = callback

            val wantsImage = params.acceptTypes.any { it.startsWith("image") }
            val camera = if (wantsImage) buildCameraIntent() else null
            val intent: Intent = try {
                if (params.isCaptureEnabled && camera != null) {
                    camera
                } else {
                    val chooser = Intent.createChooser(params.createIntent(), "사진 · 파일 고르기")
                    if (camera != null) chooser.putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(camera))
                    chooser
                }
            } catch (e: Exception) {
                finishFileChooser(null)
                return true
            }
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(intent, REQ_FILE)
            } catch (e: ActivityNotFoundException) {
                finishFileChooser(null)
                Toast.makeText(this@ShellActivity, "사진 · 파일을 고르는 앱이 없습니다.", Toast.LENGTH_LONG).show()
            }
            return true
        }
    }

    private fun buildCameraIntent(): Intent? {
        val intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        if (intent.resolveActivity(packageManager) == null) return null
        return try {
            val dir = File(cacheDir, PHOTO_DIR).apply { mkdirs() }
            val file = File(dir, "photo_${System.currentTimeMillis()}.jpg")
            val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
            cameraFile = file
            intent.putExtra(MediaStore.EXTRA_OUTPUT, uri)
            intent.clipData = ClipData.newRawUri("", uri)
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
            intent
        } catch (e: Exception) {
            null
        }
    }

    @Deprecated("Activity 방식 결과 받기 — 이 앱은 AppCompat 을 쓰지 않는다.")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQ_FILE) return
        var result: Array<Uri>? = if (resultCode == RESULT_OK) WebChromeClient.FileChooserParams.parseResult(resultCode, data) else null
        val photo = cameraFile
        if (result.isNullOrEmpty() && resultCode == RESULT_OK && photo != null && photo.length() > 0) {
            // 카메라 앱은 돌려주는 값 없이 우리가 정한 파일에만 저장한다.
            result = arrayOf(FileProvider.getUriForFile(this, "$packageName.fileprovider", photo))
        } else if (photo != null && photo.length() == 0L) {
            photo.delete()
        }
        finishFileChooser(result)
    }

    private fun finishFileChooser(result: Array<Uri>?) {
        filePathCallback?.onReceiveValue(result)
        filePathCallback = null
        cameraFile = null
    }

    private fun clearOldPhotos() {
        File(cacheDir, PHOTO_DIR).listFiles()?.forEach { it.delete() }
    }

    // ── 내려받기 ─────────────────────────────────────────────────────────────────

    private fun startDownload(url: String, userAgent: String?, contentDisposition: String?, mimeType: String?) {
        val uri = Uri.parse(url)
        if (uri.scheme != "https") {
            Toast.makeText(this, "이 파일은 내려받을 수 없습니다.", Toast.LENGTH_LONG).show()
            return
        }
        try {
            val name = URLUtil.guessFileName(url, contentDisposition, mimeType)
            val request = DownloadManager.Request(uri).apply {
                if (!mimeType.isNullOrEmpty()) setMimeType(mimeType)
                if (!userAgent.isNullOrEmpty()) addRequestHeader("User-Agent", userAgent)
                // 로그인 쿠키는 ERP 주소로 가는 요청에만 붙인다(다른 주소에 새지 않게).
                if (ShellConfig.isErpUri(uri)) {
                    CookieManager.getInstance().getCookie(url)?.let { addRequestHeader("Cookie", it) }
                }
                setTitle(name)
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                if (Build.VERSION.SDK_INT >= 29) {
                    setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                } else {
                    setDestinationInExternalFilesDir(this@ShellActivity, Environment.DIRECTORY_DOWNLOADS, name)
                }
            }
            (getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(request)
            Toast.makeText(this, "내려받기를 시작했습니다: $name", Toast.LENGTH_SHORT).show()
        } catch (e: Exception) {
            Toast.makeText(this, "내려받기를 시작하지 못했습니다.", Toast.LENGTH_LONG).show()
        }
    }

    // ── 숨은 메뉴 ────────────────────────────────────────────────────────────────

    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        Rec.touch(ev) // 0.4.2: 펜 점 단위 녹화(꺼져 있으면 불린 하나 읽기뿐). super 가 사건을 바꾸기 전에 적는다
        val open =ev.actionMasked == MotionEvent.ACTION_DOWN && countCornerTap(ev)
        val handled = super.dispatchTouchEvent(ev)
        WinTouch.noteEvent(ev) // 0.3.9: 손날이 어떤 종류로 오는지 펜 기록에 적는다
        if (open) showHiddenMenu()
        return handled
    }

    override fun dispatchGenericMotionEvent(ev: MotionEvent): Boolean {
        Rec.generic(ev) // 0.4.2: 펜 점 단위 녹화
        PenGap.noteHover(ev) // 0.4.1: 펜 UP ~ 다음 DOWN 사이 HOVER 신호를 센다
        return super.dispatchGenericMotionEvent(ev)
    }

    /** 왼쪽 위 모서리 두드림을 센다. 앞 두드림과 1초 넘게 떨어지면 처음부터. 다섯 번째에 true. */
    private fun countCornerTap(ev: MotionEvent): Boolean {
        if (ev.rawX > dp(CORNER_W_DP) || ev.rawY > dp(CORNER_H_DP)) {
            cornerTaps.clear()
            return false
        }
        val now = ev.eventTime
        if (cornerTaps.isNotEmpty() && now - cornerTaps.last() > TAP_GAP_MS) cornerTaps.clear()
        cornerTaps.add(now)
        if (cornerTaps.size < TAP_COUNT) return false
        cornerTaps.clear()
        return true
    }

    private fun showHiddenMenu() {
        val mark = { o: String -> if (o == origin) "● " else "○ " }
        val items = arrayOf(
            mark(ShellConfig.PRODUCTION_ORIGIN) + "운영 서버",
            mark(ShellConfig.STAGING_ORIGIN) + "스테이징 서버 (시험용)",
            "펜 진단 화면 열기",
        )
        AlertDialog.Builder(this)
            .setTitle("작업 서버 고르기")
            .setItems(items) { _, which ->
                when (which) {
                    0 -> switchOrigin(ShellConfig.PRODUCTION_ORIGIN)
                    1 -> switchOrigin(ShellConfig.STAGING_ORIGIN)
                    2 -> startActivity(Intent(this, MainActivity::class.java))
                }
            }
            .show()
    }

    private fun switchOrigin(target: String) {
        if (target == origin) return
        origin = target
        ShellConfig.saveOrigin(this, target)
        errorView.visibility = View.GONE
        webView.loadUrl(ShellConfig.startUrl(target))
    }

    // ── 수명 ─────────────────────────────────────────────────────────────────────

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        if (!webViewDead) webView.saveState(outState)
    }

    override fun onResume() {
        super.onResume()
        selfUpdate.onResume(origin) // 새 버전 확인(30분에 한 번) · 설치 허용 설정에서 돌아온 뒤 이어서 설치
    }

    override fun onPause() {
        CookieManager.getInstance().flush() // 로그인 쿠키가 앱이 꺼져도 남게
        super.onPause()
    }

    override fun onDestroy() {
        finishFileChooser(null)
        selfUpdate.onDestroy()
        ink.onDestroy()
        pageSave.onDestroy()
        (webView.parent as? ViewGroup)?.removeView(webView)
        webView.destroy()
        super.onDestroy()
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    private companion object {
        const val BRIDGE_NAME = "FomsTabletNative"
        const val REQ_FILE = 4101
        const val PHOTO_DIR = "shell"
        const val CORNER_W_DP = 72
        const val CORNER_H_DP = 96
        const val TAP_COUNT = 5
        const val TAP_GAP_MS = 1000L
        const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
        const val WRAP = ViewGroup.LayoutParams.WRAP_CONTENT
    }
}
