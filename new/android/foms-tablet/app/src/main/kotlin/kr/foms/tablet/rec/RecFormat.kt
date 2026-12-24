package kr.foms.tablet.rec

import java.io.ByteArrayOutputStream
import java.util.zip.GZIPOutputStream

/**
 * 0.4.2 펜 점 단위 녹화의 글 형식(정본). 읽는 쪽(tools/ops/pen_rec.py · JVM 재생 시험)은 이 주석을 본다.
 *
 * 조각 하나를 gunzip 하면 줄 목록이다. 줄마다 `^[A-Z](,-?[0-9]{1,12}){0,40}$`, 줄 끝 `\n`. 글자 · 따옴표 · 소수점 없음.
 * 조각은 3,000줄씩(마지막은 그보다 적게). 조각을 순서대로(seq 0, 1, 2 ...) 이어 붙이면 녹화 전체 글이다.
 *
 * ## 시간 칸
 * 시간은 모두 정수 ms 이고 "녹화를 켠 순간의 기기 켜진 뒤 시간(uptime)"을 0 으로 잡은 상대값이다(음수 가능: 녹화 전에 DOWN 한 획의 downTime).
 * 벽시계는 H 줄의 시작 epoch 초로 맞춘다(epoch ms ≈ 시작 epoch 초 × 1000 + 시간 칸, 초 아래는 모른다).
 *
 * ## H (첫 조각 첫 줄 하나)
 * `H,1,<앱 versionCode>,<시작 epoch 초>,<화면 w px>,<화면 h px>,<density×1000>`
 * 주의: 설계서는 epoch ms 라 했으나 13자리라 줄 모양(`[0-9]{1,12}`)을 어긴다(서버가 거절). 그래서 초(10자리)로 적는다.
 *
 * ## E — 사건 하나(MotionEvent 하나) : 14칸
 * `E,seq,layer,recv,et,dt,action,aidx,pc,hist,flags,source,dev,btn,cls`
 * - seq    사건 번호(1 부터, 녹화 안에서 하나씩 늘어남). 아래 P 줄이 같은 번호로 이어진다
 * - layer  0 = dispatchTouchEvent(닿음) · 1 = dispatchGenericMotionEvent(뜸 · 마우스 등)
 * - recv   앱이 받은 시각(uptime 상대 ms)
 * - et     eventTime · dt downTime (같은 상대 ms)
 * - action actionMasked(ACTION_DOWN 0 · UP 1 · MOVE 2 · CANCEL 3 · POINTER_DOWN 5 · POINTER_UP 6 · HOVER_MOVE 7 · HOVER_ENTER 9 · HOVER_EXIT 10)
 * - aidx   actionIndex(POINTER_DOWN · UP 이 가리키는 포인터 자리)
 * - pc     pointerCount · hist historySize(묶여 온 과거 표본 수. P 줄은 사건당 (hist+1)×pc 개)
 * - flags  MotionEvent.getFlags(FLAG_CANCELED 0x20 등) · source getSource · dev deviceId · btn buttonState
 * - cls    classification(API 29 이상. 없으면 0)
 *
 * ## P — 포인터 표본 하나(사건 × 과거 표본 × 포인터) : 18칸
 * `P,seq,hi,t,pid,tool,x,y,p,size,tmaj,tmin,wmaj,wmin,ori,dist,tilt,rawx,rawy`
 * - seq   바로 앞 E 줄의 번호 · hi 표본 차례(0 .. hist-1 = 과거 표본, hist = 이 사건의 현재 표본)
 * - t     그 표본의 시각(과거 표본은 getHistoricalEventTime, 현재 표본은 E 의 et) — 같은 상대 ms
 * - pid   pointerId · tool toolType(FINGER 1 · STYLUS 2 · MOUSE 3 · ERASER 4)
 * - x y p 좌표 · 필압. Float.floatToRawIntBits 정수(되돌리는 법: Float.intBitsToFloat). 창 좌표 px
 * - size tmaj tmin wmaj wmin ori dist tilt  실수 ×1000 반올림 정수.
 *   size = getSize · tmaj/tmin = touchMajor/Minor · wmaj/wmin = toolMajor/Minor · ori = orientation(라디안)
 *   dist = AXIS_DISTANCE · tilt = AXIS_TILT(라디안). 축이 없는 기기는 0
 * - rawx rawy getRawX/Y ×1000. 현재 표본(hi = hist)만 있고, 과거 표본과 API 29 미만은 [RAW_NONE]
 *
 * ## M — 앱 판단 · 차례 표시 하나 : 5칸
 * `M,t,evseq,code,a,b`
 * - t 적은 시각(상대 ms) · evseq 그때까지 마지막으로 적힌 사건 번호(0 = 아직 없음) · code 아래 MK_* · a b 코드마다 다름
 *
 * 줄 순서 = 적은 순서. 한 사건의 E 다음에 그 사건의 P 줄이 (표본 차례 → 포인터 차례) 순으로 이어지고, M 은 사이사이에 끼인다.
 */
