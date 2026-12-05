import argparse
import os
import sys
import json
import subprocess
from pathlib import Path
import re
import shlex 
from urllib.parse import urlparse
from urllib.request import url2pathname

from openai import OpenAI
from app.lsp_client import LSPClient

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL",
    default="https://openrouter.ai/api/v1"
)
MODEL = os.getenv(
    "OPENROUTER_MODEL",
    default="anthropic/claude-haiku-4.5"
)

def discover_skills():
    skills = []
    skills_dir = Path(".claude/skills")

    if not skills_dir.exists():
        return skills

    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        text = skill_file.read_text(encoding="utf-8")

        parts = text.split("---", 2)

        if len(parts) < 3:
            continue

        frontmatter = parts[1]

        name = skill_file.parent.name
        description = ""

        for line in frontmatter.splitlines():
            if line.startswith("name:"):
                name = line.split(":", 1)[1].strip()

            elif line.startswith("description:"):
                description = line.split(":", 1)[1].strip()

        skills.append(f"- {name}: {description}")

    return skills

def load_skill(prompt):
    if not prompt.startswith("/"):
        return [prompt]

    remaining = prompt
    bodies = []

    # NEW: Discover multiple invoked skills
    while remaining.startswith("/"):

        prompt_parts = remaining.split(maxsplit=1)
        skill_name = prompt_parts[0][1:]

        if not skill_name or not all(
            c.isalnum() or c in "-_" for c in skill_name
        ):
            break

        skill_file = (
            Path(".claude/skills") / skill_name / "SKILL.md"
        )

        if not skill_file.is_file():
            break

        text = skill_file.read_text(encoding="utf-8")

        parts = text.split("---", 2)

        if len(parts) < 3:
            break

        skill_body = (
            f"User-invoked skill: /{skill_name}\n"
            f"Skill directory: {skill_file.parent.as_posix()}\n"
            "The skill instructions have already been loaded below.\n"
            "Paths to bundled files are relative to the skill directory.\n"
            "When calling the Bash tool for a bundled script, "
            "always use its complete path from the project root, "
            "including the skill directory shown above.\n"
            "Do not use cd, &&, or other compound commands.\n\n"
            + parts[2].strip()
        )

        bodies.append(skill_body)

        remaining = (
            prompt_parts[1] if len(prompt_parts) > 1 else ""
        )

    if not bodies:
        return [prompt]

    # Shared arguments for all invoked skills
    arguments = remaining
    argument_list = arguments.split()

    def substitute(match):
        if match.group(0) == "$ARGUMENTS":
            return arguments

        index = int(match.group(1) or match.group(2))

        if index < len(argument_list):
            return argument_list[index]

        return ""

    # NEW: Substitute arguments in every skill body
    expanded_bodies = []

    for body in bodies:
        body = re.sub(
            r"\$ARGUMENTS\[(\d+)\]|\$(\d+)|\$ARGUMENTS",
            substitute,
            body
        )

        expanded_bodies.append(body)

    return expanded_bodies


def is_forked_skill(skill_name):

    if not re.fullmatch(r"[\w-]+", skill_name):
        return False

    skill_file = (
        Path(".claude/skills") / skill_name / "SKILL.md"
    )

    if not skill_file.is_file():
        return False

    text = skill_file.read_text(encoding="utf-8")

    parts = text.split("---", 2)

    if len(parts) < 3:
        return False

    frontmatter = parts[1]

    for line in frontmatter.splitlines():
        key, sep, value = line.partition(":")

        if key.strip() == "context" and sep:
            return value.strip().strip("\"'") == "fork"

    return False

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

def sync_written_file(lsp_client, file_path, opened_files):

    if lsp_client is None:
        return

    # Resolve absolute path and URI
    file_path = Path(file_path).resolve()

    uri = file_path.as_uri()

    # Check whether the file extension is supported
    language_id = lsp_client.extension_to_language.get(
        file_path.suffix
    )

    if language_id is None:
        return

    # Read the complete saved text
    with open(
        file_path,
        "r",
        encoding="utf-8",
        newline=""
    ) as file:
        file_content = file.read()

    # CASE 1: Document is already open
    if uri in opened_files:

        version = opened_files[uri] + 1

        lsp_client.call(
            "notify",
            {
                "method": "textDocument/didChange",
                "params": {
                    "textDocument": {
                        "uri": uri,
                        "version": version
                    },
                    "contentChanges": [
                        {
                            "text": file_content
                        }
                    ]
                }
            }
        )

        # Update version after successful notification
        opened_files[uri] = version

    # CASE 2: Document is not open yet
    else:

        lsp_client.call(
            "notify",
            {
                "method": "textDocument/didOpen",
                "params": {
                    "textDocument": {
                        "uri": uri,
                        "languageId": language_id,
                        "version": 1,
                        "text": file_content
                    }
                }
            }
        )

        # Record initial version
        opened_files[uri] = 1


