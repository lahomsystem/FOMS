package kr.foms.tablet.shell

/*
 * 껍데기 화면(ShellActivity)의 판단만 모은 곳. 안드로이드 기능을 부르지 않아 단위 시험에서 그대로 돌린다.
 * 시간은 부르는 쪽이 넘긴다.
 */

/** 고른 사진 모으기: 여러 장은 clipData 에, 한 장은 data 에 온다. 같은 것은 한 번만, 고른 차례대로. */
fun <T : Any> pickedFiles(clip: List<T?>, single: T?): List<T> = (clip + single).filterNotNull().distinct()

/**
 * 오류 안내 막을 언제 걷을지.
 * WebView 는 서버 오류를 먼저 알리고 그 오류 쪽의 '시작'을 뒤이어 알린다. 그 시작 때 막을 걷으면 안내가 곧바로 사라진다.
 */
class NavError {
    var url: String? = null
        private set
    private var fresh = false
    val showing: Boolean get() = url != null

    fun failed(at: String) {
        url = at
        fresh = true
    }

    /** 새 쪽이 열리기 시작했다. 막을 걷어야 하면 true. */
    fun started(at: String): Boolean {
        if (fresh && same(at)) {
            fresh = false
            return false
        }
        clear()
        return true
    }

    fun finished(at: String) {
        if (same(at)) fresh = false
    }

    /** 막을 걷고, 다시 열 주소를 돌려준다. */
    fun clear(): String? = url.also {
        url = null
        fresh = false
    }

    private fun same(at: String) = url?.substringBefore('#') == at.substringBefore('#')
}

/** 숨은 메뉴: 왼쪽 위 모서리를 손가락 하나로 움직이지 않고 [holdMs] 동안 누르고 있어야 열린다. */
class CornerHold(private val w: Float, private val h: Float, private val slop: Float, val holdMs: Long = HOLD_MS) {
    private var x = 0f
    private var y = 0f
    private var since = -1L
    val holding: Boolean get() = since >= 0

    /** 첫 손가락이 닿았다. 재기 시작했으면 true. */
    fun down(atX: Float, atY: Float, finger: Boolean, now: Long): Boolean {
        since = -1
        if (!finger || atX > w || atY > h) return false
        x = atX
        y = atY
        since = now
        return true
    }

    fun move(atX: Float, atY: Float) {
        if (Math.abs(atX - x) > slop || Math.abs(atY - y) > slop) cancel()
    }

    /** 손을 뗐거나 손가락이 더 닿았다. */
    fun cancel() {
        since = -1
    }

    /** 다 눌렀으면 true. 한 번 누름에 한 번만. */
    fun take(now: Long): Boolean {
        if (since < 0 || now - since < holdMs) return false
        since = -1
        return true
    }

    companion object {
        const val HOLD_MS = 5000L
    }
}

/** 멈춘 화면: 답이 없는 채로 [limitMs] 가 지나면 화면을 다시 띄운다. 창이 떠 있는 동안은 재지 않는다. */
class PageHang(private val limitMs: Long = LIMIT_MS) {
    private var since = -1L

    /** 답이 없다는 알림(멈춰 있는 동안 되풀이해서 온다). 다시 띄울 때가 됐으면 true. */
    fun silent(now: Long, inFront: Boolean): Boolean {
        if (!inFront) {
            since = -1
            return false
        }
        if (since < 0) since = now
        if (now - since < limitMs) return false
        since = -1
        return true
    }

    fun answered() {
        since = -1
    }

    companion object {
        const val LIMIT_MS = 25_000L
    }
}

private val PICTURE = Regex("\\.(png|jpe?g|webp|gif)$", RegexOption.IGNORE_CASE)
private const val FILE_STORE = ".r2.cloudflarestorage.com"

/** ERP 가 넘겨준 파일 창고의 그림인가(재제작 도면 등). 이것만 앱 안에서 연다. PDF 는 WebView 가 못 그린다. */
fun isStoredPicture(scheme: String?, host: String?, port: Int, path: String?): Boolean =
    scheme == "https" && (port == -1 || port == 443) &&
        host.orEmpty().endsWith(FILE_STORE) && PICTURE.containsMatchIn(path.orEmpty())
