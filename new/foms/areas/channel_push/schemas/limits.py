"""보내는 글의 길이와 고친 까닭 글의 한도."""

_MAX_TEXT_LENGTH = 4000

# 본문을 서버가 저장된 주문으로 단독 조립하는 push 종류(클라이언트 text 를 신뢰하지 않는다).
_SERVER_COMPOSED_TEXT_KINDS = frozenset({'as', 'drawing_room'})

# text 를 비워 보내면 서버가 저장된 주문으로 본문을 조립하는 push 종류. 실측 PUSH 는 PC 폼이
# 저장 전 화면 값을 변환 텍스트로 보내므로 text 가 오면 그대로 쓴다. 모바일 주문등록 마법사의
# "등록하고 PUSH" 는 등록 직후 화면 DOM 이 없으므로 text 없이 보내 서버 미러를 쓴다.
_SERVER_COMPOSED_WHEN_EMPTY_KINDS = frozenset({'measure_room'})
_MIN_CHANGE_NOTE_LEN = 1
_MAX_CHANGE_NOTE_LEN = 500
_RETIRED_GROUP_MESSAGE = '이 채널톡 방(554075)으로의 PUSH 기능은 삭제되었습니다.'
_PUSH_SLOT_BUSY_MESSAGE = "이미 전송 처리 중입니다. 잠시 후 다시 시도해주세요."
