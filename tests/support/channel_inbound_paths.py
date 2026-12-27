"""채널톡 받기 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_SECURITY = "foms.services.channel_security"
_INBOUND = "foms.services.channel_inbound"
_COMMANDS = "foms.services.channel_quick_actions"
_FUNCTIONS = "foms.api.channel.channel_functions"

_NEW = "foms.areas.channel_inbound"
_SIGNING = f"{_NEW}.service.signing"
_STARTUP = f"{_NEW}.service.startup"
_ACCEPT = f"{_NEW}.service.accept"
_ENVELOPE = f"{_NEW}.service.envelope"
_RECEIVE = f"{_NEW}.service.receive"
_JOB = f"{_NEW}.service.job"
_LOGS = f"{_NEW}.queries.event_log"
_KEYS = f"{_NEW}.service.function_keys"
_TOKENS = f"{_NEW}.service.wam_tokens"
_QUICK = f"{_NEW}.service.quick_actions"

CODE = {
    # 서명과 열쇠
    "signing": (_SECURITY, _SIGNING),
    "accept": (_SECURITY, _ACCEPT),
    "startup": (_SECURITY, _STARTUP),
    "require_channel_signature": (f"{_SECURITY}:require_channel_signature",
                                  f"{_NEW}.routes.signature:require_channel_signature"),
    "verify_channel_signature": (f"{_SECURITY}:verify_channel_signature", f"{_SIGNING}:verify_channel_signature"),
    "verify_channel_webhook_token": (f"{_SECURITY}:verify_channel_webhook_token", f"{_SIGNING}:verify_channel_webhook_token"),
    "validate_webhook_config": (f"{_SECURITY}:validate_webhook_config", f"{_STARTUP}:validate_webhook_config"),
    # 받은 기록
    "accept_webhook": (f"{_SECURITY}:accept_webhook", f"{_ACCEPT}:accept_webhook"),
    "webhook_content_hash": (f"{_SECURITY}:webhook_content_hash", f"{_ENVELOPE}:webhook_content_hash"),
    "encrypt_webhook_payload": (f"{_SECURITY}:encrypt_webhook_payload", f"{_ENVELOPE}:encrypt_webhook_payload"),
    "decrypt_webhook_payload": (f"{_SECURITY}:decrypt_webhook_payload", f"{_ENVELOPE}:decrypt_webhook_payload"),
    "WEBHOOK_SOURCE": (f"{_SECURITY}:WEBHOOK_SOURCE", f"{_ENVELOPE}:WEBHOOK_SOURCE"),
    # 접수와 처리
    "extract_keys": (f"{_INBOUND}:extract_keys", f"{_RECEIVE}:extract_keys"),
    "receive_webhook": (f"{_INBOUND}:receive_webhook", f"{_RECEIVE}:receive_webhook"),
    "parse_order_text": (f"{_INBOUND}:parse_order_text", f"{_NEW}.service.order_text:parse_order_text"),
    "process_inbound_job": (f"{_INBOUND}:process_inbound_job", f"{_JOB}:process_inbound_job"),
    "_notify_parse_failure": (f"{_INBOUND}:_notify_parse_failure", f"{_JOB}:_notify_parse_failure"),
    "WORKER_PROCESSING_STALE_MINUTES": (f"{_INBOUND}:WORKER_PROCESSING_STALE_MINUTES",
                                        f"{_LOGS}:WORKER_PROCESSING_STALE_MINUTES"),
    # 명령
    "functions": (_FUNCTIONS, f"{_NEW}.routes.functions"),
    "function_keys": (_FUNCTIONS, _KEYS),
    "handle_function": (f"{_FUNCTIONS}:handle_function", f"{_NEW}.routes.functions:handle_function"),
    "REGISTERED_FUNCTION_METHODS": (f"{_FUNCTIONS}:REGISTERED_FUNCTION_METHODS",
                                    f"{_NEW}.routes.functions:REGISTERED_FUNCTION_METHODS"),
    "validate_function_config": (f"{_FUNCTIONS}:validate_function_config", f"{_KEYS}:validate_function_config"),
    "verify_function_signature": (f"{_FUNCTIONS}:verify_function_signature", f"{_KEYS}:verify_function_signature"),
    "parse_foms_command": (f"{_COMMANDS}:parse_foms_command", f"{_QUICK}:parse_foms_command"),
    "process_foms_command": (f"{_COMMANDS}:process_foms_command", f"{_QUICK}:process_foms_command"),
    # 짧은 링크
    "verify_wam_short_link_token": (f"{_SECURITY}:verify_wam_short_link_token", f"{_TOKENS}:verify_wam_short_link_token"),
    "_wam_serializer": (f"{_SECURITY}:_wam_serializer", f"{_TOKENS}:_wam_serializer"),
}

PATCHES = {
    "enqueue": (f"{_INBOUND}:enqueue_channeltalk_inbound", f"{_RECEIVE}:enqueue_channeltalk_inbound"),
    "receive_webhook": (f"{_INBOUND}:receive_webhook", f"{_NEW}.routes.webhooks:receive_webhook"),
    "handle_user_chat_message": (f"{_INBOUND}:handle_user_chat_message", f"{_JOB}:handle_user_chat_message"),
    "send_group_message": ("foms.services.channel_client:send_group_message", f"{_JOB}:send_group_message"),
    "is_configured": ("foms.services.channel_client:is_configured", f"{_JOB}:is_configured"),
    "alert_after_user_chat": (f"{_INBOUND}:alert_after_user_chat", f"{_JOB}:alert_after_user_chat"),
    "process_foms_command": (f"{_COMMANDS}:process_foms_command", f"{_NEW}.routes.functions:process_foms_command"),
    "get_user_by_manager_id": (f"{_COMMANDS}:get_user_by_manager_id", f"{_QUICK}:get_user_by_manager_id"),
    "user_can_read_order": (f"{_COMMANDS}:user_can_read_order", f"{_QUICK}:user_can_read_order"),
    "identity_session": ("foms.services.channel_identity:db_session", f"{_NEW}.queries.identity:db_session"),
    "command_session": (f"{_COMMANDS}:get_db", f"{_QUICK}:get_db"),
}

_TABLE = AreaPaths("channel_inbound", CODE, PATCHES, {})


def patch_target(name: str) -> tuple[ModuleType, str]:
    """``monkeypatch.setattr(*patch_target(이름), 가짜)`` 에 넣을 것."""
    return _TABLE.patch_target(name)


def set_signing_key(monkeypatch: Any, name: str, value: str) -> None:
    """켜질 때 읽어 둔 웹훅 열쇠를 바꾼다. 옛 문은 새 코드를 켜도 주소 앞에 남아 있어 두 곳을 함께 바꾼다."""
    for module in (_SECURITY, _SIGNING):
        monkeypatch.setattr(f"{module}.{name}", value)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
