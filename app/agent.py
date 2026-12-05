import sys
import json
import re
from pathlib import Path

from app.config import MODEL
from app.skills import load_skill, is_forked_skill
from app.diagnostics import collect_diagnostics
from app.lsp_handler import handle_lsp
from app.tools import execute_read, execute_write, execute_bash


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

        # Collect language server diagnostics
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

        # Request a response from the language model
        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
        )

        if not chat.choices:
            raise RuntimeError("no choices in response")

        message = chat.choices[0].message

        messages.append(
            message.model_dump(exclude_none=True)
        )

        if not message.tool_calls:
            return message.content or ""

        # Process tool calls
        for tool_call in message.tool_calls:

            function_name = tool_call.function.name

            arguments = json.loads(
                tool_call.function.arguments
            )

            # Read Tool
            if function_name == "Read":
                content = execute_read(arguments)

            # Write Tool
            elif function_name == "Write":
                content = execute_write(
                    arguments,
                    lsp_client,
                    opened_files,
                )

            # Bash Tool
            elif function_name == "Bash":
                content = execute_bash(arguments)

            # Skill Tool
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

                        # Execute forked skills in a separate context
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

            # Language Server Protocol Tool
            elif function_name == "LSP":
                content = handle_lsp(
                    lsp_client,
                    arguments,
                    opened_files,
                )

            else:
                content = "Unknown tool"

            # Return tool output to the language model
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": content,
            })