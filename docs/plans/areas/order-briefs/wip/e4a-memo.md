지시 글: /home/user/FOMS/docs/plans/areas/order-briefs/next/e4a.md (+ ../common.md ../web.md). 사본 /tmp/order-e4a. moved_same.py order_edit --kind ts 확인도.
세 파일과 나눈 다섯을 씀(형까지). 다음: tsc/clean 0줄, 표, 시험
tsc 0줄, 표 고침. 다음: serverPayloadJson 되살리기, 시험 e4a.test.ts
시험 도우미 e4a-both.ts 쓰는 중: 둘 다 같은 window 에 새 shared 를 걸고 autosave 만 옛/새로 바꿈. 가짜 서버 하나.
serverPayloadJson 되살림. e4a-both.ts 씀. 다음: e4a.test.ts 채우기
e4a.test.ts 81개 중 78 통과. 남은 셋 고치는 중. 다음: 틀리게 바꿔 보기, by_hand
시험 81개 통과. 다음: 시험 파일 tsc, by_hand, 틀리게 바꿔 보기
as unknown as 없앰, vitest 81 통과. 다음: by_hand, 틀리게 바꿔 보기, restore.ts 되돌리기
by_hand 39개 씀, 내 몫 까닭 0줄. 다음: 틀리게 바꿔 보기(원본 사본 /tmp/order-e4a-keep)
틀리게 159곳 → 100 잡힘(둘은 문법 깨짐). 못 잡은 59곳(/tmp/order-e4a-mut.txt 의 M 줄)을 새 시험 파일 e4a-2.test.ts 로 메우는 중
e4a-2.test.ts 47개 초록. 이제 못 잡은 59곳+깨진 2곳을 다시 바꿔 봄(/tmp/order-e4a-mut2.txt)
틀리게: 최종은 /tmp/order-e4a-mut3.txt. 다음은 끝 확인
