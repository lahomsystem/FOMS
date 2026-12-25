# R18-r1a 검토: 취소 · 반품 · 발주 확인 · 발송
먼저 `/tmp/naver-briefs/review.md` 를 읽는다. 일할 폴더 `/tmp/naver-r1a`. 표는 R18-f1 · f2 · f3.
볼 새 파일: `foms/areas/naver/service/{claim_approve,cancel,return_request,return_reject,place_order,dispatch}.py`. 막는 규칙 `claim_blocks.py` · `claim_guard.py` · `claim_plan.py` 는 이 여섯이 부르는 자리만 본다. 돈이 돌아가는 `claim_approve` · `cancel` · `return_request` 가 먼저다.
