import argparse

from openai import OpenAI

from app.lsp_client import LSPClient
from app.agent import run_agent
from app.tool_schemas import TOOLS, LSP_TOOL
from app.skills import discover_skills, load_skill
from app.config import API_KEY, BASE_URL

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

    tools = TOOLS.copy()


    if lsp_client is not None:
        tools.append(LSP_TOOL)

        
    answer = run_agent(
        client,
        messages,
        tools,
        lsp_client,
    )

    print(answer)

if __name__ == "__main__":
    main()