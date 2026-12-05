import os
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

def collect_diagnostics(
    lsp_client,
    opened_files,
    diagnostic_state,
    messages,
):

    if lsp_client is None:
        return

    # Read newly available notifications
    response = lsp_client.call(
        "notifications",
        {
            "after": diagnostic_state["cursor"],
            "timeoutMs": 0
        }
    )

    # Handle wrapped response if present
    if isinstance(response, dict) and "result" in response:
        response = response["result"]

    # Always update cursor
    diagnostic_state["cursor"] = response["cursor"]

    # Process notifications
    for notification in response["notifications"]:

        if notification.get("method") != \
                "textDocument/publishDiagnostics":
            continue

        params = notification["params"]

        uri = params["uri"]

        version = params.get("version")

        # Ignore stale or mismatched versions
        if version is not None:
            if opened_files.get(uri) != version:
                continue

        # Latest current report replaces previous report
        diagnostic_state["current"][uri] = params.get(
            "diagnostics", []
        )

    # Find latest tool result
    latest_tool = None

    for message in reversed(messages):

        if message.get("role") == "tool":
            latest_tool = message
            break

    if latest_tool is None:
        return

    output = []

    # Process current diagnostics for every file
    for uri, diagnostics in diagnostic_state["current"].items():

        previous = diagnostic_state["shown"].get(
            uri, set()
        )

        current = set()

        new_issues = []

        for diagnostic in diagnostics:

            start = diagnostic["range"]["start"]

            line = start["line"] + 1

            character = start["character"] + 1

            message = diagnostic["message"]

            severity = diagnostic.get("severity")

            # Identify each diagnostic uniquely
            key = (
                line,
                character,
                message,
                severity
            )

            if key not in previous and key not in current:

                new_issues.append(
                    f"  [Line {line}:{character}] {message}"
                )

            current.add(key)

        # Store latest shown diagnostic state
        diagnostic_state["shown"][uri] = current

        if new_issues:

            file_path = url2pathname(
                urlparse(uri).path
            )

            relative_path = os.path.relpath(
                file_path,
                Path.cwd()
            )

            output.append(f"{relative_path}:")
            output.extend(new_issues)
            output.append("")

    # Append only new issues to latest tool result
    if output:

        feedback = (
            "\n\n<new-diagnostics>"
            "The following new diagnostic issues "
            "were detected:\n\n"
            + "\n".join(output)
            + "</new-diagnostics>"
        )

        latest_tool["content"] += feedback
