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
