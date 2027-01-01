package kr.foms.tablet.update

import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * 새 버전 확인과 APK 내려받기. 둘 다 오래 걸리는 일이라 메인 스레드가 아닌 곳에서만 부른다.
 * 실패는 모두 조용히 넘긴다(확인 = null, 내려받기 = 실패 결과).
 */
object UpdateChecker {
    const val VERSION_PATH = "/static/app/tablet-version.json"

    private const val TIMEOUT_MS = 10_000
    private const val MAX_REDIRECTS = 5
    private const val MAX_APK_BYTES = 200L * 1024 * 1024

    /** `<origin>/static/app/tablet-version.json?t=<지금>` 을 읽어 더 높은 버전이면 돌려준다. */
    fun fetch(origin: String, installedCode: Long): UpdateManifest? = look(origin, installedCode).found

    /** [reached] 가 거짓이면 서버에 닿지 못한 것이라 새 버전이 있는지 모른다. */
    class Look(val reached: Boolean, val found: UpdateManifest?)

    fun look(origin: String, installedCode: Long): Look =
        try {
            val conn = URL("$origin$VERSION_PATH?t=${System.currentTimeMillis()}").openConnection() as HttpURLConnection
            try {
                conn.connectTimeout = TIMEOUT_MS
                conn.readTimeout = TIMEOUT_MS
                conn.instanceFollowRedirects = false
                conn.useCaches = false
                conn.setRequestProperty("Cache-Control", "no-cache")
                conn.setRequestProperty("Accept", "application/json")
                if (conn.responseCode != HttpURLConnection.HTTP_OK) {
                    Look(false, null)
                } else {
                    val body = conn.inputStream.use { input ->
                        val buf = input.readNBytesCompat(8 * 1024)
                        String(buf, Charsets.UTF_8)
                    }
                    Look(true, UpdateManifest.parseIfNewer(body, installedCode))
                }
            } finally {
                conn.disconnect()
            }
        } catch (e: Exception) {
            Look(false, null)
        }

    sealed class DownloadResult {
        object Ok : DownloadResult()
        object Cancelled : DownloadResult()
        object HashMismatch : DownloadResult()
        data class Failed(val reason: String) : DownloadResult()
    }

    /**
     * [m] 의 APK 를 [dest] 에 받는다. https 로만, 넘겨주기(redirect)도 https 일 때만 따라간다.
     * 받으면서 sha256 을 재고, 맞지 않으면 파일을 지운다.
     * [onProgress] 는 (받은 바이트, 전체 바이트 또는 -1) 로 불린다.
     */
    fun download(
        m: UpdateManifest,
        dest: File,
        onProgress: (Long, Long) -> Unit,
        isCancelled: () -> Boolean,
    ): DownloadResult {
        dest.parentFile?.mkdirs()
        dest.delete()
        var url = URL(m.url)
        try {
            var redirects = 0
            while (true) {
                if (url.protocol != "https") return DownloadResult.Failed("https 아님")
                val conn = url.openConnection() as HttpURLConnection
                try {
                    conn.connectTimeout = TIMEOUT_MS
                    conn.readTimeout = 30_000
                    conn.instanceFollowRedirects = false
                    conn.useCaches = false
                    val status = conn.responseCode
                    if (status in 300..399) {
                        val location = conn.getHeaderField("Location") ?: return DownloadResult.Failed("넘겨줄 곳 없음")
                        if (++redirects > MAX_REDIRECTS) return DownloadResult.Failed("넘겨주기가 너무 많음")
                        url = URL(url, location)
                        continue
                    }
                    if (status != HttpURLConnection.HTTP_OK) return DownloadResult.Failed("HTTP $status")
                    val total = conn.contentLengthLong
                    if (total > MAX_APK_BYTES) return DownloadResult.Failed("파일이 너무 큼")
                    val digest = MessageDigest.getInstance("SHA-256")
                    var done = 0L
                    var lastReport = 0L
                    conn.inputStream.use { input ->
                        dest.outputStream().use { out ->
                            val buf = ByteArray(64 * 1024)
                            while (true) {
                                if (isCancelled()) {
                                    out.close()
                                    dest.delete()
                                    return DownloadResult.Cancelled
                                }
                                val n = input.read(buf)
                                if (n < 0) break
                                out.write(buf, 0, n)
                                digest.update(buf, 0, n)
                                done += n
                                if (done > MAX_APK_BYTES) throw IOException("too big")
                                if (done - lastReport >= 256 * 1024) {
                                    lastReport = done
                                    onProgress(done, total)
                                }
                            }
                        }
                    }
                    onProgress(done, total)
                    if (total >= 0 && done != total) {
                        dest.delete()
                        return DownloadResult.Failed("덜 받음")
                    }
                    val actual = digest.digest().joinToString("") { "%02x".format(it) }
                    if (actual != m.sha256) {
                        dest.delete()
                        return DownloadResult.HashMismatch
                    }
                    return DownloadResult.Ok
                } finally {
                    conn.disconnect()
                }
            }
        } catch (e: Exception) {
            dest.delete()
            return DownloadResult.Failed(e.javaClass.simpleName)
        }
    }

    private fun java.io.InputStream.readNBytesCompat(max: Int): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buf = ByteArray(2048)
        while (out.size() <= max) {
            val n = read(buf)
            if (n < 0) break
            out.write(buf, 0, n)
        }
        return out.toByteArray()
    }
}
