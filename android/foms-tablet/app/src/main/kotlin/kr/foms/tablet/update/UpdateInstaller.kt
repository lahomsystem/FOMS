package kr.foms.tablet.update

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import android.widget.Toast
import kr.foms.tablet.ShellActivity
import java.io.File

/**
 * 받은 APK 를 PackageInstaller 세션으로 설치한다(FileProvider 를 쓰지 않는다).
 * 결과는 [InstallResultReceiver] 가 받는다. 이 앱이 자기 자신을 바꾸므로, 설치가 끝나는 순간 앱은 닫힌다.
 */
object UpdateInstaller {
    const val ACTION_INSTALL_RESULT = "kr.foms.tablet.update.INSTALL_RESULT"

    private const val EXTRA_QUIET_CODE = "quiet_code"
    private const val PREFS = "foms_update"
    private const val KEY_NEEDS_TAP = "needs_tap_code"

    /** 누르는 창 없이 바꿀 수 있는가. [code] 를 조용히 바꾸려다 막힌 적이 있으면 다시 하지 않고 묻는다. */
    fun canBeQuiet(context: Context, code: Int): Boolean =
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.S &&
            context.packageManager.canRequestPackageInstalls() &&
            prefs(context).getInt(KEY_NEEDS_TAP, 0) != code

    fun needsTap(context: Context, code: Int) = prefs(context).edit().putInt(KEY_NEEDS_TAP, code).apply()

    fun quietCode(intent: Intent): Int = intent.getIntExtra(EXTRA_QUIET_CODE, 0)

    private fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    /**
     * 메인 스레드가 아닌 곳에서 부른다(파일 복사). 실패하면 예외.
     * [quietCode] 가 0 보다 크면 그 버전을 누르는 창 없이 바꾼다.
     * 파일을 다 옮긴 뒤 [stillOk] 를 다시 보고, 아니면 바꾸지 않고 false 를 돌려준다(그사이 돌아와 쓰고 있을 수 있다).
     */
    fun install(context: Context, apk: File, quietCode: Int = 0, stillOk: () -> Boolean = { true }): Boolean {
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(context.packageName)
            setSize(apk.length())
            if (quietCode > 0 && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
            }
        }
        val sessionId = installer.createSession(params)
        installer.openSession(sessionId).use { session ->
            try {
                apk.inputStream().use { input ->
                    session.openWrite("base.apk", 0, apk.length()).use { out ->
                        input.copyTo(out, 64 * 1024)
                        session.fsync(out)
                    }
                }
                val intent = Intent(context, InstallResultReceiver::class.java).setAction(ACTION_INSTALL_RESULT).putExtra(EXTRA_QUIET_CODE, quietCode)
                // 시스템이 결과 값을 채워 넣어야 하므로 MUTABLE(대상이 정해진 명시적 인텐트라 안전하다).
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                    (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0)
                val pending = PendingIntent.getBroadcast(context, sessionId, intent, flags)
                if (!stillOk()) {
                    session.abandon()
                    return false
                }
                session.commit(pending.intentSender)
                return true
            } catch (e: Exception) {
                session.abandon()
                throw e
            }
        }
    }

    fun cleanup(context: Context) {
        File(context.cacheDir, SelfUpdate.CACHE_DIR).listFiles()?.forEach { it.delete() }
    }
}

/** PackageInstaller 가 알려 주는 설치 결과. 확인 화면이 필요하면 띄운다. */
class InstallResultReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != UpdateInstaller.ACTION_INSTALL_RESULT) return
        val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
        val quiet = UpdateInstaller.quietCode(intent)
        if (quiet > 0) {
            // 조용히 바꾸지 못했다. 아무도 안 보는 때라 창이나 글을 띄우지 않고, 다음에 앱을 열면 묻는다.
            if (status != PackageInstaller.STATUS_SUCCESS) UpdateInstaller.needsTap(context, quiet)
            if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                val id = intent.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, -1)
                try {
                    context.packageManager.packageInstaller.abandonSession(id)
                } catch (e: Exception) {
                    // 이미 끝난 설치다.
                }
            }
            SelfUpdate.quietEnded()
            UpdateInstaller.cleanup(context)
            return
        }
        when (status) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                val confirm: Intent? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                } else {
                    @Suppress("DEPRECATION")
                    intent.getParcelableExtra(Intent.EXTRA_INTENT)
                }
                if (confirm == null) {
                    toast(context, "설치 확인 화면을 열지 못했습니다")
                    return
                }
                try {
                    context.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                } catch (e: Exception) {
                    toast(context, "설치 확인 화면을 열지 못했습니다")
                }
            }
            PackageInstaller.STATUS_SUCCESS -> {
                // 보통은 이 앱이 바뀌면서 닫혀 여기까지 오지 않는다.
                UpdateInstaller.cleanup(context)
            }
            PackageInstaller.STATUS_FAILURE_ABORTED -> {
                UpdateInstaller.cleanup(context)
                toast(context, "설치를 취소했습니다")
            }
            PackageInstaller.STATUS_FAILURE_STORAGE -> {
                UpdateInstaller.cleanup(context)
                toast(context, "저장 공간이 모자라 설치하지 못했습니다")
            }
            PackageInstaller.STATUS_FAILURE_CONFLICT,
            PackageInstaller.STATUS_FAILURE_INCOMPATIBLE,
            PackageInstaller.STATUS_FAILURE_INVALID -> {
                UpdateInstaller.cleanup(context)
                toast(context, "이 태블릿에는 새 버전을 설치할 수 없습니다. 담당자에게 알려 주세요")
            }
            else -> {
                UpdateInstaller.cleanup(context)
                toast(context, "새 버전을 설치하지 못했습니다")
            }
        }
    }

    private fun toast(context: Context, msg: String) {
        Toast.makeText(context, msg, Toast.LENGTH_LONG).show()
    }
}

/**
 * 새 버전으로 바뀐 직후 한 번 불린다. 바뀌면서 앱이 닫히므로 다시 띄워 본다.
 * 안드로이드 10 이상은 백그라운드에서 화면을 여는 것을 막을 수 있어, 막히면 조용히 넘긴다(직접 앱을 눌러 열면 된다).
 */
class PackageReplacedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
        UpdateInstaller.cleanup(context)
        try {
            context.startActivity(
                Intent(context, ShellActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
        } catch (e: Exception) {
            // 막히면 그만이다.
        }
    }
}
