TOOLS = [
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
    },
]


LSP_TOOL = {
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
                        "findReferences",
                    ],
                },
                "filePath": {
                    "type": "string",
                    "description": (
                        "Absolute path, or a path relative "
                        "to the agent's current working directory."
                    ),
                },
                "line": {
                    "type": "integer",
                    "minimum": 1,
                    "description": (
                        "1-based line number of the symbol."
                    ),
                },
                "character": {
                    "type": "integer",
                    "minimum": 1,
                    "description": (
                        "1-based character offset in UTF-16 "
                        "code units (same as character count "
                        "for ASCII)."
                    ),
                },
            },
            "required": [
                "operation",
                "filePath",
                "line",
                "character",
            ],
        },
    },
}