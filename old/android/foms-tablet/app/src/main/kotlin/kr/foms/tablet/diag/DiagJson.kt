package kr.foms.tablet.diag

import java.math.BigDecimal

/**
 * 획 요약을 JSON 글자로 바꾸는 작은 직렬화기. org.json 은 단위 시험에서 빈 껍데기라 쓰지 않는다.
 * 받는 값: null · String · Boolean · 정수 · Float · Double · Map(키는 글자) · Iterable · FloatArray.
 * 수는 지수 표기 없이 쓴다. 글자는 evaluateJavascript 에 그대로 넣어도 되게 U+2028 · U+2029 까지 이스케이프한다.
 */
object DiagJson {
    fun write(value: Any?): String = StringBuilder().also { append(it, value) }.toString()

    private fun append(sb: StringBuilder, v: Any?) {
        when (v) {
            null -> sb.append("null")
            is String -> quote(sb, v)
            is Boolean -> sb.append(if (v) "true" else "false")
            is Int, is Long, is Short, is Byte -> sb.append(v.toString())
            is Float -> sb.append(if (v.isFinite()) plain(BigDecimal(v.toString())) else "null")
            is Double -> sb.append(if (v.isFinite()) plain(BigDecimal(v.toString())) else "null")
            is Map<*, *> -> {
                sb.append('{')
                var first = true
                for ((k, value) in v) {
                    if (!first) sb.append(',')
                    first = false
                    quote(sb, k.toString())
                    sb.append(':')
                    append(sb, value)
                }
                sb.append('}')
            }
            is Iterable<*> -> {
                sb.append('[')
                var first = true
                for (item in v) {
                    if (!first) sb.append(',')
                    first = false
                    append(sb, item)
                }
                sb.append(']')
            }
            is FloatArray -> append(sb, v.asList())
            else -> quote(sb, v.toString())
        }
    }

    private fun plain(d: BigDecimal): String {
        val s = d.stripTrailingZeros()
        return if (s.signum() == 0) "0" else s.toPlainString()
    }

    private fun quote(sb: StringBuilder, s: String) {
        sb.append('"')
        for (c in s) {
            when {
                c == '"' -> sb.append("\\\"")
                c == '\\' -> sb.append("\\\\")
                c == '\n' -> sb.append("\\n")
                c == '\r' -> sb.append("\\r")
                c == '\t' -> sb.append("\\t")
                c < ' ' || c == ' ' || c == ' ' -> sb.append(String.format(java.util.Locale.ROOT, "\\u%04x", c.code))
                else -> sb.append(c)
            }
        }
        sb.append('"')
    }
}

/**
 * 서버(pen_log.py)가 획 요약 하나에 거는 규칙. 하나라도 어기면 서버가 묶음째 버리므로 줄에 넣기 전에 걸러 낸다.
 * 키 `^[a-z]{1,8}$` · 글자 값 `^[a-z0-9_.-]{1,24}$` · 키 40개까지 · 수 목록 1~64개 · 한 묶음 1~20획.
 */
object DiagRules {
    val KEY = Regex("^[a-z]{1,8}$")
    val STR = Regex("^[a-z0-9_.-]{1,24}$")
    const val MAX_KEYS = 40
    const val MAX_LIST = 64
    const val MAX_BATCH = 20

    fun valid(summary: Map<String, Any?>): Boolean =
        summary.size in 1..MAX_KEYS && summary.all { (k, v) -> KEY.matches(k) && validValue(v) }

    private fun validValue(v: Any?): Boolean = when (v) {
        is String -> STR.matches(v)
        is Number -> finite(v)
        is List<*> -> v.size in 1..MAX_LIST && v.all { it is Number && finite(it) }
        else -> false
    }

    private fun finite(n: Number): Boolean = when (n) {
        is Float -> n.isFinite()
        is Double -> n.isFinite()
        else -> true
    }
}
