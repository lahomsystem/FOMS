# 쓰기: commit.sh "<제목>" — 고친 것을 모아 커밋한다.
cd /home/user/FOMS; S=$(dirname "$0")
printf '%s\n\n%s\n%s\n' "$1" 'Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>' 'Claude-Session: https://claude.ai/code/session_01V7CZhBntkCCHruoVPpU3c1' > $S/msg.txt
git add -A docs foms tests tools frontend templates && git commit -qF $S/msg.txt; rm $S/msg.txt; git log --oneline -1
