package kr.foms.tablet.save

import org.json.JSONObject
import java.util.Base64

/** 웹이 보낸 저장 메시지 {t:'save', name, data:'data:<mime>;base64,<내용>'} 를 푼 것. */
class SavedFile(val name: String, val mime: String, val bytes: ByteArray) {
    /** 확장자 앞에 _suffix 를 붙인 같은 파일. */
    fun withSuffix(suffix: String): SavedFile {
        val dot = name.lastIndexOf('.').takeIf { it > 0 } ?: name.length
        return SavedFile(name.substring(0, dot) + "_" + suffix + name.substring(dot), mime, bytes)
    }

    companion object {
        fun parse(o: JSONObject): SavedFile = of(o.optString("name"), o.optString("data"))

        /** 꼴이 틀리거나 내용이 비면 IllegalArgumentException. */
        fun of(name: String, dataUrl: String): SavedFile {
            val comma = dataUrl.indexOf(',')
            require(dataUrl.startsWith("data:") && comma > 0) { "not a data url" }
            val head = dataUrl.substring(5, comma)
            require(head.endsWith(";base64")) { "not base64" }
            val bytes = Base64.getDecoder().decode(dataUrl.substring(comma + 1))
            require(bytes.isNotEmpty()) { "empty" }
            val mime = head.substringBefore(';').ifEmpty { "application/octet-stream" }
            return SavedFile(safeName(name), mime, bytes)
        }

        /** 폴더를 벗어나거나 파일 이름에 못 쓰는 글자를 밑줄로 바꾼다. */
        fun safeName(raw: String): String =
            raw.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim().trimStart('.').takeLast(120).ifEmpty { "FOMS" }
    }
}
