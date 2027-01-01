package kr.foms.tablet.update

import android.app.Activity
import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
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
import java.util.concurrent.Executors

/**
 * 앱 안에서 새 버전으로 바꾸기(사장님 결정 2026-12-11: "알림이 뜨면 한 번 눌러 설치").
 *
 * 흐름: 앱으로 돌아올 때(30분에 한 번까지) · 켜 둔 동안 3시간마다 → 서버 tablet-version.json 확인 → 더 높으면 묻기 창
 *      → [지금 설치] → (처음 한 번) 설치 허용 설정 → 내려받기 · sha256 확인 → PackageInstaller.
 * 확인 단계의 실패는 모두 조용히 넘긴다. 직원이 쓰는 중이면 묻지 않고 5분 뒤에 다시 본다.
 *
 * [askWriting] 은 지금 쓰던 것이 있는지 알아보고 답을 돌려준다(ShellActivity 가 화면에 묻는다).
 */
class SelfUpdate(private val activity: Activity, private val askWriting: ((Boolean) -> Unit) -> Unit) {

    private val clock = Handler(Looper.getMainLooper())
    private val tick = Runnable { onTick() }
    private var inFront = false
    private var origin = ""
    private var putOff: UpdateManifest? = null // 쓰는 중이라 아직 묻지 않은 새 버전

    private var dialog: AlertDialog? = null
    @Volatile private var cancelled = false

    /** ShellActivity.onResume 에서 지금 열린 서버 주소와 함께 부른다. */
    fun onResume(origin: String) {
        inFront = true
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
        val m = putOff
        if (m != null) offerWhenFree(m) else if (UpdateClock.dueOnResume(lastCheckAt, SystemClock.elapsedRealtime())) check()
        schedule()
    }

    /** 다른 앱으로 갔다. 안 보이는 동안은 확인하지 않는다. */
    fun onPause() {
        inFront = false
        clock.removeCallbacks(tick)
    }

    /** 서버를 바꿨다. 앞 서버의 새 버전은 잊는다. */
    fun onOrigin(origin: String) {
        this.origin = origin
        putOff = null
    }

    private fun onTick() {
        val m = putOff
        if (m != null) offerWhenFree(m) else if (UpdateClock.dueWhileOpen(lastCheckAt, SystemClock.elapsedRealtime())) check()
        schedule()
    }

    private fun schedule() {
        clock.removeCallbacks(tick)
        if (!inFront) return
        clock.postDelayed(tick, UpdateClock.nextWait(lastCheckAt, SystemClock.elapsedRealtime(), putOff != null || busy))
    }

    private fun check() {
        if (busy || origin !in ShellConfig.ALLOWED_ORIGINS) return
        val asked = origin
        lastCheckAt = SystemClock.elapsedRealtime()

        val installed = installedVersionCode()
        busy = true
        worker.execute {
            val found = UpdateChecker.fetch(asked, installed)
            activity.runOnUiThread {
                busy = false
                if (found != null && asked == origin) offerWhenFree(found)
                schedule()
            }
        }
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

        val apk = File(File(activity.cacheDir, CACHE_DIR), "foms-tablet-${m.code}.apk")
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
        @Volatile private var waitingForPermission: UpdateManifest? = null
    }
}
