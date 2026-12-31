package kr.foms.tablet.ink

import android.graphics.Color
import android.net.Uri
import android.os.SystemClock
import android.webkit.WebView
import androidx.core.content.pm.PackageInfoCompat
import kr.foms.tablet.ShellConfig
import kr.foms.tablet.rec.Rec
import kr.foms.tablet.rec.RecFormat
import kr.foms.tablet.rec.RecMeta
import kr.foms.tablet.diag.DiagJson
import kr.foms.tablet.diag.DiagQueue
import kr.foms.tablet.pen.PenGateConfig
import org.json.JSONException
import org.json.JSONObject

/** 쓰는 층 svg 의 자리(CSS px, getBoundingClientRect). */
data class CssRect(val x: Float, val y: Float, val w: Float, val h: Float) {
    fun contains(cx: Float, cy: Float): Boolean = cx >= x && cx <= x + w && cy >= y && cy <= y + h
}

/**
 * 펜을 이 자리(CSS px)에서 받는가. 12-16 확대하면 svg 가 그림 칸 밖 위 메뉴까지 덮어서,
 * 웹이 보이는 칸(clip)을 따로 알려 준다. clip 이 없으면(옛 웹) rect 만 본다.
 */
fun penInside(rect: CssRect?, clip: CssRect?, cx: Float, cy: Float): Boolean =
    rect != null && rect.contains(cx, cy) && (clip == null || clip.contains(cx, cy))

/**
 * 앱이 붙들고 있는 묶음(손바닥이 남은 필기 · 버리는 손) 도중 새로 닿은 포인터를 웹 단추 누름으로 넘길까(0.4.4).
 * [penHeld] 펜이 쓰는 중 · [onDrawing] 앱이 펜을 맡은 그림 칸 안 · [palm] 손바닥만큼 넓게 닿음.
 */
fun passToWeb(penHeld: Boolean, onDrawing: Boolean, palm: Boolean): Boolean = !penHeld && !onDrawing && !palm

/** 웹이 알려 준 도구. name 은 웹 pen-ink.js 의 이름 그대로(pen · marker · arrow · eraser · text). */
data class InkTool(val name: String, val color: Int, val width: Float, val alpha: Float) {
    /** pen · marker 는 앱이 젖은 선을 그리고 stroke 로 보낸다. 나머지는 feed 로 넘긴다. */
    val draws: Boolean get() = name == "pen" || name == "marker"
}

/**
 * 앱 ↔ 웹 다리(BRIDGE.md proto 1)의 앱 쪽 상태와 보내기.
 * 웹 → 앱 메시지는 [onMessage] 로 받고, 앱 → 웹은 [send] 로 `window.FomsTabletApp.recv(...)` 를 부른다.
 * 모든 함수는 UI 스레드에서 부른다.
 */
class InkBridge(private val webView: WebView, private val appVersion: String) {

    interface Listener {
        fun onToolChanged()
        fun onLockChanged(on: Boolean)
        fun onAck(id: Long)
        fun onClosed()
    }

    var listener: Listener? = null

    var ready = false
        private set
    var open = false
        private set
    var lock = false
        private set
    var rect: CssRect? = null
    /** 그 가운데 눈에 보이는 칸(CSS px). 없으면 null — 옛 웹. */
    var clip: CssRect? = null
        private set
    var dpr = webView.resources.displayMetrics.density
        private set
    var baseW = 0f
        private set
    var baseH = 0f
        private set
    var tool = InkTool("pen", Color.BLACK, 3f, 1f)
        private set
    /** 펜 문턱 값. 웹이 open 에 gate 를 보내면 그 값, 없거나 이상하면 앱 기본값(0.3.8+). */
    var gateConfig = PenGateConfig()
        private set

    /** 앱이 펜을 가로채도 되는가(hello · ready 뒤, open 이고 lock 이 아니며 자리를 안다). */
    val capturing: Boolean
        get() = ready && open && !lock && rect.let { it != null && it.w > 0f && it.h > 0f } && baseW > 0f && baseH > 0f

