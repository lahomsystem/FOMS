package kr.foms.tablet.update

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import android.util.TypedValue
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.pm.PackageInfoCompat
import kr.foms.tablet.ShellConfig
import java.io.File
import java.util.Calendar
import java.util.concurrent.Executors

/**
 * 앱 안에서 새 버전으로 바꾸기(사장님 결정 2026-12-11: "알림이 뜨면 한 번 눌러 설치").
 *
 * 흐름: 앱으로 돌아올 때(30분에 한 번까지) · 켜 둔 동안 3시간마다 → 서버 tablet-version.json 확인 → 더 높으면 묻기 창
 *      → [지금 설치] → (처음 한 번) 설치 허용 설정 → 내려받기 · sha256 확인 → PackageInstaller.
 * 안드로이드 12 이상이고 설치가 허용돼 있으면 묻지 않는다: 뒤에서 미리 받아 두고, 앱을 벗어났거나(화면 끔 포함)
 * 밤에 30분 넘게 아무도 만지지 않았을 때 바꾼다. 막히면 위의 묻는 길로 돌아간다.
 * 확인 단계의 실패는 모두 조용히 넘긴다. 직원이 쓰는 중이면 묻지 않고 5분 뒤에 다시 본다.
 *
 * [askWriting] 은 지금 쓰던 것이 있는지 알아보고 답을 돌려준다(ShellActivity 가 화면에 묻는다).
 */
