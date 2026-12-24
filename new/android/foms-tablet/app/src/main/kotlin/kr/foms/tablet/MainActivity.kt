package kr.foms.tablet

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.InputDevice
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import kr.foms.tablet.diag.WinTouch
import kr.foms.tablet.rec.Rec
import kr.foms.tablet.diag.noteEvent
import kr.foms.tablet.diag.DiagQueue
import kr.foms.tablet.diag.DiagSummary
import androidx.core.view.WindowInsetsCompat

/**
 * 0단계 펜 진단 앱의 시작 화면.
 * 화면 1: 원신호 기록(CSV 로 내보내기)  /  화면 2: 젖은 선 시험(androidx.ink).
 * 나중에 ERP 화면 껍데기와 네이티브 잉크 앱으로 자랄 뼈대다.
 */
class MainActivity : Activity() {

    private lateinit var penLog: PenLog
    private lateinit var raw: RawSignalView
    private lateinit var ink: InkTestView
    private lateinit var summary: TextView
    private lateinit var sentLine: TextView
    private lateinit var rawPage: View
    private lateinit var inkPage: View
    private val phaseButtons = LinkedHashMap<String, Button>()

    private var penAxisText: String = "펜 장치: 아직 못 찾음 (펜으로 한 번 닿거나 띄워 보세요)"
    private val handler = Handler(Looper.getMainLooper())
    private var lastSummary = ""

    private val tick = object : Runnable {
        override fun run() {
            refreshSummary()
            handler.postDelayed(this, 100L)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        penLog = PenLog(this)
        raw = RawSignalView(this, penLog).apply {
            onPenDevice = { dev -> penAxisText = describePenDevice(dev) }
        }
        ink = InkTestView(this)
        penAxisText = findPenDeviceText() ?: penAxisText

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.WHITE)
        }
        rawPage = buildRawPage()
        inkPage = buildInkPage()
        inkPage.visibility = View.GONE
        root.addView(rawPage, match(weight = 1f))
        root.addView(inkPage, match(weight = 1f))
        setContentView(root)