object RecFormat {
    const val VERSION = 1

    // ── 줄 종류 ──
    const val KIND_E = 'E'.code
    const val KIND_P = 'P'.code
    const val KIND_M = 'M'.code

    const val E_COLS = 14
    const val P_COLS = 18
    const val M_COLS = 5

    /** 칸 이름(맨 앞 줄 종류 글자 빼고). 읽는 쪽이 이 순서를 쓴다. */
    val E_NAMES = listOf("seq", "layer", "recv", "et", "dt", "action", "aidx", "pc", "hist", "flags", "source", "dev", "btn", "cls")
    val P_NAMES = listOf("seq", "hi", "t", "pid", "tool", "x", "y", "p", "size", "tmaj", "tmin", "wmaj", "wmin", "ori", "dist", "tilt", "rawx", "rawy")
    val M_NAMES = listOf("t", "evseq", "code", "a", "b")

    /** 정수 가운데 Float.floatToRawIntBits 로 담은 P 칸. */
    val P_FLOAT_BIT_NAMES = setOf("x", "y", "p")

    /** rawx · rawy 가 없는 표본(과거 표본 · API 29 미만). */
    const val RAW_NONE = Int.MIN_VALUE

    const val LAYER_TOUCH = 0
    const val LAYER_GENERIC = 1

    // ── 한도 ──
    const val MAX_ROWS = 40_000
    const val DEFAULT_MAX_S = 120
    const val LIMIT_MAX_S = 300
    const val LINES_PER_CHUNK = 2_000

    /** 미리 잡은 정수 줄 하나의 칸 수(줄 종류 1 + 가장 긴 P 의 18 = 19 → 20 으로 맞춤). */
    const val STRIDE = 20

    // ── 멈춘 까닭 ──
    const val WHY_USER = "user"
    const val WHY_TIME = "time"
    const val WHY_FULL = "full"

    // ── M 코드(InkOverlay 판단 자리 · 다리) — a, b 는 정수 ──
    /** 길 고름(DOWN · 두 번째 포인터 DOWN). a = 길(0 웹 · 1 버림 · 2 잉크), b = 그 포인터 toolType */
    const val MK_ROUTE = 1
    /** 조각 시작. a = 1 펜을 새로 댐 · 0 대고 있다 끊긴 조각, b = 앞 펜 UP 뒤 ms(-1 = 첫 획, 최대 600000) */
    const val MK_SEG_START = 2
    /** 이어 붙이기로 정함(PenJoin). a = 앞 획 끝에서 첫 표본까지 px×10, b = 앞 UP 뒤 ms */
    const val MK_JOIN = 3
    /** gate 살아남(처음 그려도 된다고 한 표본). a = 그때까지 이 조각이 받은 표본 수, b = 그 표본 필압×1000 */
    const val MK_ALIVE = 4
    /** 펜을 댄 채 PenGate 가 획을 끊음. a = 앞 조각 표본 수, b = 새 표본 필압×1000 */
    const val MK_CUT = 5
    /** 저장. a = 표본 수, b = 비트(1 끊어서 닫음 · 2 앞 획에 이어짐 · 4 그리지 않는 도구 feed) */
    const val MK_SAVE = 6
    /** 버림(PenGate 가 Discard). a = 표본 수, b = 최대 필압×1000 */
    const val MK_DROP = 7
    /** 운영체제가 취소(ACTION_CANCEL · FLAG_CANCELED). a = 표본 수, b = 조각 시작 뒤 ms */
    const val MK_CANCEL = 8
    /** 웹으로 stroke 보냄. a = 보낸 획 번호(id), b = 점 수 */
    const val MK_SEND = 9
    /** 웹의 ack 를 받음(b = 1) · 1초 안에 못 받음(b = 0). a = 획 번호 */
    const val MK_ACK = 10
    /** 펜 포인터를 사건에서 못 찾음(MOVE). a = 찾던 포인터 id, b = 사건 pointerCount */
    const val MK_PEN_LOST = 11
    /** 쓰는 화면이 닫혀 열린 조각을 지움. a = 표본 수, b = 펜 포인터 id */
    const val MK_OPEN_CLEARED = 12
    /** 웹 띠의 [다음](다리 op 'step'). a = n(1..9), b = 0 */
    const val MK_STEP = 20

