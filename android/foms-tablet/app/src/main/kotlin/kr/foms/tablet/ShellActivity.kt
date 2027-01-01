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
import android.os.SystemClock
import android.print.PrintAttributes
import android.print.PrintJob
import android.print.PrintJobInfo
import android.print.PrintManager
import android.provider.MediaStore
import android.util.TypedValue
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.JsResult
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
import androidx.webkit.WebViewRenderProcess
import androidx.webkit.WebViewRenderProcessClient
import kr.foms.tablet.diag.DiagQueue
import kr.foms.tablet.diag.PenGap
import kr.foms.tablet.diag.WinTouch
import kr.foms.tablet.diag.noteEvent
import kr.foms.tablet.diag.noteHover
import kr.foms.tablet.ink.ShellInk
import kr.foms.tablet.rec.Rec
import kr.foms.tablet.save.PageSave
import kr.foms.tablet.shell.CornerHold
import kr.foms.tablet.shell.NavError
import kr.foms.tablet.shell.PageHang
import kr.foms.tablet.shell.pickedFiles
import kr.foms.tablet.update.SelfUpdate
import org.json.JSONObject
import java.io.File

/**
 * 1단계 "ERP 껍데기" — 런처 화면. WebView 한 장이 화면을 가득 채워 생산 화면(ERP)을 연다.
 *
 * 숨은 설정: 화면 왼쪽 위 모서리를 손가락 하나로 5초 동안 가만히 누르고 있으면 작은 메뉴(운영 · 스테이징 · 펜 진단 화면)가 뜬다.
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
    private val navError = NavError()
    private var webViewDead = false
    private val hang = PageHang()
    private var lastUrl: String? = null // 화면이 죽어 다시 띄울 때 돌아갈 곳

    // 사진 · 파일 고르기
    @Volatile private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var cameraFile: File? = null

    // 숨은 메뉴: 왼쪽 위 모서리 길게 누르기
    private val corner by lazy { CornerHold(dp(CORNER_W_DP).toFloat(), dp(CORNER_H_DP).toFloat(), dp(CORNER_SLOP_DP).toFloat()) }
    private val cornerDue = Runnable { if (corner.take(SystemClock.uptimeMillis())) openFromCorner() }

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
        selfUpdate = SelfUpdate(
            this,
            askWriting = { answer -> askUnsaved { answer(ink.writing || it != Unsaved.NO) } },
            askBusy = { answer -> askUnsaved(BUSY_SCRIPT) { answer(ink.writing || it != Unsaved.NO) } },
            waitingForOther = { filePathCallback != null || inDiag || printing() },
        )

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
            webView.loadUrl(savedInstanceState?.getString(KEY_URL) ?: ShellConfig.startUrl(origin))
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
            displayZoomControls = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            userAgentString = userAgentString + " FomsTabletApp/" + appVersion()
        }

        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(webView, false)
        }

        allowPageZoom(false)

        installBridge()
        watchPageHang()

        webView.webViewClient = ShellClient()
        webView.webChromeClient = ShellChromeClient()
        webView.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            startDownload(url, userAgent, contentDisposition, mimeType)
        }
    }

    /**
     * 화면 전체를 두 손가락으로 키우기. ERP 화면에서는 끈다 — 화면째 커지면 펜 자리가 어긋난다.
     * 도면 확대는 웹 화면이 스스로 하므로 그대로 된다. 앱 안에서 연 그림 한 장에서만 켠다.
     */
    private fun allowPageZoom(on: Boolean) {
        webView.settings.setSupportZoom(on)
        webView.settings.builtInZoomControls = on
    }

    /** 화면이 오래 답하지 않으면 그 화면을 끝내고 다시 띄운다. */
    private fun watchPageHang() {
        if (!WebViewFeature.isFeatureSupported(WebViewFeature.WEB_VIEW_RENDERER_CLIENT_BASIC_USAGE)) return
        WebViewCompat.setWebViewRenderProcessClient(webView, object : WebViewRenderProcessClient() {
            override fun onRenderProcessUnresponsive(view: WebView, renderer: WebViewRenderProcess?) {
                // 묻는 창이 떠 있으면 화면이 답을 기다리는 것이지 멈춘 것이 아니다.
                if (webViewDead || !hang.silent(SystemClock.uptimeMillis(), hasWindowFocus())) return
                DiagQueue.add(mapOf("ev" to "page_hang"))
                val ended = WebViewFeature.isFeatureSupported(WebViewFeature.WEB_VIEW_RENDERER_TERMINATE) && renderer?.terminate() == true
                if (!ended) reopenPage() // 끝냈으면 onRenderProcessGone 이 다시 띄운다
            }

            override fun onRenderProcessResponsive(view: WebView, renderer: WebViewRenderProcess?) = hang.answered()
        })
    }

    /** 이 WebView 는 못 쓰니 활동째 다시 만든다. 1분 안에 또 죽으면 같은 쪽이 원인일 수 있어 첫 화면으로 간다. */
    private fun reopenPage() {
        if (webViewDead) return
        webViewDead = true
        val now = SystemClock.elapsedRealtime()
        if (lastDeathAt != 0L && now - lastDeathAt < DEATH_GAP_MS) lastUrl = null
        lastDeathAt = now
        root.post { if (!isFinishing && !isDestroyed) recreate() }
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

    @Volatile private var printJob: PrintJob? = null

    /** 인쇄 창이 열려 있는가. 이때 앱이 꺼지면 인쇄할 쪽을 넘겨주지 못한다. */
    private fun printing(): Boolean = printJob?.info?.state == PrintJobInfo.STATE_CREATED

    private fun printPage(view: WebView) {
        try {
            val manager = getSystemService(Context.PRINT_SERVICE) as PrintManager
            val jobName = "FOMS 작업지시서"
            printJob = manager.print(jobName, view.createPrintDocumentAdapter(jobName), PrintAttributes.Builder().build())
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
            if (request.isRedirect && ShellConfig.isStoredPicture(uri)) return false // 뒤로 가기로 돌아온다
            openOutside(uri)
            return true
        }

        override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
            if (navError.started(url)) errorView.visibility = View.GONE
            hang.answered()
            allowPageZoom(!ShellConfig.isErpUri(Uri.parse(url)))
            ink.onPageStarted()
            // 문서 시작 스크립트를 못 쓰는 낡은 WebView 만: 페이지가 막 시작될 때 직접 넣는다(허용 출처만).
            if (!documentStartScriptInstalled && ShellConfig.isErpUri(Uri.parse(url))) {
                view.evaluateJavascript(bridgeScript(), null)
            }
            updateBackCallback()
        }

        override fun onPageFinished(view: WebView, url: String) {
            navError.finished(url)
            updateBackCallback()
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String, isReload: Boolean) {
            if (ShellConfig.isErpUri(Uri.parse(url))) lastUrl = url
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
            // 화면 그리는 프로세스가 죽었다(메모리 부족 등). 기록은 다음에 생산 화면이 열릴 때 서버로 간다.
            DiagQueue.add(mapOf("ev" to "page_gone", "crash" to if (detail.didCrash()) 1 else 0))
            reopenPage()
            return true
        }
    }

    private fun showError(url: String, serverProblem: Boolean) {
        navError.failed(url)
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
        val target = navError.clear() ?: ShellConfig.startUrl(origin)
        errorView.visibility = View.GONE
        webView.loadUrl(target)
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
            val callback = OnBackInvokedCallback { goBackAsking() }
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
        if (webViewDead) super.onBackPressed()
        else if (webView.canGoBack()) goBackAsking()
        else askBeforeLeaving { super.onBackPressed() }
    }

    private fun goBackAsking() = askBeforeLeaving { if (!webViewDead && webView.canGoBack()) webView.goBack() }

    private enum class Unsaved { NO, YES, NO_ANSWER }

    /** 저장하지 않은 내용이 있는지 화면에 묻는다. 화면이 멈춰 있으면 [Unsaved.NO_ANSWER]. */
    private fun askUnsaved(script: String = UNSAVED_SCRIPT, then: (Unsaved) -> Unit) {
        if (webViewDead || navError.showing || !ShellConfig.isErpUri(Uri.parse(webView.url.orEmpty()))) return then(Unsaved.NO)
        var told = false
        fun tell(answer: Unsaved) {
            if (told) return
            told = true
            if (!isFinishing && !isDestroyed) then(answer)
        }
        root.postDelayed({ tell(Unsaved.NO_ANSWER) }, UNSAVED_WAIT_MS)
        webView.evaluateJavascript(script) {
            // 화면이 아직 이 약속을 모르면(null) 펜 쓰기 화면이 열려 있는지로 대신한다.
            tell(if (it == "true" || (it == "null" && ink.writing)) Unsaved.YES else Unsaved.NO)
        }
    }

    private var leaveDialog: AlertDialog? = null

    /** 쓰던 내용이 있으면 물어본 뒤에 나간다. */
    private fun askBeforeLeaving(go: () -> Unit) {
        if (leaveDialog?.isShowing == true) return
        askUnsaved { unsaved ->
            if (unsaved == Unsaved.NO) return@askUnsaved go()
            if (leaveDialog?.isShowing == true) return@askUnsaved
            val question = if (unsaved == Unsaved.YES) LEAVE_QUESTION else "화면이 멈춘 것 같아요. 나가면 쓰던 내용이 사라질 수 있습니다. 나갈까요?"
            leaveDialog = AlertDialog.Builder(this)
                .setMessage(question)
                .setPositiveButton("나가기") { _, _ ->
                    // 웹 화면(erp-shell.js)이 같은 것을 또 묻지 않게 방금 답했다고 적어 둔다.
                    if (!webViewDead) webView.evaluateJavascript(LEAVING_SCRIPT, null)
                    go()
                }
                .setNegativeButton("계속 쓰기", null)
                .show()
        }
    }

    // ── 사진 · 파일 고르기 ────────────────────────────────────────────────────────

    private inner class ShellChromeClient : WebChromeClient() {
        /** 쓰던 내용이 있는데 다른 쪽으로 넘어가려 할 때. 기본 창의 말이 어려워 우리 말로 묻는다. */
        override fun onJsBeforeUnload(view: WebView, url: String, message: String?, result: JsResult): Boolean {
            if (isFinishing || isDestroyed) return false
            AlertDialog.Builder(this@ShellActivity)
                .setMessage(LEAVE_QUESTION)
                .setPositiveButton("나가기") { _, _ -> result.confirm() }
                .setNegativeButton("계속 쓰기") { _, _ -> result.cancel() }
                .setOnCancelListener { result.cancel() }
                .show()
            return true
        }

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
        // 여러 장을 고르면 clipData 에 온다. FileChooserParams.parseResult 는 한 장(data)만 읽어 쓰지 않는다.
        val clip = data?.clipData
        var result: Array<Uri>? =
            if (resultCode == RESULT_OK) pickedFiles(List(clip?.itemCount ?: 0) { clip?.getItemAt(it)?.uri }, data?.data).toTypedArray() else null
        val photo = cameraFile
        if (result.isNullOrEmpty() && resultCode == RESULT_OK && photo != null && photo.length() > 0) {
            // 카메라 앱은 돌려주는 값 없이 우리가 정한 파일에만 저장한다.
            result = arrayOf(FileProvider.getUriForFile(this, "$packageName.fileprovider", photo))
        } else if (photo != null && photo.length() == 0L) {
            photo.delete()
        }
        if (filePathCallback == null && !result.isNullOrEmpty()) {
            // 사진을 찍는 사이 기기가 앱을 내렸다가 다시 띄웠다. 받을 화면이 새로 열려 넣을 수 없으니 그렇다고 알린다.
            Toast.makeText(this, "앱이 다시 열려 사진을 넣지 못했습니다. 한 번 더 찍거나 골라 주세요.", Toast.LENGTH_LONG).show()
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
        val handled = super.dispatchTouchEvent(ev)
        selfUpdate.touched()
        WinTouch.noteEvent(ev) // 0.3.9: 손날이 어떤 종류로 오는지 펜 기록에 적는다
        watchCorner(ev)
        return handled
    }

    override fun dispatchGenericMotionEvent(ev: MotionEvent): Boolean {
        Rec.generic(ev) // 0.4.2: 펜 점 단위 녹화
        PenGap.noteHover(ev) // 0.4.1: 펜 UP ~ 다음 DOWN 사이 HOVER 신호를 센다
        return super.dispatchGenericMotionEvent(ev)
    }

    /** 왼쪽 위 모서리를 5초 동안 가만히 누르는지 본다. 쓰는 중에는 보지 않는다(그 자리가 [닫기] 옆이다). */
    private fun watchCorner(ev: MotionEvent) {
        when (ev.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                root.removeCallbacks(cornerDue)
                val finger = ev.getToolType(0) == MotionEvent.TOOL_TYPE_FINGER
                if (!ink.writing && corner.down(ev.rawX, ev.rawY, finger, ev.eventTime)) root.postDelayed(cornerDue, corner.holdMs + 50)
            }
            MotionEvent.ACTION_MOVE -> if (corner.holding) corner.move(ev.rawX, ev.rawY)
            else -> corner.cancel()
        }
    }

    private fun openFromCorner() {
        if (isFinishing || ink.writing) return
        // 손을 뗄 때 밑의 단추가 눌리지 않게 화면 쪽 누름을 거둔다.
        val now = SystemClock.uptimeMillis()
        val cancel = MotionEvent.obtain(now, now, MotionEvent.ACTION_CANCEL, 0f, 0f, 0)
        super.dispatchTouchEvent(cancel)
        cancel.recycle()
        showHiddenMenu()
    }

    @Volatile private var inDiag = false // 펜 진단 화면이 이 화면을 덮고 있다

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
                    2 -> {
                        inDiag = true
                        startActivity(Intent(this, MainActivity::class.java))
                    }
                }
            }
            .show()
    }

    private fun switchOrigin(target: String) {
        if (target == origin) return
        askBeforeLeaving {
            origin = target
            ShellConfig.saveOrigin(this, target)
            selfUpdate.onOrigin(target)
            navError.clear()
            errorView.visibility = View.GONE
            webView.loadUrl(ShellConfig.startUrl(target))
        }
    }

    // ── 수명 ─────────────────────────────────────────────────────────────────────

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        if (!webViewDead) webView.saveState(outState) else outState.putString(KEY_URL, lastUrl)
    }

    override fun onResume() {
        super.onResume()
        inDiag = false
        selfUpdate.onResume(origin) // 새 버전 확인(update/UpdateClock.kt) · 설치 허용 설정에서 돌아온 뒤 이어서 설치
    }

    override fun onPause() {
        CookieManager.getInstance().flush() // 로그인 쿠키가 앱이 꺼져도 남게
        selfUpdate.onPause()
        super.onPause()
    }

    override fun onStop() {
        super.onStop()
        selfUpdate.onStop()
    }

    override fun onDestroy() {
        finishFileChooser(null)
        root.removeCallbacks(cornerDue)
        leaveDialog?.dismiss()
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
        const val CORNER_SLOP_DP = 16
        const val KEY_URL = "foms_url"
        const val UNSAVED_WAIT_MS = 1500L
        const val DEATH_GAP_MS = 60_000L
        const val LEAVE_QUESTION = "쓰던 내용이 아직 저장되지 않았어요. 나갈까요?"

        /** 화면마다 걸어 둔 window.fomsUnsaved = {이름: function(){return true/false;}} 가운데 하나라도 참인가. */
        const val UNSAVED_SCRIPT =
            "(function(){var u=window.fomsUnsaved;if(!u)return null;return Object.keys(u).some(function(k){try{return !!u[k]();}catch(e){return false;}});})()"
        // 묻지 않고 바꿀 때는 더 넓게 본다: 도면 크게 보기를 뺀 열린 창 · 고른 사진 · 적던 글.
        const val BUSY_SCRIPT =
            "(function(){var u=window.fomsUnsaved||{};if(Object.keys(u).some(function(k){try{return !!u[k]();}catch(e){return true;}}))return true;" +
                "return Array.prototype.some.call(document.querySelectorAll(" +
                "'[role=dialog]:not([data-pp-viewer]),dialog[open],img[src^=\"blob:\"],textarea,input[type=text],input:not([type]),input[type=number],input[type=tel],[contenteditable=true]')," +
                "function(n){if(!n.getClientRects().length||getComputedStyle(n).visibility==='hidden')return false;" +
                "return 'defaultValue' in n?n.value!==n.defaultValue:true;});})()"
        const val LEAVING_SCRIPT = "window.FomsTabletApp&&(window.FomsTabletApp.leavingAt=Date.now());"

        private var lastDeathAt = 0L // 활동이 다시 만들어져도 남아야 한다
        const val MATCH = ViewGroup.LayoutParams.MATCH_PARENT
        const val WRAP = ViewGroup.LayoutParams.WRAP_CONTENT
    }
}
