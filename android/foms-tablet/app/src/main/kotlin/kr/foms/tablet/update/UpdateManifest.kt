package kr.foms.tablet.update

/**
 * 서버의 `/static/app/tablet-version.json` 한 장을 읽어 "새 버전이 있는가"를 정한다.
 *
 * 순수 코틀린만 쓴다(org.json 은 단위 시험에서 빈 껍데기라 쓰지 않는다).
 * 무엇이든 하나라도 어긋나면 null = "새 버전 없음"으로 본다 — 이상한 값으로 설치를 시도하지 않는다.
 */
data class UpdateManifest(
    val code: Int,
    val name: String,
    val url: String,
    val sha256: String,
) {
    companion object {
        /** 내려받기 주소는 이 저장소의 GitHub 릴리스 첨부 파일만 받는다. */
        const val ALLOWED_URL_PREFIX = "https://github.com/lahomsystem/FOMS/releases/download/"

        private const val MAX_BODY_CHARS = 4096
        private const val MAX_URL_CHARS = 512
        private const val MAX_NAME_CHARS = 40
        private val SHA256_RE = Regex("^[0-9a-fA-F]{64}$")
        private val NAME_RE = Regex("^[0-9A-Za-z._+-]+$")

        /** [installedCode] 보다 높은 버전이 올바르게 적혀 있을 때만 값을 돌려준다. */
        fun parseIfNewer(body: String, installedCode: Long): UpdateManifest? {
            if (body.length > MAX_BODY_CHARS) return null
            val obj = try {
                MiniJson.parseObject(body)
            } catch (e: IllegalArgumentException) {
                return null
            }

            val code = (obj["code"] as? Long) ?: return null
            if (code <= 0 || code > Int.MAX_VALUE || code <= installedCode) return null

            val name = (obj["name"] as? String)?.trim() ?: return null
            if (name.isEmpty() || name.length > MAX_NAME_CHARS || !NAME_RE.matches(name)) return null

            val url = obj["url"] as? String ?: return null
            if (!isAllowedUrl(url)) return null

            val sha = obj["sha256"] as? String ?: return null
            if (!SHA256_RE.matches(sha)) return null

            return UpdateManifest(code.toInt(), name, url, sha.lowercase())
        }

        fun isAllowedUrl(url: String): Boolean {
            if (url.length > MAX_URL_CHARS || !url.startsWith(ALLOWED_URL_PREFIX)) return false
            val rest = url.substring(ALLOWED_URL_PREFIX.length)
            // <태그>/<파일>.apk 꼴만. 빈칸 · 조종 문자 · 경로 거슬러 오르기 · 물음표 꼬리는 받지 않는다.
            val parts = rest.split('/')
            if (parts.size != 2 || parts.any { it.isEmpty() || it == "." || it == ".." }) return false
            if (rest.any { it.code <= 0x20 || it.code >= 0x7f || it == '\\' || it == '?' || it == '#' || it == '%' }) return false
            return parts[1].endsWith(".apk")
        }
    }
}

/**
 * 아주 작은 JSON 읽개. 맨 바깥이 객체여야 하고, 값은 문자열 · 정수 · 실수 · 참거짓 · null · 객체 · 배열.
 * 정수는 Long, 실수는 Double 로 돌려준다. 틀린 글은 IllegalArgumentException.
 */
internal object MiniJson {
    fun parseObject(text: String): Map<String, Any?> {
        val p = Parser(text)
        p.skipWs()
        val v = p.readObject()
        p.skipWs()
        if (!p.atEnd()) throw IllegalArgumentException("trailing")
        return v
    }

    private class Parser(private val s: String) {
        private var i = 0
        private var depth = 0

        fun atEnd() = i >= s.length

        fun skipWs() {
            while (i < s.length && (s[i] == ' ' || s[i] == '\n' || s[i] == '\r' || s[i] == '\t' || s[i] == '﻿')) i++
        }

        private fun fail(msg: String): Nothing = throw IllegalArgumentException("$msg at $i")