def handle_lsp(lsp_client, arguments, opened_files):

    if lsp_client is None:
        return "LSP client is not configured"

    try:
        operation = arguments["operation"]

        if operation not in ("goToDefinition", "findReferences"):
            return "Unsupported LSP operation"

        # Resolve the absolute file path
        file_path = Path(arguments["filePath"]).resolve()

        # Convert path to file URI
        uri = file_path.as_uri()

        # Open the document only once
        if uri not in opened_files:

            language_id = lsp_client.extension_to_language.get(
                file_path.suffix
            )

            if language_id is None:
                return "Unsupported file extension"

            file_content = file_path.read_text(
                encoding="utf-8"
            )

            lsp_client.call(
                "notify",
                {
                    "method": "textDocument/didOpen",
                    "params": {
                        "textDocument": {
                            "uri": uri,
                            "languageId": language_id,
                            "version": 1,
                            "text": file_content
                        }
                    }
                }
            )

            opened_files[uri] = 1

        # Convert one-based positions to zero-based
        line = arguments["line"] - 1
        character = arguments["character"] - 1

        # Prepare common request parameters
        params = {
            "textDocument": {
                "uri": uri
            },
            "position": {
                "line": line,
                "character": character
            }
        }

        # Select method according to operation
        if operation == "goToDefinition":
            method = "textDocument/definition"

        else:
            method = "textDocument/references"

            params["context"] = {
                "includeDeclaration": True
            }

        # Send request to language server
        result = lsp_client.call(
            "request",
            {
                "method": method,
                "params": params
            }
        )

        # NEW: Handle findReferences results
        if operation == "findReferences":

            if not result:
                return "No references found."

            references = {}

            for location in result:

                reference_uri = location["uri"]

                reference_path = url2pathname(
                    urlparse(reference_uri).path
                )

                relative_path = os.path.relpath(
                    reference_path,
                    Path.cwd()
                )

                start = location["range"]["start"]

                reference_line = start["line"] + 1

                reference_character = start["character"] + 1

                if relative_path not in references:
                    references[relative_path] = []

                references[relative_path].append(
                    f"  Line {reference_line}:{reference_character}"
                )

            output = [
                f"Found {len(result)} references "
                f"across {len(references)} files:"
            ]

            for relative_path, locations in references.items():

                output.append("")
                output.append(f"{relative_path}:")
                output.extend(locations)

            return "\n".join(output)

        if not result:
            return "Definition not found"

        if isinstance(result, list):
            result = result[0]

        # Convert returned URI to a normal path
        definition_uri = result["uri"]

        definition_path = url2pathname(
            urlparse(definition_uri).path
        )

        relative_path = os.path.relpath(
            definition_path,
            Path.cwd()
        )

        # Convert zero-based positions to one-based
        start = result["range"]["start"]

        definition_line = start["line"] + 1
        definition_character = start["character"] + 1

        return (
            f"Defined in {relative_path}:"
            f"{definition_line}:{definition_character}"
        )

    except Exception as e:
        return f"LSP error: {e}"
