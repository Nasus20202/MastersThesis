"""Step outputs and the run summary of GitHub Actions; no-ops elsewhere."""

import os


def set_outputs(values: dict[str, str]) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as file:
            file.writelines(f"{key}={value}\n" for key, value in values.items())


def add_summary(markdown: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as file:
            file.write(markdown.rstrip() + "\n\n")


def warning(title: str, message: str) -> None:
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning title={title}::{message}", flush=True)


def log_group(title: str, text: str) -> None:
    """Prints text folded under title in the job log."""
    actions = bool(os.environ.get("GITHUB_ACTIONS"))
    print(f"::group::{title}" if actions else f"--- {title}", flush=True)
    print(text.rstrip(), flush=True)
    print("::endgroup::" if actions else "---", flush=True)


def table(title: str, rows: list[tuple[str, str]]) -> str:
    """A two-column Markdown table under a heading, for add_summary."""
    lines = "\n".join(f"| {key} | {value} |" for key, value in rows)
    return f"## {title}\n\n| | |\n|---|---|\n{lines}"
