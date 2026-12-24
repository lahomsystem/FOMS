import subprocess,sys,pathlib
F="static/js/foms/"
Q=F+"offline-queue.js";S=F+"sync.js";R=F+"draft.js";D=F+"draft-device.js";W=F+"foms-write.js";U=F+"draft_resume.js";Z=F+"wizard.js"
V="foms/services/order_draft_service.py";T="tests/domains/"
B=T+"test_offline_save_real_browser.py";C=T+"test_offline_draft_copy_real_browser.py";P=T+"test_offline_draft_screens_real_browser.py";L=T+"test_order_draft_late_save.py";X=T+"test_offline_draft_trouble_real_browser.py"
M=[
("보낸 뒤 안 지움",Q,"return Promise.all(ids.map(device.remove));\n    }\n    var state","return null;\n    }\n    var state",B,"saves_go_once"),
("하루 기한 없음",Q,"var expired = isExpired(item);","var expired = false;",B,"old_unknown"),
("큐: 로그인 풀림 안 봄",Q,"if (res.redirected || later)","if (later)",B,"logged_out_keeps"),
("큐: HTML 답도 받았다고 봄",Q,"}, function () {\n      return { kind: \"stop\" };\n    });","}, function () {\n      return { kind: \"sent\" };\n    });",B,"logged_out_keeps"),
("큐: 열린 마법사 안 봄",Q,"if (held) return null;\n","",B,"another_tab"),
("큐: 탭끼리 잠금 없음",Q,"var locked = navigator.locks\n","var locked = false\n",B,"two_tabs"),
("큐: 이어짐 신호 흘림",Q,"askedAgain = true;","",B,"coming_back"),
("큐: 답 못 받은 앞 본문 안 보냄",Q,"var bodies = (item.earlier || [])","var bodies = []",C,"lost_answer_then"),
("큐: 충돌이면 지움",Q,"? device.mark(item.id, { told: true })","? device.remove(item.id)",C,"late_first_save"),
("큐: 충돌을 되풀이해 알림",Q,"if (!item.told) ctx","ctx",C,"late_first_save"),
("큐: 확인 전에 지움",Q,"      window.alert(notSavedText(left, ctx.notices));","      left.forEach(function (i) { device.remove(i.id); });\n      return new Promise(function (r) { setTimeout(r, 200); }).then(function () { window.alert(notSavedText(left, ctx.notices)); });",C,"before_the_person"),
("큐: 옛 자동 저장도 알림",Q,"if (String(item.url).indexOf(OLD_AUTOSAVE) !== -1) return device.remove(item.id);","",C,"old_order_form"),
("큐: 이미 있던 것도 셈",Q,"if (!answer.unchanged) sentCount","sentCount",C,"already_has"),
("큐: 늦은 저장 표시 없음",Q,"headers[\"x-foms-late\"] = \"1\";","",C,"late_first_save"),
("묻지 않고 큐에 넣음",W,"opts.queue === true && ","",B,"did_not_ask"),
("배지가 남의 것도 셈",W,"return item.subject === subject;","return true;",C,"badge"),
("새 사본까지 지움",S," && !(item.id > upto)","",C,"up_to_a_number"),
("이어쓰기 목록이 사본을 남김",U,"if (window.fomsOfflineForget) window.fomsOfflineForget(\"order-draft:\" + draft.draft_key);","",P,"deleting"),
("띠 글 그대로",Z,"if (remote.kept) toast","if (false) toast",P,"recover_strip"),
("저장 전에 사본 안 둠",R,"var kept = self._keep(text);","var kept = Promise.resolve(0);",C,"refuses_for_now or while_waiting"),
("다른 기기 내용 골라도 안 지움",R,"      this._forgetKept(this._since);\n    }\n    this._guardOff","    }\n    this._guardOff",P,"conflict_window"),
("나중에 뒤 또 물음",R,"if (opts.quiet && self._askedKey","if (false && self._askedKey",C,"later_is_asked"),
("열기 전에 적은 것 바로 보냄",R,"if (self._loading) {","if (false) {",C,"before_opening_ends"),
("열기 전에 떠나면 안 남김",R,"if (self._loading || navigator.onLine === false) {","if (navigator.onLine === false) {",C,"leaving_before"),
("등록 뒤 사본 남음",R,"return this._forgetKept();\n  };\n\n  FomsDraftClient.prototype.submitOrder","return Promise.resolve();\n  };\n\n  FomsDraftClient.prototype.submitOrder",C,"registering"),
("화면: 답 못 받은 것 먼저 안 보냄",D,"if (!self._unanswered.length) self._unanswered = [text];","",C,"while_open"),
("같은 초안 안 갈아 끼움",D,"      key: self._deviceKey(),\n","",B,"newest_draft"),
("못 보낸 사본을 안 보여 줌",D,"if (!copy) return","if (true) return",C,"could_not_send"),
("충돌 사본을 안 물음",D,"return copy.state === \"conflict\" ? self._askWhichOne(copy) : self._openKept(copy);","return self._openKept(copy);",C,"conflicting_copy"),
("저장돼도 사본 남음",D,"if (id) window.fomsOfflineForget(key, id, since);","",C,"while_open or without_locks"),
("옛 sync.js 확인 없음",D," || !device || !device.within","",C,"old_sync"),
("번호를 안 줌",S,"      return req;\n    }).then(function (id) {","    }).then(function (id) {",C,"while_open"),
("버린 초안 되살림",D,"      self.markBaseline();\n","",B,"finished_draft"),
("서버: 같은 글도 충돌",V,"if row.payload == validated:","if False:",L,"same_words"),
("서버: 늦고 표식 없으면 덮음",V,"stale = late and not if_match","stale = False",L,"without_mark"),
("서버: 없어진 초안 되살림",V,"if late and if_match:\n        raise","if False:\n        raise",L,"bring_back"),
("서버: 동시에 만든 것 덮음",V,"        if late:\n            _check_not_stale(raced, validated, None, late)\n","",L,"race"),
("1 사본 넣기를 끝없이 기다림",D,"device.within(kept, KEEP_WAIT_MS)","kept",X,"saving_goes_on"),
("1 저장소 답을 끝없이 기다림",S,"return within(inStore(mode, work), STORE_WAIT_MS);","return inStore(mode, work);",X,"stuck or saving_goes_on"),
("1 지우기를 끝없이 기다림",D,"device.within(window.fomsOfflineForget(this._deviceKey(), undefined, since), FORGET_WAIT_MS)","window.fomsOfflineForget(this._deviceKey(), undefined, since)",X,"registering_and_deleting"),
("2 충돌 사본은 하루 지나도 둠",Q,"if (expired) ctx.notices[item.id] = \"old\";\n      else if","if (expired && !item.state) ctx.notices[item.id] = \"old\";\n      else if",X,"after_a_day"),
("3 옛 화면 초안을 안 보냄",Q,"joinOldDrafts(items).reduce","items.reduce",X,"before_the_change"),
("3 앞 것을 먼저 안 보냄",Q,"before.earlier.concat(before.body)","[]",X,"before_the_change"),
("3 앞 것을 안 지움",Q,"before.older.concat(before.id)","[]",X,"before_the_change"),
("3 표식 없는 것도 보냄",Q,"if (!device.plainHeaders(item.headers)[\"x-if-match\"]) return;","",X,"cannot_be_judged"),
("3 하루 지난 것도 보냄",Q,"item.state || isExpired(item)","item.state",X,"cannot_be_judged"),
("3 남의 것일 수 있는데 이름을 적음",Q,"item.subject ? state : \"unknown\"","state",X,"does_not_take"),
("3 서버: 남의 초안 자리에 새로 만듦",V,"if late and if_match:\n        raise","if False:\n        raise",L,"someone_elses"),
("4 못 읽은 사본을 지움",D,"self._since = Date.now();","",C,"leaving_before"),
("4 [복구]가 못 읽은 사본을 지움",R,"this._forgetKept(this._since)","this._forgetKept()",X,"could_not_be_read"),
("4 저장이 못 읽은 사본을 지움",D,"      since: self._since,\n","",X,"could_not_be_read"),
("4 저장 뒤 못 읽은 사본을 지움",D,"window.fomsOfflineForget(key, id, since)","window.fomsOfflineForget(key, id)",X,"could_not_be_read"),
("4 다른 탭 사본을 지움",Q,"if (elsewhere) throw new Error(\"open in another tab\");","if (elsewhere) return null;",X,"second_tab"),
("5 보관한 것을 말 안 함",D,"서버에 저장하지 못해 이 기기에 보관했습니다. 잠시 뒤","저장되지 않았습니다. 잠시 뒤",X,"said_so"),
("6 버리기가 기기 파일에만 있음",R,"FomsDraftClient.prototype.deleteDraft = ","FomsDraftClient.prototype._gone = ",X,"without_the_device"),
("6 큐 파일 없으면 못 엶",D,"if (!self.draftKey || !window.fomsOfflineSendKey)","if (!self.draftKey)",X,"without_the_device"),
]
bad=0
want=sys.argv[1:]
if want!=["check"]:
    pass
for name,f,x,y,t,k in M:
    p=pathlib.Path(f); raw=p.read_bytes(); s=raw.decode("utf-8").replace("\r\n","\n")
    if s.count(x)!=1: print("자리 없음",name,s.count(x)); bad+=1; continue
    if want==["check"]: continue
    try:
        p.write_bytes(s.replace(x,y).encode("utf-8"))
        r=subprocess.run([sys.executable,"-X","utf8","-m","pytest",t,"-q","-p","no:cacheprovider","--tb=line","-k",k],capture_output=True,text=True,encoding="utf-8",errors="replace")
    finally: p.write_bytes(raw)
    green=r.returncode!=1; bad+=green
    print("안 빨개짐 " if green else "빨개짐 ",name,"| rc",r.returncode,"|",r.stdout.strip().splitlines()[-1],flush=True)
print("모두",len(M),"빨개지지 않은 것",bad); sys.exit(bool(bad))
