# R20-p2 메모
지시 글: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/common.md , /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/briefs/p2.md (작업표 docs/plans/areas/order-tasks.json R20-p2 가 정본)
사본: /tmp/order-p2 (가지 clean/order). 마지막 = SubagentHandback 한 번.
- [창1] 읽기 끝. 만든 파일 없음. area_tests.py 는 profiles/order_*.py(p1 몫) 없으면 종료 2 → read_list 로 풀어 pytest.
- [창2] 작업 도구는 /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p2/ 에 둔다.
- 덩이별 시험 고르기: /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p2/mk.py → why.json (scan.py 바꿔치기 · lists.py 근거). 다음 = test_lists 쓰기 → 옛 코드로 돌리기.
- 목록 쓰기 /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p2/write.py, 돌리기 /tmp/claude-0/-home-user-FOMS/84061a57-cb1a-5b96-a46e-c23bc8a8cac4/scratchpad/p2/run_lists.sh <덩이..> → run.log (order_rules 목록 끝에 tests/areas/order_rules/test_*.py 줄을 나중에 더할 것)
- [총괄 알림] 커밋 · 푸시는 내가 하지 않는다(총괄이 한다). 되돌리기는 `git restore <파일>` 만. `git checkout -- `, `git reset --hard`, `git add -f`, 강제 푸시, psql 로 DB 고치기 금지. 변수가 든 자리에 푸시 결과를 남기지 않는다.
- [창3] test_who_can.py 틀 씀. 표는 scratchpad/p2/calls.txt + who_tpl.py → fill.py 로 만들고, measure_plugin 으로 잰다(OUT=…json).
- 옛 코드에서 빨간 것 셋(새 파일이 생겨 '쓰는 파일 목록'에 걸림): test_deleted_at_write_convention · test_attachment_lifecycle(raw SQL allowlist) · test_confirm_drawing_gate(raw stage writer). 고치지 않고 보고.
- [창3] test_who_can.py 표를 옛 코드로 재어 굳힘(answers.json). 다음: 새 코드 결과 보고, registered_once, shapes, paths, tsv
- [창4] 끝난 것: test_lists/order_*.txt 14장 · tests/areas/order_rules/test_who_can.py(옛 · 새 73 통과) · test_shapes_stay.py(50 통과 / 6 실패. 여섯은 새 policy_constants.py:74 의 길이 한 단계 짧은 탓). 일부러 틀리게 20가지 모두 빨개짐.
- 다음 것(다른 일꾼): policy_constants.py:74 · policy_request.py:27 길 고치기 → shapes 56 통과 확인 / test_registered_once.py / tests/support/orders_paths.py / order_patched_tests.tsv(scratchpad/p2 의 scan.py · patchrec.py 를 쓴다)
- [창4] 목록 14장 다 돌림. 새로 본 빨간 것: test_team_labels_single_source(order_edit · order_rules). run.log 와 <덩이>.out 참고.
