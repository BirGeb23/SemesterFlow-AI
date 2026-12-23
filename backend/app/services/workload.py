"""Pure effort arithmetic. No elapsed time or reservations count as work."""


def remaining(
    initial: int | None, revised: int | None, actual: int, baseline: int, complete: bool
) -> int | None:
    if complete:
        return 0
    if revised is not None:
        balance = revised - (actual - baseline)
    elif initial is not None:
        balance = initial - actual
    else:
        return None
    return balance if balance > 0 else None
