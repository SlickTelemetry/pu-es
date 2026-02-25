import os

import sentry_sdk

# Better Stack DSN - can be overridden with SENTRY_DSN env var
DEFAULT_DSN = "https://XJxRcNACE1E2ssspPaa4CBKr@s1759444.eu-fsn-3.betterstackdata.com/1"


def init_sentry() -> None:
    """Initialize Sentry SDK for Better Stack error tracking."""
    dsn = os.environ.get("SENTRY_DSN", DEFAULT_DSN)
    if not dsn:
        return

    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=0.1,
        profiles_sample_rate=0.1,
    )
