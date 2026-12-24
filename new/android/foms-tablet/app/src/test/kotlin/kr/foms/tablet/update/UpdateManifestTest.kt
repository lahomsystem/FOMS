package kr.foms.tablet.update

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class UpdateManifestTest {

    private val sha = "a".repeat(32) + "0123456789ABCDEF0123456789abcdef"
    private val url = "https://github.com/lahomsystem/FOMS/releases/download/tablet-v0.3.1/foms-tablet-0.3.1.apk"

    private fun body(
        code: String = "4",
        name: String = "\"0.3.1\"",
        url: String = "\"${this.url}\"",
        sha256: String = "\"$sha\"",
    ) = """{"code":$code,"name":$name,"url":$url,"sha256":$sha256}"""

    @Test
    fun newerVersionIsAccepted() {
        val m = UpdateManifest.parseIfNewer(body(), installedCode = 3)
        assertNotNull(m)
        assertEquals(4, m!!.code)
        assertEquals("0.3.1", m.name)
        assertEquals(url, m.url)
        assertEquals(sha.lowercase(), m.sha256)
    }

    @Test
    fun whitespaceExtraKeysAndEscapesAreFine() {
        val text = "﻿ {\n \"code\" : 12 ,\"note\":[1,2.5,{\"x\":null}],\"ok\":true,\n" +
            "\"name\":\"0.4.0\",\"url\":\"https:\\/\\/github.com\\/lahomsystem\\/FOMS\\/releases\\/download\\/t\\/a.apk\"," +
            "\"sha256\":\"$sha\"}\n"
        val m = UpdateManifest.parseIfNewer(text, installedCode = 4)
        assertNotNull(m)
        assertEquals("https://github.com/lahomsystem/FOMS/releases/download/t/a.apk", m!!.url)
    }

    @Test
    fun codeNotGreaterThanInstalledMeansNoUpdate() {
        assertNull(UpdateManifest.parseIfNewer(body(code = "4"), installedCode = 4))
        assertNull(UpdateManifest.parseIfNewer(body(code = "3"), installedCode = 4))
        assertNull(UpdateManifest.parseIfNewer(body(code = "0"), installedCode = -1))
        assertNull(UpdateManifest.parseIfNewer(body(code = "-5"), installedCode = -10))
    }

    @Test
    fun codeMustBeAnInteger() {
        assertNull(UpdateManifest.parseIfNewer(body(code = "\"5\""), 3))
        assertNull(UpdateManifest.parseIfNewer(body(code = "5.0"), 3))
        assertNull(UpdateManifest.parseIfNewer(body(code = "1e3"), 3))
        assertNull(UpdateManifest.parseIfNewer(body(code = "99999999999"), 3)) // Int 를 넘는다
        assertNull(UpdateManifest.parseIfNewer(body(code = "99999999999999999999999"), 3))
        assertNull(UpdateManifest.parseIfNewer(body(code = "null"), 3))
    }

    @Test
    fun urlOutsideAllowlistMeansNoUpdate() {
        val bad = listOf(
            "http://github.com/lahomsystem/FOMS/releases/download/t/a.apk", // http
            "https://github.com/someone/FOMS/releases/download/t/a.apk", // 다른 저장소
            "https://github.com/lahomsystem/FOMS2/releases/download/t/a.apk",
            "https://github.com.evil.example/lahomsystem/FOMS/releases/download/t/a.apk",
            "https://evil.example/https://github.com/lahomsystem/FOMS/releases/download/t/a.apk",
            "https://GITHUB.com/lahomsystem/FOMS/releases/download/t/a.apk",
            "https://github.com/lahomsystem/FOMS/releases/download/a.apk", // 태그 없음
            "https://github.com/lahomsystem/FOMS/releases/download/t/../../x/a.apk",
            "https://github.com/lahomsystem/FOMS/releases/download/t/a.apk?x=1",
            "https://github.com/lahomsystem/FOMS/releases/download/t/a b.apk",
            "https://github.com/lahomsystem/FOMS/releases/download/t/a.zip",
            "https://github.com/lahomsystem/FOMS/releases/download/t/%2e%2e.apk",
            "",
        )
        for (u in bad) {
            assertNull(u, UpdateManifest.parseIfNewer(body(url = "\"$u\""), 3))
        }
        assertNull(UpdateManifest.parseIfNewer(body(url = "42"), 3))
    }

    @Test
    fun badSha256MeansNoUpdate() {
        val bad = listOf(
            "", "abc", "a".repeat(63), "a".repeat(65), "g".repeat(64),
            " " + "a".repeat(63), "a".repeat(62) + "\\n",
        )
        for (s in bad) {
            assertNull(s, UpdateManifest.parseIfNewer(body(sha256 = "\"$s\""), 3))
        }
        assertNull(UpdateManifest.parseIfNewer(body(sha256 = "null"), 3))
    }

    @Test
    fun badNameMeansNoUpdate() {
        assertNull(UpdateManifest.parseIfNewer(body(name = "\"\""), 3))
        assertNull(UpdateManifest.parseIfNewer(body(name = "\"<b>x</b>\""), 3))
        assertNull(UpdateManifest.parseIfNewer(body(name = "\"" + "1".repeat(41) + "\""), 3))
        assertNull(UpdateManifest.parseIfNewer(body(name = "7"), 3))
    }

    @Test
    fun missingFieldsMeanNoUpdate() {
        assertNull(UpdateManifest.parseIfNewer("""{"code":4,"name":"0.3.1","url":"$url"}""", 3))
        assertNull(UpdateManifest.parseIfNewer("""{"name":"0.3.1","url":"$url","sha256":"$sha"}""", 3))
        assertNull(UpdateManifest.parseIfNewer("{}", 3))
    }

    @Test
    fun malformedJsonMeansNoUpdate() {
        val good = body()
        val bad = listOf(
            "",
            "   ",
            "null",
            "[]",
            "[$good]",
            good.dropLast(1), // 닫는 괄호 없음
            "$good,",
            "$good {}",
            good.replace("\"code\":4,", "\"code\":4,,"),
            good.replace("\"code\"", "code"),
            good.replace("\"code\":4", "\"code\":04"),
            good.replace("\"code\":4", "\"code\":"),
            "{\"code\":4,\"name\":\"0.3.1\\x\"}",
            "{\"name\":\"\u0001\"}",
            "<html>Not Found</html>",
            "{" + "\"a\":{".repeat(40) + "}".repeat(41),
            "{\"code\":4,\"name\":\"a" + "b".repeat(5000) + "\"}",
        )
        for (b in bad) {
            assertNull(b.take(60), UpdateManifest.parseIfNewer(b, 3))
        }
    }
}
