from pathlib import Path
import re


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

    # Discover multiple invoked skills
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

    # Substitute arguments in every skill body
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