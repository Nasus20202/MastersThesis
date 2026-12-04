#!/usr/bin/env python3
"""kubectl guard of the Harness condition (D-048, D-067).

Installed in the sandbox and run in place of kubectl, through a bash function,
only for the Harness's bash commands. It applies two mechanisms to the kubectl invocation itself, so pipes,
here-documents and `apply -f -` are covered:

B, patch syntax check: an inline `kubectl patch` body that does not parse
(JSON, or YAML through kubectl's own parser; a `--type=json` body must be a
list of operations with "op" and "path") is not run, and the parse error is
returned.

C, server-side dry-run: `apply`, `patch`, `replace`, `create` and `set` run
first with `--dry-run=server`. If that fails, its error is returned and the
cluster is unchanged; otherwise the real command runs and only its result is
returned. A command that already has `--dry-run` is passed through.

Each firing ends standard error with a marker line that the Harness counts and
removes before the model sees the result. Standard input is read once and used
for both the dry-run and the real command.
"""

import json
import os
import subprocess
import sys

REAL = os.environ.get("HARNESS_KUBECTL", "/usr/local/bin/kubectl")
MARKER = "##harness-fired:"
WRITE_VERBS = {"apply", "patch", "replace", "create", "set"}
# Global flags whose value is the next word, so the verb is found after them.
FLAGS_WITH_VALUE = {"-n", "--namespace", "--context", "--kubeconfig", "--cluster", "--user", "-s", "--server"}


def verb_index(args):
    index = 0
    while index < len(args):
        word = args[index]
        if word.startswith("-"):
            if word in FLAGS_WITH_VALUE:
                index += 1
            index += 1
            continue
        return index
    return None


def flag_value(args, names):
    for index, word in enumerate(args):
        for name in names:
            if word == name and index + 1 < len(args):
                return args[index + 1]
            if word.startswith(name + "="):
                return word[len(name) + 1 :]
    return None


def reads_stdin(args):
    for index, word in enumerate(args):
        if word in ("-f", "--filename") and index + 1 < len(args) and args[index + 1] == "-":
            return True
        if word in ("-f-", "--filename=-"):
            return True
    return False


def run(args, stdin):
    return subprocess.run([REAL, *args], input=stdin, capture_output=True, check=False)


def fire(mechanism, code):
    sys.stderr.write(MARKER + mechanism + "\n")
    sys.stderr.flush()
    sys.exit(code)


def patch_error(args, body, stdin):
    """Returns the parse error of an inline patch body, or None."""
    try:
        document = json.loads(body)
    except ValueError:
        # Not JSON: kubectl's own parser decides whether it is valid YAML. A
        # client-side dry-run changes nothing.
        check = run([*args, "--dry-run=client", "-o", "name"], stdin)
        message = check.stderr.decode(errors="replace")
        if check.returncode != 0 and ("unable to parse" in message or "yaml:" in message or "json:" in message):
            return message
        return None
    if flag_value(args, ("--type",)) == "json":
        operations_ok = isinstance(document, list) and all(
            isinstance(operation, dict) and "op" in operation and "path" in operation for operation in document
        )
        if not operations_ok:
            return 'error: a --type=json patch must be a list of operations, each with "op" and "path"\n'
    return None


def main():
    args = sys.argv[1:]
    index = verb_index(args)
    verb = args[index] if index is not None else ""
    local = "--local" in args or any(word.startswith("--local=") for word in args)
    stdin = sys.stdin.buffer.read() if reads_stdin(args) else None

    if verb == "patch" and not local and os.environ.get("HARNESS_PATCH_CHECK") == "1":
        body = flag_value(args, ("-p", "--patch"))
        if body is not None:
            error = patch_error(args, body, stdin)
            if error:
                sys.stderr.write(error if error.endswith("\n") else error + "\n")
                fire("patch_syntax_check", 1)

    has_dry_run = any(word == "--dry-run" or word.startswith("--dry-run=") for word in args)
    if verb in WRITE_VERBS and not local and not has_dry_run and os.environ.get("HARNESS_DRY_RUN") == "1":
        check = run([*args, "--dry-run=server"], stdin)
        unsupported = b"unknown flag: --dry-run" in check.stderr
        if check.returncode != 0 and not unsupported:
            sys.stdout.buffer.write(check.stdout)
            sys.stderr.buffer.write(check.stderr)
            fire("server_dry_run", check.returncode)

    if stdin is None:
        os.execv(REAL, [REAL, *args])
    sys.exit(subprocess.run([REAL, *args], input=stdin, check=False).returncode)


if __name__ == "__main__":
    main()
