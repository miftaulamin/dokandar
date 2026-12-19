DEFAULT_MERCHANT_ID = 1


def get_merchant_id() -> int:
    """Current merchant for the request.

    Auth is not built yet, so every request is scoped to the single demo
    merchant. Replace this dependency with the logged-in merchant id later —
    all product queries already filter by it.
    """
    return DEFAULT_MERCHANT_ID
