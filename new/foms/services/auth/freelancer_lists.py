"""몸은 foms/core/scope/freelancer_lists.py 에 있다. 이 이름으로 불러도 그 모듈이 온다."""
import sys

from foms.core.scope import freelancer_lists


def __getattr__(asked: str):
    """여러 스레드가 처음 한꺼번에 부르면 새 모듈로 바뀌기 전의 이 파일을 받기도 한다. 그때도 새 자리의 것을 내준다."""
    return getattr(freelancer_lists, asked)


sys.modules[__name__] = freelancer_lists
