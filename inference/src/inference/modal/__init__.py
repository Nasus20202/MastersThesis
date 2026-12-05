"""Modal: serves the models on a serverless GPU, paid per second from the monthly credit."""


def failures_name(app: str) -> str:
    """The Modal Dict where the app's containers write why their start failed."""
    return f"{app}-failures"
