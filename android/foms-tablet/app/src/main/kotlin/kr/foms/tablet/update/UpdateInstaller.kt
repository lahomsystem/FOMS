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

    /** 메인 스레드가 아닌 곳에서 부른다(파일 복사). 실패하면 예외. */
    fun install(context: Context, apk: File) {
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(context.packageName)
            setSize(apk.length())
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
                val intent = Intent(context, InstallResultReceiver::class.java).setAction(ACTION_INSTALL_RESULT)
                // 시스템이 결과 값을 채워 넣어야 하므로 MUTABLE(대상이 정해진 명시적 인텐트라 안전하다).
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                    (if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0)
                val pending = PendingIntent.getBroadcast(context, sessionId, intent, flags)
                session.commit(pending.intentSender)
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