    fun onMessage(raw: String) {
        val o = try {
            JSONObject(raw)
        } catch (e: JSONException) {
            return
        }
        when (o.optString("t")) {
            "hello" -> if (o.optInt("proto", -1) == PROTO) {
                ready = true
                send(JSONObject().put("t", "ready").put("proto", PROTO).put("app", appVersion).put("rec", REC_PROTO))
                startDiag()
                kickRecTick() // 녹화 중에 페이지가 다시 열렸으면 1초 상태 알림을 이어 간다
                // 꺼져 있는데 못 보낸 조각이 남아 있으면(페이지가 다시 열림) 웹이 보내 가도록 알린다
                if (!Rec.on && Rec.state().chunks > 0) sendRecState()
            }
            "rec" -> if (ready) onRec(o) // 쓰기 화면이 닫혀 있어도 받는다(diag 와 같다)
            "open" -> {
                readRect(o)
                baseW = o.optDouble("base_w", 0.0).toFloat()
                baseH = o.optDouble("base_h", 0.0).toFloat()
                readTool(o)
                gateConfig = readGate(o)
                lock = false
                open = true
                listener?.onToolChanged()
            }
            "rect" -> readRect(o)
            "tool" -> {
                readTool(o)
                listener?.onToolChanged()
            }
            "lock" -> {
                lock = o.optBoolean("on", false)
                listener?.onLockChanged(lock)
            }
            "ack" -> {
                val id = o.optLong("id", -1L)
                if (id > 0) listener?.onAck(id)
            }
            "close" -> {
                listener?.onClosed()
                open = false
                lock = false
            }
        }
    }

    /** 새 페이지가 열리기 시작할 때. 다리는 새 페이지의 hello 를 다시 기다린다. */
    fun onPageStarted() {
        listener?.onClosed()
        ready = false
        open = false
        lock = false
        rect = null
        clip = null
        stopDiag()
    }

    private fun readRect(o: JSONObject) {
        val r = o.optJSONObject("rect") ?: return
        rect = CssRect(
            r.optDouble("x", 0.0).toFloat(),
            r.optDouble("y", 0.0).toFloat(),
            r.optDouble("w", 0.0).toFloat(),
            r.optDouble("h", 0.0).toFloat(),
        )
        clip = o.optJSONObject("clip")?.let {
            CssRect(
                it.optDouble("x", 0.0).toFloat(),
                it.optDouble("y", 0.0).toFloat(),
                it.optDouble("w", 0.0).toFloat(),
                it.optDouble("h", 0.0).toFloat(),
            )
        }
        val d = o.optDouble("dpr", 0.0).toFloat()
        if (d > 0f) dpr = d
    }

    /**
     * open 의 gate {on, off, confirm, revive_px, stitch_ms, stitch_px(0.4.0)}. 빠진 칸은 앱 기본값, 숫자가 아니거나 규칙에 어긋나면 통째로 기본값.
     * 옛 웹(gate 없음)도 기본값이다.
     */
    private fun readGate(o: JSONObject): PenGateConfig {
        val g = o.optJSONObject("gate") ?: return PenGateConfig()
        fun num(key: String): Double {
            if (!g.has(key) || g.isNull(key)) return Double.NaN
            val v = g.opt(key)
            return if (v is Number) v.toDouble() else Double.POSITIVE_INFINITY // 숫자가 아니면 기본값으로 돌린다
        }
        return PenGateConfig.fromWeb(
            num("on"), num("off"), num("confirm"), num("revive_px"), num("stitch_ms"), num("stitch_px"),
        )
    }

    private fun readTool(o: JSONObject) {
        val name = o.optString("tool", tool.name).ifEmpty { tool.name }
        val marker = name == "marker"
        val color = try {
            Color.parseColor(o.optString("color", if (marker) MARKER_COLOR else "#000000"))
        } catch (e: IllegalArgumentException) {
            if (marker) Color.parseColor(MARKER_COLOR) else Color.BLACK
        }
        val width = o.optDouble("width", if (marker) MARKER_WIDTH else 3.0).toFloat()
        val alpha = o.optDouble("alpha", if (marker) MARKER_ALPHA else 1.0).toFloat().coerceIn(0f, 1f)
        tool = InkTool(name, color, if (width > 0f) width else 1f, alpha)
    }

    /** 앱 → 웹. ERP 출처 페이지일 때만 부른다. */
    fun send(obj: JSONObject) = sendJson(obj.toString())

    /** 앱 → 웹(이미 JSON 글자인 것). ERP 출처 페이지가 아니면 보내지 않는다. */
    private fun sendJson(json: String) {
        if (!canSend()) return
        webView.evaluateJavascript(
            "(function(m){try{var a=window.FomsTabletApp;if(a&&typeof a.recv==='function')a.recv(m);}catch(e){}})($json);",
            null,
        )
    }

    // ── diag: 같은 줄(DiagQueue)에서 2초에 한 묶음(20획까지)씩 꺼내 웹으로 넘긴다 ─────────────────

    private var pumpPosted = false
    private val pump = Runnable {
        pumpPosted = false
        pumpDiag()
    }
    private val onDiagAdded: () -> Unit = { webView.post { kickDiag() } }

