from app.services.workload import remaining


def test_unknown_and_complete() -> None:
    assert remaining(None, None, 0, 0, False) is None
    assert remaining(None, 30, 50, 40, False) == 20
    assert remaining(10, None, 11, 0, False) is None
    assert remaining(10, None, 0, 0, True) == 0
