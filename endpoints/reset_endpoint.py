"""POST /reset endpoint."""


def reset(store):
    """Restore the original dataset and clear the action log."""
    store.reset()
    return 200, {
        "ok": True,
        "data": {"message": "Dataset restored and action log cleared."},
    }
