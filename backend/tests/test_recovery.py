from app.scheduling.model import Session
from app.scheduling.recovery import movement, rank


def test_split_and_merge() -> None:
    a = (Session(0, 60, "a"),)
    b = (Session(0, 25, "a"), Session(35, 70, "a"))
    for old, new in ((a, b), (b, a)):
        assert movement(old, new, 5) == dict(
            unchanged=0, retained=45, moved=10, added=0, removed=0
        )


def test_tradeoff() -> None:
    a = dict(
        prefixes=[0, 40], gap=40, unchanged=0, retained=0, moved=50, strategy="deadline"
    )
    assert rank(a) < rank(dict(a, prefixes=[10, 10], gap=10))
    assert rank(dict(a, unchanged=1)) < rank(a)
