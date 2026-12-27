# R18-r2a 검토: 주문 수집과 주문 만들기
먼저 `/tmp/naver-briefs/review.md` 를 읽는다. 일할 폴더 `/tmp/naver-r2a`. 표는 R18-c3 · j2 · j3.
볼 새 파일: `foms/areas/naver/service/{ingest,ingest_feed,watermark,backfill,promotion,attach,order_discard,repay_reconcile}.py`. 같은 주문을 두 번 만들거나 빠뜨리는 길, 수집 자리표(`naver_sync_watermark`)가 실패했는데 앞으로 가는 길이 있는지가 먼저다. commit · rollback · 잠금 잡고 풀기 차례를 옛것과 나란히 적은 짧은 표도 돌려준다.
