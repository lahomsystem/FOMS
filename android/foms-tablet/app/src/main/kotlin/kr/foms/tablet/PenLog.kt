package kr.foms.tablet

import android.content.Context
import java.io.BufferedWriter
import java.io.File
import java.io.FileOutputStream
import java.io.OutputStreamWriter
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * 원신호 한 줄 한 줄을 앱 캐시 파일에 바로 적는 기록기.
 * 메모리에 쌓지 않으므로 오래 켜 둬도 부담이 없다.
 */
class PenLog(context: Context) {
    private val dir = File(context.cacheDir, "pen").apply { mkdirs() }
    private val logFile = File(dir, "pen_log.csv")
    private var writer: BufferedWriter = open(append = logFile.exists() && logFile.length() > 0)

    /** 지금까지 적은 표본 줄 수(머리글 제외). */
    var lines: Int = 0
        private set

    private fun open(append: Boolean): BufferedWriter {
        val w = BufferedWriter(OutputStreamWriter(FileOutputStream(logFile, append), Charsets.UTF_8), 64 * 1024)
        if (!append) {
            // 엑셀에서 한글이 깨지지 않도록 BOM 을 붙인다.
            w.write("\uFEFF")
            w.write(HEADER)
            w.write("\n")
        }
        return w
    }

    fun write(line: CharSequence) {
        writer.append(line).append('\n')
        lines++
    }

    fun clear() {
        runCatching { writer.close() }
        logFile.delete()
        writer = open(append = false)
        lines = 0
    }

    /** 공유할 사본 파일을 만든다. 기록이 없으면 null. */
    fun exportCopy(deviceTag: String): File? {
        if (lines == 0) return null
        writer.flush()
        dir.listFiles { f -> f.name.startsWith("pen_export_") }?.forEach { it.delete() }
        val stamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())
        val safeTag = deviceTag.replace(Regex("[^A-Za-z0-9._-]+"), "_")
        val out = File(dir, "pen_export_${safeTag}_$stamp.csv")
        logFile.copyTo(out, overwrite = true)
        return out
    }

    companion object {
        const val HEADER =
            "phase,t_ms,action,action_pointer_id,pointer_id,tool,x,y,pressure,size," +
                "touch_major,touch_minor,distance,tilt,orientation,button_state,canceled,historical"
    }
}
