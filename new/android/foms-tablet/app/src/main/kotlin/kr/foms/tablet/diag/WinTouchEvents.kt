package kr.foms.tablet.diag

import android.os.Build
import android.view.MotionEvent

/** Activity.dispatchTouchEvent 에서 부른다(super 를 부른 뒤 — 획을 여는 DOWN 도 함께 적히게). */
fun WinTouch.noteEvent(ev: MotionEvent) {
    val n = ev.pointerCount
    val tools = IntArray(n) { ev.getToolType(it) }
    val majors = FloatArray(n) { ev.getTouchMajor(it) }
    val m = ev.actionMasked
    val down = if (m == MotionEvent.ACTION_DOWN || m == MotionEvent.ACTION_POINTER_DOWN) ev.actionIndex else -1
    val canceled = m == MotionEvent.ACTION_CANCEL ||
        (Build.VERSION.SDK_INT >= 33 && (ev.flags and MotionEvent.FLAG_CANCELED) != 0)
    note(ev.eventTime, tools, majors, down, canceled)
}

/** 0.4.1: Activity.dispatchGenericMotionEvent 에서 부른다. 펜(지우개 끝 포함)의 HOVER 사건만 PenGap 에 적는다. */
fun PenGap.noteHover(ev: MotionEvent) {
    val kind = when (ev.actionMasked) {
        MotionEvent.ACTION_HOVER_ENTER -> PenGap.ENTER
        MotionEvent.ACTION_HOVER_MOVE -> PenGap.MOVE
        MotionEvent.ACTION_HOVER_EXIT -> PenGap.EXIT
        else -> return
    }
    val t = ev.getToolType(0)
    if (t != MotionEvent.TOOL_TYPE_STYLUS && t != MotionEvent.TOOL_TYPE_ERASER) return
    hover(ev.eventTime, kind)
}
