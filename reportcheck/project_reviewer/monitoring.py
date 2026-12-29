import os


def init_monitoring() -> str:
    dsn = os.getenv("SENTRY_DSN")
    if not dsn:
        return "Monitoring disabled."
    try:
        import sentry_sdk
    except ModuleNotFoundError:
        return "Sentry SDK not installed."
    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
        send_default_pii=False,
    )
    return "Sentry monitoring enabled."
