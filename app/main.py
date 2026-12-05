import argparse
import os
import sys
import json

from openai import OpenAI

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL",
    default="https://openrouter.ai/api/v1"
)
MODEL = os.getenv(
    "OPENROUTER_MODEL",
    default="anthropic/claude-haiku-4.5"
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    # CHANGE 1: Maintain conversation history
    messages = [
        {"role": "user", "content": args.p}
    ]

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
        }
    ]

    # CHANGE 2: Agent loop
    while True:

        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
        )

        if not chat.choices:
            raise RuntimeError("no choices in response")

        message = chat.choices[0].message

        # CHANGE 3: Store assistant response
        messages.append(
            message.model_dump(exclude_none=True)
        )

        # No tool calls means final answer is ready
        if not message.tool_calls:
            print(message.content)
            break

        # CHANGE 4: Execute every requested tool
        for tool_call in message.tool_calls:

            function_name = tool_call.function.name
            arguments = json.loads(
                tool_call.function.arguments
            )

            if function_name == "Read":
                file_path = arguments["file_path"]

                with open(file_path, "r", encoding="utf-8") as file:
                    content = file.read()
            else:
                content = "Unknown tool"

            # CHANGE 5: Send tool result back to LLM
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": content,
            })


if __name__ == "__main__":
    main()