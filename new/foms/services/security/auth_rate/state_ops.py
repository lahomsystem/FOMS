"""몸은 foms/core/login/lock_state.py 에 있다. 이 이름으로 불러도 그 모듈이 온다."""
import sys

from foms.core.login import lock_state


def __getattr__(asked: str):
    """여러 스레드가 처음 한꺼번에 부르면 새 모듈로 바뀌기 전의 이 파일을 받기도 한다. 그때도 새 자리의 것을 내준다."""
    return getattr(lock_state, asked)


sys.modules[__name__] = lock_state