    fun markName(code: Int): String = when (code) {
        MK_ROUTE -> "route"
        MK_SEG_START -> "seg_start"
        MK_JOIN -> "join"
        MK_ALIVE -> "alive"
        MK_CUT -> "cut"
        MK_SAVE -> "save"
        MK_DROP -> "drop"
        MK_CANCEL -> "cancel"
        MK_SEND -> "send"
        MK_ACK -> "ack"
        MK_PEN_LOST -> "pen_lost"
        MK_OPEN_CLEARED -> "open_cleared"
        MK_STEP -> "step"
        else -> "unknown"
    }

    fun header(meta: RecMeta, startEpochMs: Long): String =
        "H,$VERSION,${meta.versionCode},${startEpochMs / 1000L},${meta.screenW},${meta.screenH},${meta.densityMilli}"

    /** 줄 번호 [row] 의 정수 줄을 글자 줄로(끝 `\n` 포함). 할당이 없다. */
    fun appendRow(sb: StringBuilder, buf: IntArray, row: Int) {
        val o = row * STRIDE
        val kind = buf[o]
        val n = when (kind) {
            KIND_E -> E_COLS
            KIND_P -> P_COLS
            else -> M_COLS
        }
        sb.append(kind.toChar())
        for (i in 1..n) sb.append(',').append(buf[o + i])
        sb.append('\n')
    }

    /** 녹화 전체 글(시험 · 도구용). 앱은 조각 단위로만 만든다([RecChunker]). */
    fun formatAll(snap: RecSnapshot): String {
        val sb = StringBuilder()
        sb.append(snap.header).append('\n')
        for (r in 0 until snap.rows) appendRow(sb, snap.buf, r)
        return sb.toString()
    }
}

/** 멈춘 녹화의 읽기 전용 모습. [buf] 는 멈춘 뒤 바뀌지 않는다. */
class RecSnapshot(val header: String, val buf: IntArray, val rows: Int)

/** 조각 하나. [rows] = 이 조각 글의 줄 수(첫 조각은 H 줄 포함), [gz] = gzip → base64(줄바꿈 없음). */
class RecChunk(val sid: String, val seq: Int, val total: Int, val rows: Int, val gz: String)

/** 녹화를 켤 때 한 번 읽는 기기 값(H 줄). */
class RecMeta(val versionCode: Long, val screenW: Int, val screenH: Int, val densityMilli: Int)

/** 멈춘 뒤 다른 스레드에서 부른다: 2,000줄씩 글로 바꿔 gzip → base64. */
object RecChunker {
    fun build(sid: String, snap: RecSnapshot, linesPerChunk: Int = RecFormat.LINES_PER_CHUNK): List<RecChunk> {
        val totalLines = snap.rows + 1
        val total = (totalLines + linesPerChunk - 1) / linesPerChunk
        val out = ArrayList<RecChunk>(total)
        val sb = StringBuilder(linesPerChunk * 110)
        val enc = java.util.Base64.getEncoder()
        for (seq in 0 until total) {
            sb.setLength(0)
            val from = seq * linesPerChunk
            val to = minOf(totalLines, from + linesPerChunk)
            for (line in from until to) {
                if (line == 0) sb.append(snap.header).append('\n') else RecFormat.appendRow(sb, snap.buf, line - 1)
            }
            val bos = ByteArrayOutputStream(sb.length / 4 + 64)
            GZIPOutputStream(bos).use { it.write(sb.toString().toByteArray(Charsets.US_ASCII)) }
            out += RecChunk(sid, seq, total, to - from, enc.encodeToString(bos.toByteArray()))
        }
        return out
    }
}
