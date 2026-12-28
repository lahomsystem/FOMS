package kr.foms.tablet.rec

import android.os.Build
import android.view.MotionEvent

/** MotionEvent → [RecCore] 정수 줄. 안드로이드를 아는 부분은 여기뿐이다. 새 객체를 만들지 않는다. */
internal object RecMotion {
    fun record(core: RecCore, ev: MotionEvent, layer: Int) {
        val n = ev.pointerCount
        val hs = ev.historySize
        val cls = if (Build.VERSION.SDK_INT >= 29) ev.classification else 0
        val ok = core.beginEvent(
            layer, ev.eventTime, ev.downTime, ev.actionMasked, ev.actionIndex, n, hs,
            ev.flags, ev.source, ev.deviceId, ev.buttonState, cls,
        )
        if (!ok) return
        for (h in 0 until hs) {
            val t = ev.getHistoricalEventTime(h)
            for (p in 0 until n) {
                core.putPointer(
                    h, t, ev.getPointerId(p), ev.getToolType(p),
                    ev.getHistoricalX(p, h).toRawBits(), ev.getHistoricalY(p, h).toRawBits(), ev.getHistoricalPressure(p, h).toRawBits(),
                    milli(ev.getHistoricalSize(p, h)),
                    milli(ev.getHistoricalTouchMajor(p, h)), milli(ev.getHistoricalTouchMinor(p, h)),
                    milli(ev.getHistoricalToolMajor(p, h)), milli(ev.getHistoricalToolMinor(p, h)),
                    milli(ev.getHistoricalOrientation(p, h)),
                    milli(ev.getHistoricalAxisValue(MotionEvent.AXIS_DISTANCE, p, h)),
                    milli(ev.getHistoricalAxisValue(MotionEvent.AXIS_TILT, p, h)),
                    RecFormat.RAW_NONE, RecFormat.RAW_NONE,
                )
            }
        }
        val t = ev.eventTime
        val raw = Build.VERSION.SDK_INT >= 29
        for (p in 0 until n) {
            core.putPointer(
                hs, t, ev.getPointerId(p), ev.getToolType(p),
                ev.getX(p).toRawBits(), ev.getY(p).toRawBits(), ev.getPressure(p).toRawBits(),
                milli(ev.getSize(p)),
                milli(ev.getTouchMajor(p)), milli(ev.getTouchMinor(p)),
                milli(ev.getToolMajor(p)), milli(ev.getToolMinor(p)),
                milli(ev.getOrientation(p)),
                milli(ev.getAxisValue(MotionEvent.AXIS_DISTANCE, p)),
                milli(ev.getAxisValue(MotionEvent.AXIS_TILT, p)),
                if (raw) milli(ev.getRawX(p)) else RecFormat.RAW_NONE,
                if (raw) milli(ev.getRawY(p)) else RecFormat.RAW_NONE,
            )
        }
    }

    private fun milli(v: Float): Int = Math.round(v * 1000f)
}
