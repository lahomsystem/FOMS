# 진행 글: 회사 지식 (`knowledge`)

- 가지: `clean/knowledge` (바탕 `clean/base`)
- 스위치: `knowledge` 하나 (주소 57개)
- 계획서: `docs/plans/2026-12-25-r10-knowledge-plan.md` · 작업표: `knowledge-tasks.json`

## 지금

| 작업 | 무엇 | 상태 |
|---|---|---|
| a1 | 경계 · 옮길 표 | 확인함. 표 미리 보기 종료 0, 주소 57개 |
| c0 · m0 | 빈 틀, 파이썬 옮기기 | 끝. `moved_same.py knowledge --kind py` 모자란 것 0 |
| p1 · p2 | 견주기 준비물, 시험 표 | 끝 |
| b1 ~ b8 | 서버 코드 손보기 | 끝. `clean_area.py knowledge` 모두 지킴 |
| f1 ~ f8 | 화면 | 아직 |
| z1 | 마지막 확인 | 아직 |

## 정한 것과 까닭

- 계획서와 안내서가 다르면 안내서를 따른다. 그래서 `new_areas.py` · `vite.config.mjs` · `areas.py` 는 고치지 않는다. 폴더와 `entries.json` 만 두면 등록된다.
- 일꾼은 한 번에 셋까지만 쓴다(계획서는 여덟).

## 갈림 줄을 넣은 곳

없다. 워커 일과 밤 작업은 옛 자리에서 옛 코드를 부른다. 운영을 바꿀 때 `uses_new("knowledge")` 로 가른다.

## 새 코드에서 달라지는 것

- `cs_agent_case_link_day` · `cs_agent_case_link_summary` 두 설정 줄의 판 번호가 저장할 때마다 오른다. 그 번호를 읽는 곳은 없다.
- 문장으로 고치기의 AI 기록이 `chat_model` 로거 이름으로 나간다.

## 옛 코드의 결함 (고치지 않고 그대로 옮긴 것)

- `judge_source` 에 같은 판정자를 겹쳐 끼우면, 하나를 뺄 때 먼저 끼운 것이 지워진다.
- `run_born` 이 받는 `as_import` 는 쓰이지 않는다.
- `cs_agent/handoff_learning_judge.py` 는 옛 `pushed_judge` 를 본다. 새 `ai_gates` 에 끼운 판정자는 거기서 보이지 않는다.

## 주소 견주기가 지나가지 않은 파일

아래 파일은 주소 견주기에서 한 번도 돌지 않았다. 구역 시험과 `moved_same.py` 로만 확인했다.

- ask: embed_sources
- change: job, props, words
- inbox: link_pick
- items: releases, word_search
- links: auto_lane, auto_recheck, bundle_apply, case_link_judge, judge_neighbours, link_recheck, orphan_candidates
- plan: catalog_plan, plan_labels, plan_links, plan_proposals, plan_rules
- propose: born_apply, born_links, doc_import, eval_set, photo_cards, template_fix

이 컴퓨터에는 pgvector 가 없어 벡터로 찾는 SQL 은 확인하지 못했다. PostgreSQL 의 정렬도 C 로케일이라 운영의 한글 차례와 다를 수 있다.

## 남은 것

- 위 표의 '아직' 모두.

## 안내서에서 막히거나 모호했던 것 (2026-12-25)

막힌 것

1. 안내서가 쓰라는 `tools/qa/in_step.py` 와 `tools/qa/leave_names.py` 가 `clean/base` 에 없다. 그래서 덩이 끝 확인 가운데 `in_step.py` 0 을 볼 수 없고, 새 코드를 처음 올릴 때 만들라는 장부도 만들 수 없다. 도구가 올라올 때까지는 옮길 때의 커밋과 견줘 옛 파일이 바뀌었는지 `git diff` 로 본다.
2. 계획서 R10-a1 에 적힌 표 만드는 스크립트 둘(`gen_knowledge_py.py` · `gen_knowledge_js.mjs`)이 저장소에 없다. 표 여덟 장은 있으니 그대로 쓰고, 옛 코드에 이름이 늘면 표를 손으로 고친다.

모호한 것

3. 워커와 밤 작업이 도는 코드를 안내서는 "새 자리로 옮기고 옛 파일에는 이름만 남기라"고 하고, 계획서는 "옛 자리에서 옛 코드를 부르게 두라"고 한다. 새 자리에 옮기는 데까지 하고, 옛 파일을 얇게 바꾸는 일은 도구가 온 뒤로 미룬다.
4. `owners.md` 는 `foms/persistence/brain/vectors.py` 를 작업표에 더하라 하고, 계획서는 `foms/persistence/brain/` 을 옮기지 말라고 한다. 같은 표를 두 번 선언하면 앱이 멈추므로, 표를 선언하는 파일인지 보고 정한 뒤 여기에 적는다.
5. 작업표는 `new_areas.py` · `vite.config.mjs` 에 한 줄씩 더하라 하고, 안내서는 고치지 말라고 한다. 안내서를 따랐다.
