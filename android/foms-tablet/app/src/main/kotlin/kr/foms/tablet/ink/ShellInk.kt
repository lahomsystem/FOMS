package kr.foms.tablet.ink

import android.content.Context
import android.net.Uri
import android.webkit.WebView
import kr.foms.tablet.ShellConfig

/**
 * ERP 껍데기(ShellActivity)에 잉크를 붙이는 곳. ShellActivity 는 이것만 안다.
 * - [view]: WebView 를 품은 잉크 틀. WebView 대신 화면에 단다.
 * - [onMessage]: 'print' 가 아닌 FomsTabletNative 메시지. 허용 출처의 맨 위 문서에서 온 것만 다리로 넘긴다.
 * - [onPageStarted]: 새 페이지가 열리기 시작할 때. 다리는 새 hello 를 다시 기다린다.
 */
class ShellInk(context: Context, webView: WebView, appVersion: String) {
    private val bridge = InkBridge(webView, appVersion)
    private val overlay = InkOverlay(context, webView, bridge)

    val view: InkOverlay get() = overlay

    /** 펜으로 쓰는 화면이 열려 있는가. */
    val writing: Boolean get() = bridge.open

    fun onMessage(data: String, sourceOrigin: Uri, isMainFrame: Boolean) {
        if (!isMainFrame || !ShellConfig.isErpUri(sourceOrigin)) return
        bridge.onMessage(data)
    }

    fun onPageStarted() = bridge.onPageStarted()

    fun onDestroy() = bridge.detach()
}
