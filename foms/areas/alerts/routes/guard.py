"""알림을 바꾸는 요청이 우리 화면에서 왔는지 본다."""

from foms.services.request_write_guard import require_same_origin_write

# 알림 write 엔드포인트 공용 same-origin guard 헤더.
NOTIFICATION_WRITE_HEADER = "X-FOMS-Notification-Write"
notification_write_guard = require_same_origin_write(NOTIFICATION_WRITE_HEADER)