        // 안드로이드 15 이후로는 화면이 상태 줄 · 단추 줄 밑까지 깔리므로 그만큼 비켜 준다.
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout(),
            )
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
        selectPhase(PHASES.first())
    }

    override fun dispatchTouchEvent(ev: MotionEvent): Boolean {
        Rec.touch(ev) // 0.4.2: 펜 점 단위 녹화는 진단 화면에서도 적는다
        val handled = super.dispatchTouchEvent(ev)
        WinTouch.noteEvent(ev) // 0.3.9: 진단 화면도 창 전체 포인터를 적는다
        return handled
    }

    override fun dispatchGenericMotionEvent(ev: MotionEvent): Boolean {
        Rec.generic(ev) // 0.4.2: 펜 뜸(HOVER)도 적는다
        return super.dispatchGenericMotionEvent(ev)
    }

    override fun onResume() {
        super.onResume()
        handler.post(tick)
    }

    override fun onPause() {
        handler.removeCallbacks(tick)
        super.onPause()
    }

    // ---------------------------------------------------------------- 화면 1

    private fun buildRawPage(): View {
        val page = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

        summary = TextView(this).apply {
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 28f)
            setTextColor(Color.BLACK)
            setBackgroundColor(Color.parseColor("#F1F3F4"))
            setPadding(dp(16), dp(8), dp(16), dp(8))
            minLines = 6
        }
        page.addView(summary, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        // 획 요약은 ERP 화면이 열려 있을 때 웹을 거쳐 서버로 간다(DiagQueue).
        sentLine = TextView(this).apply {
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 22f)
            setTextColor(Color.BLACK)
            setBackgroundColor(Color.parseColor("#F1F3F4"))
            setPadding(dp(16), 0, dp(16), dp(8))
        }
        page.addView(sentLine, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        page.addView(raw, match(weight = 1f))

        val phaseRow = row()
        for (name in PHASES) {
            val b = bigButton(name) { selectPhase(name) }
            phaseButtons[name] = b
            phaseRow.addView(b, cell())
        }
        page.addView(phaseRow)

        val actionRow = row()
        actionRow.addView(bigButton("지우기") { confirmClear() }, cell())
        actionRow.addView(bigButton("보내기") { sendLog() }, cell())
        actionRow.addView(bigButton("젖은 선 시험으로 ▶") { showInk(true) }, cell(weight = 2f))
        page.addView(actionRow)
        return page
    }

    private fun selectPhase(name: String) {
        raw.phase = name
        raw.resetPhaseCounter()
        for ((n, b) in phaseButtons) styleButton(b, n == name)
        refreshSummary()
    }

    private fun confirmClear() {
        AlertDialog.Builder(this)
            .setMessage("기록 ${penLog.lines}줄과 화면의 자취를 모두 지울까요?")
            .setPositiveButton("지우기") { _, _ ->
                penLog.clear()
                raw.clearTrail()
                refreshSummary()
            }
            .setNegativeButton("그만두기", null)
            .show()
    }

    private fun sendLog() {
        val file = runCatching { penLog.exportCopy(deviceTag()) }.getOrNull()
        if (file == null) {
            Toast.makeText(this, "보낼 기록이 없습니다. 먼저 펜으로 써 보세요.", Toast.LENGTH_LONG).show()
            return
        }
        val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/csv"
            putExtra(Intent.EXTRA_STREAM, uri)
            putExtra(Intent.EXTRA_SUBJECT, "펜 기록 ${deviceTag()} (${penLog.lines}줄)")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        startActivity(Intent.createChooser(send, "기록 보내기"))
    }

    // ---------------------------------------------------------------- 화면 2

    private fun buildInkPage(): View {
        val page = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val hint = TextView(this).apply {
            text = "펜으로 글자 위에 그어 보세요. 선이 검게 나오면 정상입니다. 손가락은 그려지지 않습니다."
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 24f)
            setTextColor(Color.BLACK)
            setBackgroundColor(Color.parseColor("#F1F3F4"))
            setPadding(dp(16), dp(8), dp(16), dp(8))
        }
        page.addView(hint, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        page.addView(ink, match(weight = 1f))
        val actionRow = row()
        actionRow.addView(bigButton("지우기") { ink.clearInk() }, cell())
        actionRow.addView(bigButton("◀ 펜 기록으로") { showInk(false) }, cell(weight = 2f))
        page.addView(actionRow)
        return page
    }

    private fun showInk(show: Boolean) {
        inkPage.visibility = if (show) View.VISIBLE else View.GONE
        rawPage.visibility = if (show) View.GONE else View.VISIBLE
    }

    // ---------------------------------------------------------------- 요약 글

    private fun refreshSummary() {
        val text = buildString {
            append("동작 ").append(raw.lastAction)
            append(" · 도구 ").append(raw.lastTool)
            append(" · 필압 ").append(String.format(java.util.Locale.US, "%.3f", raw.lastPressure))
            append(" · 거리 ").append(String.format(java.util.Locale.US, "%.2f", raw.lastDistance))
            append('\n')
            append("초당 표본 ").append(raw.samplesPerSecond())
            append(" · 화면 ").append(String.format(java.util.Locale.US, "%.0f", refreshRate())).append(" Hz")
            append(" · 기기 ").append(deviceTag())
            append('\n')
            append("시험 차례 ").append(raw.phase)
            append(" · 닿은 횟수 ").append(raw.downCountInPhase)
            append(" · 기록 ").append(penLog.lines).append("줄")
            append('\n')
            append(penAxisText)
        }
        val sent = "서버로 보냄 ${DiagQueue.sent}획 · 남은 ${DiagQueue.remaining}획"
        if (sentLine.text.toString() != sent) sentLine.text = sent
        if (text != lastSummary) {
            lastSummary = text
            summary.text = text
        }
    }

    private fun deviceTag(): String = "${Build.MANUFACTURER} ${Build.MODEL}".trim()

    @Suppress("DEPRECATION")
    private fun refreshRate(): Float =
        if (Build.VERSION.SDK_INT >= 30) {
            display?.refreshRate ?: 0f
        } else {
            windowManager.defaultDisplay.refreshRate
        }

    /** 장치 목록에서 펜 입력을 가진 장치를 찾는다. */
    private fun findPenDeviceText(): String? {
        for (id in InputDevice.getDeviceIds()) {
            val d = InputDevice.getDevice(id) ?: continue
            if ((d.sources and InputDevice.SOURCE_STYLUS) == InputDevice.SOURCE_STYLUS) {
                return describePenDevice(d)
            }
        }
        return null
    }

    private fun describePenDevice(d: InputDevice): String {
        fun range(axis: Int, label: String): String {
            val r = d.getMotionRange(axis, InputDevice.SOURCE_STYLUS) ?: d.getMotionRange(axis)
                ?: return "$label 없음"
            fun f(v: Float) = String.format(java.util.Locale.US, "%.2f", v)
            return "$label ${f(r.min)}~${f(r.max)} (해상도 ${f(r.resolution)})"
        }
        return "펜 장치 ${d.name} — " +
            range(MotionEvent.AXIS_PRESSURE, "필압") + " · " +
            range(MotionEvent.AXIS_DISTANCE, "거리") + " · " +
            range(MotionEvent.AXIS_TILT, "기울기")
    }

    // ---------------------------------------------------------------- 만들기 도우미

    private fun dp(v: Int): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun match(weight: Float) =
        LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, weight)

    private fun row() = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        setPadding(dp(4), dp(4), dp(4), dp(4))
    }

    private fun cell(weight: Float = 1f) =
        LinearLayout.LayoutParams(0, dp(72), weight).apply { setMargins(dp(4), dp(4), dp(4), dp(4)) }

    private fun bigButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        gravity = Gravity.CENTER
        maxLines = 2
        setTextSize(TypedValue.COMPLEX_UNIT_SP, 20f)
        setOnClickListener { onClick() }
        styleButton(this, false)
    }

    private fun styleButton(b: Button, selected: Boolean) {
        val bg = GradientDrawable().apply {
            cornerRadius = dp(10).toFloat()
            setColor(Color.parseColor(if (selected) "#1565C0" else "#E0E0E0"))
        }
        b.background = bg
        b.setTextColor(if (selected) Color.WHITE else Color.BLACK)
    }

    companion object {
        /** 시험 차례 이름 — 누르면 CSV 의 phase 칸이 이 글자가 된다. */
        val PHASES: List<String> = DiagSummary.PHASE_CODES.keys.toList()
    }
}