class SelfUpdate(
    private val activity: Activity,
    private val askWriting: ((Boolean) -> Unit) -> Unit,
    private val askBusy: ((Boolean) -> Unit) -> Unit, // 묻지 않고 바꿀 때 본다. 열린 창이나 적던 글만 있어도 그렇다고 답한다
    private val waitingForOther: () -> Boolean, // 사진 찍기 · 인쇄처럼 이 앱이 살아 있어야 끝나는 일이 있는가
) {

    private val clock = Handler(Looper.getMainLooper())
    private val tick = Runnable { onTick() }
    private var awayJob: Runnable? = null
    @Volatile private var visits = 0 // 앱으로 돌아온 횟수. 그사이 다녀갔으면 앞에서 본 "쓰던 것 없음"을 믿지 않는다
    @Volatile private var inFront = false
    @Volatile private var lastTouchAt = SystemClock.elapsedRealtime()
    private var origin = ""
    private var putOff: UpdateManifest? = null // 쓰는 중이라 아직 묻지 않은 새 버전

    private var dialog: AlertDialog? = null
    @Volatile private var cancelled = false

    /** ShellActivity.onResume 에서 지금 열린 서버 주소와 함께 부른다. */
    fun onResume(origin: String) {
        inFront = true
        visits++
        stopLeaving()
        touched()
        this.origin = origin
        val waiting = waitingForPermission
        if (waiting != null) {
            waitingForPermission = null
            if (activity.packageManager.canRequestPackageInstalls()) {
                startDownload(waiting)
            } else {
                toast("설치를 허용하지 않아 이번에는 설치하지 않았습니다")
            }
            schedule()
            return
        }
        askIfTooLong()
        val m = putOff
        if (m != null) offerWhenFree(m) else if (UpdateClock.dueOnResume(lastCheckAt, SystemClock.elapsedRealtime())) check()
        schedule()
    }

    /** 다른 앱으로 갔다. 안 보이는 동안은 확인하지 않는다. */
    fun onPause() {
        inFront = false
        clock.removeCallbacks(tick)
    }

    /** 앱이 화면에서 사라졌다(다른 앱 · 화면 끔). 받아 둔 새 버전이 있으면 지금 바꾼다. */
    fun onStop() {
        if (ready == null || waitingForOther()) return
        stayAwake()
        val leftAt = SystemClock.elapsedRealtime()
        val visit = visits
        // 서버 확인은 벗어나자마자 한다. 안드로이드 15 이상은 곧 인터넷을 막는다.
        confirmReady {
            val job = Runnable { installQuietly { !inFront && visits == visit && !waitingForOther() } }
            awayJob = job
            clock.postDelayed(job, (UpdateClock.AWAY_MS - (SystemClock.elapsedRealtime() - leftAt)).coerceAtLeast(0L))
        }
    }

    private fun stopLeaving() {
        awayJob?.let { clock.removeCallbacks(it) }
        awayJob = null
        letSleep()
    }

    fun touched() {
        lastTouchAt = SystemClock.elapsedRealtime()
    }

    /** 서버를 바꿨다. 앞 서버의 새 버전은 잊는다. */
    fun onOrigin(origin: String) {
        this.origin = origin
        putOff = null
        ready = null
    }

    private fun onTick() {
        if (ready != null && !askIfTooLong()) {
            confirmReady {
                installQuietly { inFront && UpdateClock.quietNight(Calendar.getInstance().get(Calendar.HOUR_OF_DAY), SystemClock.elapsedRealtime() - lastTouchAt) }
            }
            schedule()
            return
        }
        val m = putOff
        if (m != null) offerWhenFree(m) else if (UpdateClock.dueWhileOpen(lastCheckAt, SystemClock.elapsedRealtime())) check()
        schedule()
    }

    private fun schedule() {
        clock.removeCallbacks(tick)
        if (!inFront) return
        clock.postDelayed(tick, UpdateClock.nextWait(lastCheckAt, SystemClock.elapsedRealtime(), putOff != null || ready != null || busy))
    }

    private fun check() {
        if (busy || ready != null || origin !in ShellConfig.ALLOWED_ORIGINS) return
        val asked = origin
        lastCheckAt = SystemClock.elapsedRealtime()

        val installed = installedVersionCode()
        busy = true
        worker.execute {
            val found = UpdateChecker.fetch(asked, installed)
            val quiet = if (found != null && UpdateInstaller.canBeQuiet(activity, found.code)) fetchQuietly(found) else null
            activity.runOnUiThread {
                busy = false
                if (found != null && asked == origin) {
                    // 조용히 바꿀 수 있는데 못 받았으면 묻지 않고 다음 확인 때 다시 받는다.
                    if (quiet != null) ready = quiet else if (!UpdateInstaller.canBeQuiet(activity, found.code)) offerWhenFree(found)
                }
                schedule()
            }
        }
    }

    /** 보이지 않게 받아 둔다. 실패하면 null. */
    private fun fetchQuietly(m: UpdateManifest): Ready? {
        UpdateInstaller.cleanup(activity.applicationContext)
        val apk = apkFile(m)
        val got = UpdateChecker.download(m, apk, onProgress = { _, _ -> }, isCancelled = { false })
        return if (got is UpdateChecker.DownloadResult.Ok) Ready(m, apk, SystemClock.elapsedRealtime()) else null
    }

    /** 받아 둔 지 오래됐는데 바꿀 틈이 없었으면 묻는 길로 돌린다. */
    private fun askIfTooLong(): Boolean {
        val r = ready ?: return false
        if (busy || SystemClock.elapsedRealtime() - r.at < UpdateClock.READY_TOO_LONG_MS) return false
        ready = null
        putOff = r.m
        return true
    }

    /** 받아 둔 버전이 서버에 그대로 있으면 [then]. 거둬들였거나 더 새 버전이 나왔으면 버리고, 서버에 닿지 못하면 이번만 넘긴다. */
    private fun confirmReady(then: () -> Unit) {
        val r = ready ?: return
        if (busy) return
        val asked = origin
        val installed = installedVersionCode()
        worker.execute {
            val seen = UpdateChecker.look(asked, installed)
            activity.runOnUiThread {
                if (ready !== r || busy || !seen.reached || asked != origin) return@runOnUiThread
                if (seen.found?.code == r.m.code && seen.found.sha256 == r.m.sha256) then() else ready = null
            }
        }
    }

    /** 받아 둔 새 버전으로 바꾼다. 쓰던 것이 있거나 [ok] 가 아니면 다음 기회로 넘긴다. */
    private fun installQuietly(ok: () -> Boolean) {
        val r = ready ?: return
        if (busy || !alive() || !ok()) return
        askBusy { now ->
            if (now || busy || ready !== r || !alive() || !ok()) return@askBusy
            busy = true
            val app = activity.applicationContext
            worker.execute {
                var started = false
                try {
                    started = ok() && UpdateInstaller.install(app, r.apk, r.m.code, ok)
                } catch (e: Exception) {
                    if (failedCode != r.m.code) failures = 0
                    failedCode = r.m.code
                    if (++failures >= MAX_FAILURES) UpdateInstaller.needsTap(app, r.m.code)
                    ready = null // 다음 확인 때 다시 받는다
                    UpdateInstaller.cleanup(app)
                }
                if (started) ready = null else busy = false // 시작했으면 결과를 받을 때 푼다
            }
        }
    }

    private fun apkFile(m: UpdateManifest) = File(File(activity.cacheDir, CACHE_DIR), "foms-tablet-${m.code}.apk")

    private class Ready(val m: UpdateManifest, val apk: File, val at: Long)

    private var wake: PowerManager.WakeLock? = null

    private fun stayAwake() {
        letSleep()
        val power = activity.getSystemService(Context.POWER_SERVICE) as PowerManager
        wake = power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "foms:update").apply { acquire(60_000L) }
    }

    private fun letSleep() {
        wake?.let { if (it.isHeld) it.release() }
        wake = null
    }

    /** 쓰는 중이면 미뤄 두고, 아니면 묻는다. */
    private fun offerWhenFree(m: UpdateManifest) {
        putOff = m
        askWriting { writing ->
            if (writing || !inFront || busy || !alive() || putOff !== m) return@askWriting
            putOff = null
            showOffer(m)
            schedule()
        }
    }

    fun onDestroy() {
        onPause()
        stopLeaving()
        cancelled = true
        dialog?.dismiss()
        dialog = null
    }

    // ── 묻기 ───────────────────────────────────────────────────────────────────

    private fun showOffer(m: UpdateManifest) {
        busy = true
        dialog = AlertDialog.Builder(activity)
            .setTitle("새 버전이 나왔습니다")
            .setMessage("${m.name} 으로 바꿉니다. 지금 설치할까요?")
            .setPositiveButton("지금 설치") { _, _ -> onInstallTapped(m) }
            .setNegativeButton("나중에", null) // 다음 확인 때 다시 묻는다
            .setOnDismissListener { if (dialog?.isShowing != true) busy = false }
            .show()
    }

    private fun onInstallTapped(m: UpdateManifest) {
        if (activity.packageManager.canRequestPackageInstalls()) {
            startDownload(m)
            return
        }
        busy = true
        dialog = AlertDialog.Builder(activity)
            .setTitle("설치 허용이 필요합니다")
            .setMessage(
                "이 앱이 새 버전을 설치할 수 있게 한 번만 허용해 주세요.\n\n" +
                    "다음 화면에서 허용을 켜고 뒤로 돌아오면 이어서 설치합니다.",
            )
            .setPositiveButton("허용하러 가기") { _, _ -> openInstallPermission(m) }
            .setNegativeButton("나중에", null)
            .setOnDismissListener { if (dialog?.isShowing != true) busy = false }
            .show()
    }

    private fun openInstallPermission(m: UpdateManifest) {
        val intent = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${activity.packageName}"))
        try {
            waitingForPermission = m
            activity.startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            waitingForPermission = null
            toast("설치 허용 화면을 열지 못했습니다")
        }
    }

    // ── 내려받기 · 설치 ────────────────────────────────────────────────────────

    private fun startDownload(m: UpdateManifest) {
        if (!alive()) return
        busy = true
        cancelled = false
        val pad = dp(20)
        val label = TextView(activity).apply {
            text = "새 버전을 내려받고 있습니다"
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f)
        }
        val bar = ProgressBar(activity, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            max = 100
        }
        val box = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, pad, pad, 0)
            addView(label)
            addView(bar, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(12) })
        }
        val progress = AlertDialog.Builder(activity)
            .setTitle("새 버전 ${m.name}")
            .setView(box)
            .setCancelable(false)
            .setNegativeButton("취소") { _, _ -> cancelled = true; busy = false }
            .show()
        dialog = progress

        val apk = apkFile(m)
        worker.execute {
            UpdateInstaller.cleanup(activity.applicationContext)
            val result = UpdateChecker.download(
                m,
                apk,
                onProgress = { done, total ->
                    activity.runOnUiThread {
                        if (total > 0) {
                            val pct = (done * 100 / total).toInt().coerceIn(0, 100)
                            bar.isIndeterminate = false
                            bar.progress = pct
                            label.text = "새 버전을 내려받고 있습니다 ($pct%)"
                        }
                    }
                },
                isCancelled = { cancelled },
            )
            if (result is UpdateChecker.DownloadResult.Ok) {
                activity.runOnUiThread {
                    label.text = "설치를 준비하고 있습니다"
                    bar.isIndeterminate = true
                }
                val installError = try {
                    UpdateInstaller.install(activity.applicationContext, apk)
                    null
                } catch (e: Exception) {
                    e
                }
                activity.runOnUiThread {
                    progress.dismiss()
                    busy = false
                    if (installError == null) {
                        toast("설치가 끝나면 앱이 닫힙니다. 닫히면 앱을 다시 눌러 열어 주세요")
                    } else {
                        UpdateInstaller.cleanup(activity.applicationContext)
                        showNotice("새 버전을 설치하지 못했습니다. 잠시 뒤 다시 해 주세요.")
                    }
                }
            } else {
                activity.runOnUiThread {
                    progress.dismiss()
                    busy = false
                    when (result) {
                        UpdateChecker.DownloadResult.HashMismatch ->
                            showNotice("내려받은 파일이 맞지 않아 설치하지 않았습니다")
                        is UpdateChecker.DownloadResult.Failed ->
                            showNotice("새 버전을 내려받지 못했습니다. 인터넷 연결을 확인해 주세요.")
                        else -> Unit // 취소
                    }
                }
            }
        }
    }

    // ── 도움 ───────────────────────────────────────────────────────────────────

    private fun showNotice(msg: String) {
        if (!alive()) return
        dialog = AlertDialog.Builder(activity)
            .setMessage(msg)
            .setPositiveButton("확인", null)
            .show()
    }

    private fun installedVersionCode(): Long =
        try {
            PackageInfoCompat.getLongVersionCode(activity.packageManager.getPackageInfo(activity.packageName, 0))
        } catch (e: Exception) {
            Long.MAX_VALUE // 모르면 새 버전이 없는 것으로 본다
        }

    private fun alive() = !activity.isFinishing && !activity.isDestroyed

    private fun toast(msg: String) = Toast.makeText(activity, msg, Toast.LENGTH_LONG).show()

    private fun dp(v: Int): Int = (v * activity.resources.displayMetrics.density).toInt()

    companion object {
        const val CACHE_DIR = "update"

        // 앱(프로세스) 하나에 하나씩 — 화면이 다시 만들어져도 확인 간격과 진행 중 상태를 지킨다.
        private val worker = Executors.newSingleThreadExecutor()
        @Volatile private var lastCheckAt = 0L
        @Volatile private var busy = false
        private const val MAX_FAILURES = 3
        private var failedCode = 0
        private var failures = 0 // 조용히 바꾸기를 준비하다 실패한 횟수
        @Volatile private var ready: Ready? = null // 받아 둔 새 버전

        /** 조용히 바꾸기가 끝났는데 앱이 살아 있다(막혔다). */
        fun quietEnded() {
            busy = false
        }

        @Volatile private var waitingForPermission: UpdateManifest? = null
    }
}
