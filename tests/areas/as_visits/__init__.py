"""접수를 견주는 도우미가 깨질 때, 무엇이 다른지 pytest 가 보여 주게 한다."""
import pytest

pytest.register_assert_rewrite("tests.areas.as_visits.register_pair")
