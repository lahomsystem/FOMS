package kr.foms.tablet.save

import android.app.Activity
import android.content.ContentValues
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.widget.Toast
import org.json.JSONException
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.util.concurrent.Executors

/**
 * 웹 화면이 그 자리에서 만든 파일(blob: · data: 주소 — 출고표 그림 등)을 Download 폴더에 저장한다.
 *
 * 왜 따로 받나: 안드로이드 DownloadManager 는 http(s) 주소만 받는다. blob: 은 그 페이지 안에서만 읽히므로
 * 문서 시작 스크립트([SCRIPT])가 <a download> 누름을 잡아 내용을 읽고, 다리(FomsTabletNative)로 넘긴다.
 */
class PageSave(private val activity: Activity) {

    private val worker = Executors.newSingleThreadExecutor()

    /** 저장 메시지였으면 true. 다른 메시지(잉크 등)는 손대지 않고 false. */
    fun onMessage(raw: String): Boolean {
        if (!raw.startsWith(PREFIX)) return false
        worker.execute {
            val text = try {
                val file = SavedFile.parse(JSONObject(raw))
                val saved = try {
                    write(file)
                } catch (e: RuntimeException) {
                    // 같은 이름이 목록에 남아 부딪히거나(SQLiteConstraint) 너무 많이 쌓인 때(IllegalState) — 시각을 붙여 한 번 더
                    write(file.withSuffix(LocalTime.now().format(DateTimeFormatter.ofPattern("HHmmss"))))
                }
                "저장했습니다: $saved\n갤러리나 파일 앱의 Download 폴더에서 볼 수 있습니다."
            } catch (e: JSONException) {
                FAIL
            } catch (e: RuntimeException) {
                FAIL // 저장 실패로 앱이 꺼지면 안 된다
            } catch (e: IOException) {
                "저장하지 못했습니다. 태블릿 저장 공간을 확인해 주세요."
            } catch (e: OutOfMemoryError) {
                FAIL
            }
            activity.runOnUiThread { Toast.makeText(activity, text, Toast.LENGTH_LONG).show() }
        }
        return true
    }

    fun onDestroy() = worker.shutdown() // 이미 받은 저장은 끝까지 한다

    /** 저장하고 실제 파일 이름을 돌려준다(같은 이름이 있으면 안드로이드가 "이름 (1).png" 로 바꾼다). */
    private fun write(file: SavedFile): String {
        if (Build.VERSION.SDK_INT < 29) {
            val dir = activity.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) ?: throw IOException("no storage")
            File(dir, file.name).writeBytes(file.bytes)
            return file.name
        }
        val resolver = activity.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, file.name)
            put(MediaStore.Downloads.MIME_TYPE, file.mime)
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: throw IOException("insert failed")
        try {
            (resolver.openOutputStream(uri) ?: throw IOException("open failed")).use { it.write(file.bytes) }
            resolver.update(uri, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
        } catch (e: Exception) {
            resolver.delete(uri, null, null) // 쓰다 만 빈 파일을 남기지 않는다
            throw e
        }
        return resolver.query(uri, arrayOf(MediaStore.Downloads.DISPLAY_NAME), null, null, null)
            ?.use { if (it.moveToFirst()) it.getString(0) else null } ?: file.name
    }

    companion object {
        private const val FAIL = "이미지나 파일을 저장하지 못했습니다. 다시 눌러 주세요."
        private const val PREFIX = "{\"t\":\"save\"," // SCRIPT 의 JSON.stringify 가 t 를 맨 앞에 쓴다

        /**
         * 문서 시작 스크립트 조각. 변수 n = FomsTabletNative.
         * 화면 코드는 대개 문서에 붙이지 않은 <a> 를 만들어 click() 하므로 그 길(click 덮기)과 직접 누르는 길을 다 잡는다.
         * 내용 읽기는 누른 그 자리에서 시작한다 — 화면 코드가 바로 뒤에 revokeObjectURL 을 불러도 읽힌다.
         */
        const val SCRIPT = "if(n&&typeof n.postMessage==='function'){" +
            "var grab=function(e){" +
            "var a=e.target&&e.target.closest?e.target.closest('a[download]'):null;" +
            "if(!a||e.defaultPrevented||!/^(blob|data):/.test(a.href))return;" +
            "e.preventDefault();" +
            "var name=a.download;" +
            "var send=function(d){n.postMessage(JSON.stringify({t:'save',name:name,data:d}));};" +
            "fetch(a.href).then(function(r){return r.blob();}).then(function(b){" +
            "var f=new FileReader();f.onload=function(){send(f.result);};f.onerror=function(){send('');};f.readAsDataURL(b);" +
            "}).catch(function(){send('');});};" +
            "window.addEventListener('click',grab);" +
            "var click=HTMLElement.prototype.click;" +
            "HTMLAnchorElement.prototype.click=function(){" +
            "if(!this.isConnected)this.addEventListener('click',grab,{once:true});" +
            "return click.call(this);};}"
    }
}