        private fun expect(c: Char) {
            if (i >= s.length || s[i] != c) fail("expected $c")
            i++
        }

        fun readValue(): Any? {
            skipWs()
            if (i >= s.length) fail("eof")
            return when (s[i]) {
                '{' -> readObject()
                '[' -> readArray()
                '"' -> readString()
                't' -> literal("true", true)
                'f' -> literal("false", false)
                'n' -> literal("null", null)
                else -> readNumber()
            }
        }

        private fun literal(word: String, value: Any?): Any? {
            if (!s.startsWith(word, i)) fail("bad literal")
            i += word.length
            return value
        }

        fun readObject(): Map<String, Any?> {
            if (++depth > 16) fail("too deep")
            expect('{')
            val out = LinkedHashMap<String, Any?>()
            skipWs()
            if (i < s.length && s[i] == '}') {
                i++; depth--; return out
            }
            while (true) {
                skipWs()
                val key = readString()
                skipWs()
                expect(':')
                out[key] = readValue()
                skipWs()
                if (i >= s.length) fail("eof in object")
                when (s[i]) {
                    ',' -> i++
                    '}' -> { i++; depth--; return out }
                    else -> fail("expected , or }")
                }
            }
        }

        private fun readArray(): List<Any?> {
            if (++depth > 16) fail("too deep")
            expect('[')
            val out = ArrayList<Any?>()
            skipWs()
            if (i < s.length && s[i] == ']') {
                i++; depth--; return out
            }
            while (true) {
                out.add(readValue())
                skipWs()
                if (i >= s.length) fail("eof in array")
                when (s[i]) {
                    ',' -> i++
                    ']' -> { i++; depth--; return out }
                    else -> fail("expected , or ]")
                }
            }
        }

        private fun readString(): String {
            if (i >= s.length || s[i] != '"') fail("expected string")
            i++
            val sb = StringBuilder()
            while (true) {
                if (i >= s.length) fail("eof in string")
                val c = s[i++]
                when {
                    c == '"' -> return sb.toString()
                    c == '\\' -> {
                        if (i >= s.length) fail("eof in escape")
                        when (val e = s[i++]) {
                            '"', '\\', '/' -> sb.append(e)
                            'b' -> sb.append('\b')
                            'f' -> sb.append('\u000C')
                            'n' -> sb.append('\n')
                            'r' -> sb.append('\r')
                            't' -> sb.append('\t')
                            'u' -> {
                                if (i + 4 > s.length) fail("short unicode escape")
                                val hex = s.substring(i, i + 4)
                                if (!hex.all { it.isDigit() || it in 'a'..'f' || it in 'A'..'F' }) fail("bad unicode escape")
                                sb.append(hex.toInt(16).toChar())
                                i += 4
                            }
                            else -> fail("bad escape")
                        }
                    }
                    c.code < 0x20 -> fail("control char in string")
                    else -> sb.append(c)
                }
            }
        }

        private fun readNumber(): Any {
            val start = i
            if (i < s.length && s[i] == '-') i++
            val intStart = i
            while (i < s.length && s[i].isAsciiDigit()) i++
            if (i == intStart) fail("bad number")
            if (i - intStart > 1 && s[intStart] == '0') fail("leading zero")
            var isInt = true
            if (i < s.length && s[i] == '.') {
                isInt = false
                i++
                val f = i
                while (i < s.length && s[i].isAsciiDigit()) i++
                if (i == f) fail("bad fraction")
            }
            if (i < s.length && (s[i] == 'e' || s[i] == 'E')) {
                isInt = false
                i++
                if (i < s.length && (s[i] == '+' || s[i] == '-')) i++
                val e = i
                while (i < s.length && s[i].isAsciiDigit()) i++
                if (i == e) fail("bad exponent")
            }
            val text = s.substring(start, i)
            return if (isInt) text.toLongOrNull() ?: fail("int overflow") else text.toDouble()
        }

        private fun Char.isAsciiDigit() = this in '0'..'9'
    }
}
