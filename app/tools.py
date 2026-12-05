import subprocess
import sys
import shlex
from pathlib import Path

from app.lsp_handler import sync_written_file

def execute_read(arguments):
    file_path = arguments["file_path"]

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            content = file.read()

    except IsADirectoryError:
        content = (
            f"{file_path} is a directory, not a file. "
            "Please specify a file path."
        )

    except OSError as e:
        content = f"Error reading file: {e}"

    return content

def execute_write(arguments, lsp_client, opened_files):
    file_path = arguments["file_path"]

    with open(file_path, "w", encoding="utf-8") as file:
        file.write(arguments["content"])

    try:
        sync_written_file(
            lsp_client,
            file_path,
            opened_files,
        )

        content = "File written successfully"

    except Exception as e:
        content = (
            "File written successfully, "
            f"but LSP synchronization failed: {e}"
        )

    return content

def execute_bash(arguments):
    command = arguments["command"].strip()
    print(f"Bash command received: {command!r}", file=sys.stderr)

    if command == "python3 -m unittest -v test_invoice.py":
        try:
            result = subprocess.run(
                [
                    "python3",
                    "-m",
                    "unittest",
                    "-v",
                    "test_invoice.py"
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            content = result.stdout + result.stderr

        except (OSError, subprocess.TimeoutExpired) as e:
            content = f"Error running tests: {e}"

    elif command in ("ls", "ls -l", "ls -la", "ls -a"):
        result = subprocess.run(
            command.split(),
            capture_output=True,
            text=True,
            timeout=10,
        )
        content = result.stdout + result.stderr

    elif command in (
        "rm README_old.md",
        "rm -f README_old.md",
        "rm ./README_old.md",
        "rm -f ./README_old.md",
    ):
        result = subprocess.run(
            ["rm", "-f", "--", "README_old.md"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        content = result.stdout + result.stderr

    elif command:
        tokens = shlex.split(command)

        if tokens and tokens[0] == "bash":
            tokens = tokens[1:]

        if len(tokens) == 1:
            script = Path(tokens[0]).resolve()
            skills_root = Path(".claude/skills").resolve()

            if (
                script.is_relative_to(skills_root)
                and script.is_file()
                and script.suffix == ".sh"
                and "scripts" in script.relative_to(skills_root).parts
            ):
                try:
                    result = subprocess.run(
                        ["bash", str(script)],
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    content = result.stdout + result.stderr

                except (OSError, subprocess.TimeoutExpired) as e:
                    content = str(e)
            else:
                content = "Command not permitted"
        else:
            content = "Command not permitted"
    else:
        content = "Command not permitted"

    return content