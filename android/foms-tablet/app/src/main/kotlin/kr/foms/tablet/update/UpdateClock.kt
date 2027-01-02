package kr.foms.tablet.update

/** 새 버전을 언제 확인하고 언제 다시 물을지. 시각은 켜진 뒤 흐른 ms 다. */
object UpdateClock {
    /** 앱으로 돌아왔을 때는 30분에 한 번까지만 확인한다. */
    const val RESUME_GAP_MS = 30L * 60 * 1000

    /** 계속 켜 둔 태블릿은 3시간마다 확인한다. */
    const val OPEN_GAP_MS = 3L * 60 * 60 * 1000

    /** 쓰는 중이라 미룬 알림은 5분 뒤에 다시 본다. */
    const val BUSY_GAP_MS = 5L * 60 * 1000

    fun dueOnResume(last: Long, now: Long): Boolean = last == 0L || now - last >= RESUME_GAP_MS

    fun dueWhileOpen(last: Long, now: Long): Boolean = now - last >= OPEN_GAP_MS

    /** 앞 화면에 있는 동안 다음에 깨어날 때까지의 ms. */
    fun nextWait(last: Long, now: Long, waiting: Boolean): Long =
        if (waiting) BUSY_GAP_MS else (OPEN_GAP_MS - (now - last)).coerceIn(1000L, OPEN_GAP_MS)
}