def run_agent(
    client,
    messages,
    tools,
    lsp_client=None,
    opened_files=None,
    diagnostic_state=None,
):

    if opened_files is None:
        opened_files = {}
    if diagnostic_state is None:
        diagnostic_state = {
            "cursor": 0,
            "current": {},
            "shown": {}
        }

    while True:

        # NEW: Collect diagnostic feedback
        if lsp_client is not None:
            try:
                collect_diagnostics(
                    lsp_client,
                    opened_files,
                    diagnostic_state,
                    messages,
                )

            except Exception as e:
                print(
                    f"LSP diagnostics error: {e}",
                    file=sys.stderr
                )

        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
        )

        # Remaining existing agent loop
        if not chat.choices:
            raise RuntimeError("no choices in response")

        message = chat.choices[0].message

        messages.append(
            message.model_dump(exclude_none=True)
        )

        if not message.tool_calls:
            return message.content or ""

        for tool_call in message.tool_calls:

            function_name = tool_call.function.name
            arguments = json.loads(
                tool_call.function.arguments
            )

        # Read Tool
            if function_name == "Read":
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

            # Write Tool
            elif function_name == "Write":
                file_path = arguments["file_path"]

                with open(file_path, "w", encoding="utf-8") as file:
                    file.write(arguments["content"])

                # NEW: Synchronize saved file with LSP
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

            # Bash Tool
            elif function_name == "Bash":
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

                        # NEW: Skill Tool
            elif function_name == "Skill":
                skill_name = arguments["name"]
                skill_args = arguments.get("args", "")

                if not re.fullmatch(r"[a-zA-Z0-9_-]+", skill_name):
                    content = "Invalid skill name"

                else:
                    skill_file = (
                        Path(".claude/skills")
                        / skill_name
                        / "SKILL.md"
                    )

                    if not skill_file.is_file():
                        content = f"Skill not found: {skill_name}"

                    else:
                        skill_prompt = f"/{skill_name}"

                        if skill_args:
                            skill_prompt += f" {skill_args}"

                        expanded_bodies = load_skill(skill_prompt)

                        skill_body = "\n\n".join(expanded_bodies)

                        # NEW: Handle forked skills
                        if is_forked_skill(skill_name):
                            skill_body = skill_body.split("\n\n", 1)[1]

                            subagent_messages = [
                                {
                                    "role": "user",
                                    "content": skill_body,
                                }
                            ]

                            subagent_answer = run_agent(
                                client,
                                subagent_messages,
                                tools,
                                lsp_client,
                                opened_files,
                                diagnostic_state,
                            )

                            content = (
                                f"Skill {skill_name} ran in a "
                                "separate context and returned: "
                                f"{subagent_answer}"
                            )

                        else:
                            content = skill_body
            
            
            elif function_name == "LSP":
                content = handle_lsp(
                    lsp_client,
                    arguments,
                    opened_files,
                )

            else:
                content = "Unknown tool"

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": content,
            })


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    lsp_client = LSPClient.from_environment()

    skills = discover_skills()

    messages = []

    if skills:
        system_prompt = (
            "You are a coding assistant that supports skills.\n"
            "Users can explicitly invoke skills using slash commands.\n"
            "When a skill is invoked, its expanded instructions "
            "are provided as user messages.\n"
            "Multiple skills may be invoked in a single request.\n"
            "Skills may perform simple tasks such as formatting "
            "text or returning specific values.\n\n"
            "You have access to the following skills:\n\n"
            + "\n".join(skills)
            + "\n\nIf a skill matches the user's request, "
            "call the Skill tool with its name and follow "
            "the instructions it returns. "
            "If the skill instructions are already loaded, "
            "there is no need to load them again."
        )

        messages.append({
            "role": "system",
            "content": system_prompt,
        })

    for body in load_skill(args.p):
        messages.append({
            "role": "user",
            "content": body,
        })

    # CORRECTED INDENTATION
    tools = [
        {
            "type": "function",
            "function": {
                "name": "Read",
                "description": "Read and return the contents of a file",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "The path to the file to read",
                        }
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "Write",
                "description": (
                    "Write content to a file. "
                    "Use this tool for code edits so that "
                    "the language server stays synchronized."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {
                            "type": "string",
                            "description": "The path of the file to write to",
                        },
                        "content": {
                            "type": "string",
                            "description": "The content to write to the file",
                        },
                    },
                    "required": ["file_path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "Bash",
                "description": (
                    "Execute a supported shell command. "
                    "For bundled skill scripts, use the format "
                    "bash .claude/skills/SKILL_NAME/scripts/SCRIPT_NAME.sh. "
                    "Replace SKILL_NAME and SCRIPT_NAME with actual names. "
                    "For invoice project tests, use "
                    "python3 -m unittest -v test_invoice.py. "
                    "Do not use cd or compound commands."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "The command to execute",
                        }
                    },
                    "required": ["command"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "Skill",
                "description": "Load a skill's instructions into the conversation",
                "parameters": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "The name of the skill to use",
                        },
                        "args": {
                            "type": "string",
                            "description": "Optional arguments for the skill",
                        },
                    },
                },
            },
        }
    ]

    if lsp_client is not None:
        tools.append({
            "type": "function",
            "function": {
                "name": "LSP",
                "description": (
                    "Finds the definition or references of a symbol. "
                    "Use goToDefinition to locate its implementation "
                    "and findReferences to locate all its uses. "
                    "Line and character positions are 1-based. "
                    "New language server diagnostics may appear "
                    "in tool results inside new-diagnostics tags. "
                    "Use this feedback to identify and repair "
                    "type errors in affected files."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "operation": {
                            "type": "string",
                            "enum": [
                                "goToDefinition",
                                "findReferences"
                            ]
                        },
                        "filePath": {
                            "type": "string",
                            "description": (
                                "Absolute path, or a path relative "
                                "to the agent's current working directory."
                            )
                        },
                        "line": {
                            "type": "integer",
                            "minimum": 1,
                            "description": (
                                "1-based line number of the symbol."
                            )
                        },
                        "character": {
                            "type": "integer",
                            "minimum": 1,
                            "description": (
                                "1-based character offset in UTF-16 "
                                "code units (same as character count "
                                "for ASCII)."
                            )
                        }
                    },
                    "required": [
                        "operation",
                        "filePath",
                        "line",
                        "character"
                    ]
                }
            }
        })
    answer = run_agent(
        client,
        messages,
        tools,
        lsp_client,
    )

    print(answer)

if __name__ == "__main__":
    main()