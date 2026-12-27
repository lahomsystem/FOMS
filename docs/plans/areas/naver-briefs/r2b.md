# R18-r2b 검토: 클레임 살피기 · 모두 다시 읽기 · 정산 동기화
먼저 `/tmp/naver-briefs/review.md` 를 읽는다. 일할 폴더 `/tmp/naver-r2b`. 표는 R18-c4 · s1.
볼 새 파일: `foms/areas/naver/service/{claim_notify,claim_refresh,refresh_all,claim_state,settle_sync,settle_pages,settle_rows,settle_parts}.py`, `queries/claim_watch.py`. commit · rollback · 잠금 차례를 옛것과 나란히 적은 짧은 표도 돌려준다. 알림이 두 번 가거나 빠지는 길, 정산 줄이 겹치거나 빠지는 길이 먼저다.