    private fun canSend(): Boolean {
        val url = webView.url ?: return false
        return ShellConfig.isErpUri(Uri.parse(url))
    }

    /** 다음 묶음을 보낼 때에 맞춰 한 번만 깨워 둔다. */
    private fun kickDiag() {
        if (!ready || pumpPosted) return
        val wait = DiagQueue.waitMs(SystemClock.uptimeMillis())
        if (wait < 0) return
        pumpPosted = true
        webView.postDelayed(pump, wait)
    }

    private fun pumpDiag() {
        if (!ready || !canSend()) return
        val strokes = DiagQueue.take(SystemClock.uptimeMillis())
        if (strokes != null) sendJson(DiagJson.write(mapOf("t" to "diag", "strokes" to strokes)))
        kickDiag()
    }

    private fun startDiag() {
        DiagQueue.onAdded = onDiagAdded
        kickDiag()
    }

    private fun stopDiag() {
        if (DiagQueue.onAdded === onDiagAdded) DiagQueue.onAdded = null
        webView.removeCallbacks(pump)
        pumpPosted = false
    }

    // ── rec: 펜 점 단위 녹화(0.4.2, 설계서 2026-12-20-tablet-pen-raw-recording) ─────────────────

    private val recListener = object : Rec.Listener {
        override fun onStopped() {
            webView.post { sendRecState() }
        }

        override fun onChunksReady() {
            webView.post { sendRecState() }
        }
    }

    init {
        Rec.listener = recListener // 위에서 recListener 가 만들어진 뒤여야 한다(선언 순서대로 초기화)
    }

    private var recTickPosted = false
    private val recTick = Runnable {
        recTickPosted = false
        if (Rec.on) {
            Rec.tick()
            if (Rec.on) sendRecState() // 방금 시간이 다 돼 멈췄으면 멈춤 알림은 recListener 가 보낸다
        }
        kickRecTick()
    }

    private fun kickRecTick() {
        if (recTickPosted || !Rec.on) return
        recTickPosted = true
        webView.postDelayed(recTick, REC_STATE_MS)
    }

    private fun onRec(o: JSONObject) {
        when (o.optString("op")) {
            "start" -> {
                Rec.start(o.optInt("max_s", RecFormat.DEFAULT_MAX_S), recMeta())
                sendRecState()
                kickRecTick()
            }
            "step" -> Rec.step(o.optInt("n", 0))
            "stop" -> {
                val wasOn = Rec.on
                Rec.stop() // 켜져 있었다면 멈춤 알림은 recListener 가 보낸다
                if (!wasOn) sendRecState()
            }
            "pull" -> {
                val c = Rec.pull(o.optInt("seq", -1))
                if (c == null) {
                    send(JSONObject().put("t", "rec").put("op", "err").put("code", "no_chunk"))
                } else {
                    send(
                        JSONObject().put("t", "rec").put("op", "chunk").put("sid", c.sid).put("seq", c.seq)
                            .put("total", c.total).put("rows", c.rows).put("gz", c.gz),
                    )
                }
            }
            "drop" -> Rec.drop()
        }
    }

    private fun sendRecState() {
        if (!ready) return
        val s = Rec.state()
        send(
            JSONObject().put("t", "rec").put("op", "state").put("on", s.on).put("sid", s.sid).put("rows", s.rows)
                .put("ms", s.ms).put("chunks", s.chunks).put("why", s.why),
        )
    }

    private fun recMeta(): RecMeta {
        val dm = webView.resources.displayMetrics
        val code = try {
            val ctx = webView.context
            PackageInfoCompat.getLongVersionCode(ctx.packageManager.getPackageInfo(ctx.packageName, 0))
        } catch (e: Exception) {
            0L
        }
        return RecMeta(code, dm.widthPixels, dm.heightPixels, Math.round(dm.density * 1000f))
    }

    /** 화면이 없어질 때(onDestroy). */
    fun detach() {
        stopDiag()
        webView.removeCallbacks(recTick)
        recTickPosted = false
        if (Rec.listener === recListener) Rec.listener = null
        ready = false
        open = false
        lock = false
    }

    companion object {
        const val PROTO = 1
        /** ready 에 실어 보내는 녹화 다리 버전(0.4.2 부터). 웹은 이 값이 없으면 녹화 띠를 안 보인다. */
        const val REC_PROTO = 1
        const val REC_STATE_MS = 1000L
        const val MARKER_COLOR = "#ffd400"
        const val MARKER_WIDTH = 24.0
        const val MARKER_ALPHA = 0.4
    }
}
