package kr.foms.tablet

import android.content.Context
import android.net.Uri
import kr.foms.tablet.shell.isStoredPicture

/**
 * ERP 껍데기가 여는 주소와 고른 서버 기억. 주소 상수는 이 파일 한 곳에만 둔다.
 * 주소 확인 2026-12-10: 두 서버 모두 /login 200, /erp/production/home 302(로그인으로).
 */
object ShellConfig {
    const val PRODUCTION_ORIGIN = "https://lahom-production.up.railway.app"
    const val STAGING_ORIGIN = "https://lahom-dev.up.railway.app"

    /** 생산 첫 화면. 서버 Blueprint 접두어 /erp 가 붙은 주소다(접두어 없는 /production/home 은 404). */
    const val START_PATH = "/erp/production/home"

    /** 허용 출처는 이 둘뿐이다 — 다리(WebMessageListener) · 문서 시작 스크립트 · 바깥 링크 판정이 모두 이것을 쓴다. */
    val ALLOWED_ORIGINS: Set<String> = setOf(PRODUCTION_ORIGIN, STAGING_ORIGIN)

    private val ALLOWED_HOSTS: Set<String> = ALLOWED_ORIGINS.map { Uri.parse(it).host.orEmpty() }.toSet()

    private const val PREFS = "foms_shell"
    private const val KEY_ORIGIN = "origin"

    /** 저장된 서버. 저장값이 허용 목록에 없으면(손상 · 옛 값) 운영으로 돌아간다. */
    fun savedOrigin(context: Context): String {
        val saved = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY_ORIGIN, null)
        return if (saved != null && saved in ALLOWED_ORIGINS) saved else PRODUCTION_ORIGIN
    }

    fun saveOrigin(context: Context, origin: String) {
        require(origin in ALLOWED_ORIGINS)
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(KEY_ORIGIN, origin).apply()
    }

    fun startUrl(origin: String): String = origin + START_PATH

    /** https 이고 호스트가 ERP 두 주소 중 하나인가(포트가 다르면 아니다). */
    fun isErpUri(uri: Uri): Boolean =
        uri.scheme == "https" && uri.host in ALLOWED_HOSTS && (uri.port == -1 || uri.port == 443)

    /** ERP 가 넘겨준 파일 창고의 그림인가. 이것은 바깥 브라우저가 아니라 앱 안에서 연다. */
    fun isStoredPicture(uri: Uri): Boolean = isStoredPicture(uri.scheme, uri.host, uri.port, uri.path)
}
