# 쓰기: take.sh <사본> — 사본의 바뀐 것을 본 저장소로 옮긴다. by_hand 표는 줄을 합친다.
set -e
cd "$1"; git add -N . ; N=$(basename $1); git diff --binary -- . ':(exclude)*.by_hand.json' > /tmp/logs/$N.patch
cd /home/user/FOMS; [ -s /tmp/logs/$N.patch ] && git apply --3way /tmp/logs/$N.patch
python - "$1" <<'P'
import sys,json,subprocess,os
c=sys.argv[1]
fs=subprocess.run(['git','-C',c,'diff','--name-only','--','*.by_hand.json'],capture_output=True,text=True).stdout.split()
for f in fs:
    new=json.load(open(f'{c}/{f}',encoding='utf-8')); old=json.load(open(f,encoding='utf-8')) if os.path.exists(f) else {}
    print('by_hand',f,'더함/바꿈',[k for k in new if old.get(k)!=new[k]])
    old.update(new); open(f,'w',encoding='utf-8').write(json.dumps(old,ensure_ascii=False,indent=2)+'\n')
P
git add -A foms tests tools frontend templates; git status --short | head -40
