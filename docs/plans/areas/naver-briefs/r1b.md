# R18-r1b 검토: 저절로 발송 · 발송 대상 고르기 · 미리 보기 · 막는 규칙
먼저 `/tmp/naver-briefs/review.md` 를 읽는다. 일할 폴더 `/tmp/naver-r1b`. 표는 R18-j4 · f1.
볼 새 파일: `foms/areas/naver/service/{auto_dispatch,auto_dispatch_state,dispatch_targets,unlinked_matches,dispatch_preview,claim_blocks,claim_guard,claim_plan}.py`, `queries/unlinked_matches.py`. 보내면 안 되는 집을 보내거나 같은 집을 두 번 보내는 길이 있는지가 먼저다.
