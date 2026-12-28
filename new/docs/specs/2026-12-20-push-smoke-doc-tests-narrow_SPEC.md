# 문서를 고친 푸시의 시험 좁히기 (2026-12-20)

상태: 만듦(2026-12-20)
질문 창 답(2026-12-20): "좁히기 (추천)"
관련: docs/specs/2026-12-20-push-smoke-harness-on-demand_SPEC.md(하네스 시험 표지 방식), tools/harness/smoke_docs_only.py, tools/harness/smoke_select.py.

## 1. 지금

.md 문서가 하나라도 바뀌면 `doc_reading_tests` 가 "docs/ 와 .md 를 둘 다 적은 시험 파일"을 모두 고른다. 이렇게 고른 파일이 379개이고 CPU 로 약 1,000초가 들어서, 문서를 고친 푸시는 4분쯤 걸린다.

검토 일꾼이 379개를 하나씩 읽어 나눴다.
- docs/ 를 통째로 훑는 시험은 0개였다.
- 특정 문서를 실제로 읽는 시험은 5개다.
  - test_hook_log_hygiene(AI_STATUS.md)
  - test_harness_drift_guard(LONG_TASK_PROMPTS.md · harness/logs)
  - test_order_detail_two_phase_contract
  - test_drawing_agent_fetch_tool
  - test_ptc_physical_exactness
- 나머지 374개는 설명 글이나 주석에 설계서 경로가 적혔거나, 임시 폴더에 가짜 경로를 쓰는 시험이다. 문서를 읽지 않는다.

거꾸로, 꼭 돌아야 하는데 빠진 시험이 하나 있다. `tests/harness/test_canonical_doc_paths.py` 는 CLAUDE.md · AGENTS.md · README 에 적힌 경로가 실제로 있는지 본다. 그런데 문서만 바뀐 길에서는 이 시험이 돌지 않는다. 그래서 문서를 지우거나 이름을 바꾸면 CI 에서야 깨진다.

## 2. 바꿀 것

1. **늘 도는 문서 지킴 표지**: 시험 파일 첫 줄에 `# smoke-select: doc-guard` 를 달면, 문서가 바뀐 푸시에서 늘 돈다. 지금은 test_canonical_doc_paths 하나에만 단다.
2. **이름이 맞을 때만 고르기**: 나머지 시험은 바뀐 문서의 파일 이름 · 전체 경로 · 상위 폴더 경로(docs 자체는 뺀다)가 시험의 코드 문자열에 나올 때만 고른다.
   - 설명 글과 주석은 보지 않는다. 시험 글 전체로 맞추면 설계서 하나를 새로 써도 291개가 걸린다.
   - 경로를 `ROOT/"docs"/"harness"/"x.md"` 처럼 조각으로 이어 붙이는 시험은 파일 이름으로 잡힌다. 위 5개는 모두 이 규칙으로 잡히는 것을 확인했다.
3. **하네스 시험의 가짜 경로 막기**: tests/harness 시험은 repo-guard 나 doc-guard 표지를 단 것만 2번의 대상으로 둔다. 하네스를 건드린 푸시에서는 지금처럼 하네스 시험이 전부 돈다.
4. **표지 빠뜨림 막기**: docs 경로 조각과 glob · rglob · iterdir · walk 를 함께 쓰는 시험 파일에는 doc-guard 표지가 있어야 한다. 이것을 검사하는 지킴이 시험을 더한다. 나중에 docs 를 통째로 훑는 시험이 생겨도 표지 없이 빠지지 않게 하려는 것이다.
5. **docs 밖 .md 도 같은 규칙으로**: README.md 같은 docs 밖 .md 가 바뀐 경우에도 1~3번 규칙을 쓴다. 지금은 같은 379개를 붙인다.
6. **문서만 바뀐 길도 하네스 문서를 봄**: docs/harness 의 .md 만 고친 푸시는 지금 하네스 시험을 돌리지 않는다. 앞으로는 하네스를 건드린 푸시로 보고 하네스 시험을 전부 돌린다.

## 3. 효과(검토 일꾼이 실제로 돌려 잼)

| 바뀐 것 | 지금 | 바꾼 뒤 |
|---|---|---|
| docs/AI_STATUS.md 하나 | 379개 · CPU 약 1,000초 | 4개 · CPU 약 17초 |
| docs/specs 새 파일 하나 | 379개 | 3개 · CPU 약 17초 |

두 경우 모두 pytest 를 띄우는 데 약 20초가 더 든다. 문서를 고친 푸시도 앱만 고친 푸시처럼 2분 안에 끝나는 것이 목표다.

## 4. 확인

- 시험 더하기:
  - 문서 5개를 각각 바꿨을 때 해당 시험이 골라지는지 본다.
  - 설명 글에만 경로가 나오는 시험은 골라지지 않는지 본다(음성 대조군).
  - doc-guard 표지를 단 시험은 늘 골라지는지 본다.
  - 표지 빠뜨림 지킴이가 제대로 막는지 본다.
  - docs/harness 의 .md 를 바꾸면 하네스 시험이 전부 골라지는지 본다.
- 기존 시험(test_smoke_select · test_test_run_speed · smoke_docs_only 쪽)이 모두 통과해야 한다.
- 푸시 뒤 CI 는 지금처럼 전체를 돈다. 놓친 실패가 있으면 CI 가 잡는다.

## 5. 위험

훅이나 도구를 거쳐 docs 의 .md 를 간접으로 읽는 시험은 이름 맞추기로 못 잡는다. 검토 일꾼이 `.claude/hooks` · `tools/harness` 의 파일 읽기를 찾아봤고, 기록 파일 말고는 없었다. 기록 파일(harness/logs)은 test_harness_drift_guard 가 이름으로 잡는다.
