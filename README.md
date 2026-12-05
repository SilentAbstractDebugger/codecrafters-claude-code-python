
# AI-Powered Coding Assistant — Claude Code Implementation

[![progress-banner](https://backend.codecrafters.io/progress/claude-code/74f5af63-c9e5-4a9c-90a4-9590641ba47b)](https://app.codecrafters.io/users/SilentAbstractDebugger?r=2qF)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![OpenRouter](https://img.shields.io/badge/OpenRouter-LLM_API-blue)
![Architecture](https://img.shields.io/badge/Architecture-Modular-green)
![LSP](https://img.shields.io/badge/LSP-Integrated-orange)
![Agentic AI](https://img.shields.io/badge/Agentic_AI-Tool_Calling-purple)

## Overview

A command-line AI coding assistant built from scratch in Python,
inspired by Claude Code and developed through the CodeCrafters
"Build Your Own Claude Code" challenge.

The assistant integrates large language models with an iterative
agent execution loop, structured tool calling, reusable skills,
isolated subagent contexts, and Language Server Protocol (LSP)
integration.

It enables an LLM to interact with project files, execute supported
commands, navigate source code, and receive diagnostic feedback.

## Key Features

| Feature | Description |
|---|---|
| LLM Integration | OpenAI-compatible API communication through OpenRouter |
| Agent Execution Loop | Iterative model interaction and tool execution |
| File Reading | Read source files and return their contents |
| File Writing | Create or modify files with LSP synchronization |
| Shell Execution | Execute a restricted set of supported commands |
| Skill Discovery | Automatically discover project-specific skills |
| Skill Invocation | Invoke reusable instructions through slash commands |
| Argument Substitution | Dynamically expand skill arguments |
| Multiple Skills | Process multiple skill invocations in a single request |
| Subagent Execution | Execute forked skills in separate conversation contexts |
| Go to Definition | Locate symbol definitions through LSP |
| Find References | Locate symbol references across source files |
| Diagnostic Feedback | Provide language server diagnostics to the LLM |

## System Architecture

```mermaid
flowchart TD
    A[User Prompt] --> B[CLI Entry Point]
    B --> C[Skill Discovery and Expansion]
    C --> D[Agent Execution Loop]
    D --> E[LLM API - OpenRouter]
    E --> F{Tool Call Required?}
    F -->|No| G[Final Response]
    F -->|Yes| H[Tool Dispatcher]

    H --> I[Read Tool]
    H --> J[Write Tool]
    H --> K[Bash Tool]
    H --> L[Skill Tool]
    H --> M[LSP Tool]

    L --> N[Forked Subagent]
    N --> E

    J --> O[LSP Synchronization]
    M --> P[Language Server]
    O --> P
    P --> Q[Diagnostic Feedback]

    I --> R[Tool Results]
    J --> R
    K --> R
    L --> R
    M --> R
    Q --> D
    R --> D
```

## Project Structure

The implementation follows a modular architecture with separate
responsibilities for agent execution, tool management, configuration,
skill processing, and language server communication.

```text
codecrafters-claude-code-python/
|
|-- app/
|   |-- main.py
|   |-- config.py
|   |-- agent.py
|   |-- tools.py
|   |-- tool_schemas.py
|   |-- skills.py
|   |-- diagnostics.py
|   |-- lsp_handler.py
|   |-- lsp_client.py
|
|-- .codecrafters/
|-- codecrafters.yml
|-- lsp_tool.json
|-- pyproject.toml
|-- uv.lock
|-- your_program.sh
|-- README.md
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `main.py` | CLI entry point and application initialization |
| `config.py` | API credentials, endpoint, and model configuration |
| `agent.py` | Agent execution loop and tool dispatch |
| `tools.py` | File operations and supported shell commands |
| `tool_schemas.py` | Structured LLM tool definitions |
| `skills.py` | Skill discovery, invocation, and argument substitution |
| `diagnostics.py` | Language server diagnostic processing |
| `lsp_handler.py` | LSP navigation and file synchronization |
| `lsp_client.py` | Language server communication |

## Agent Execution Workflow

1. Accept a user prompt through the command-line interface.
2. Discover available project-specific skills.
3. Expand explicitly invoked skills and their arguments.
4. Initialize the conversation and available tool definitions.
5. Send the conversation to the configured language model.
6. Inspect the model response for tool calls.
7. Execute the requested supported tools.
8. Append tool results to the conversation.
9. Collect language server diagnostics when available.
10. Repeat the execution loop until the model returns a final response.

## Tool Calling

The assistant uses structured function schemas compatible with
the OpenAI tool-calling interface.

| Tool | Purpose |
|---|---|
| `Read` | Read file contents |
| `Write` | Write content and synchronize with the language server |
| `Bash` | Execute supported shell commands |
| `Skill` | Load or execute reusable skill instructions |
| `LSP` | Navigate symbol definitions and references |

Tool results are returned to the language model as conversation
messages, allowing subsequent decisions to incorporate execution
results.

## Skill Management

Skills are discovered from project-specific directories:

```text
.claude/
    skills/
        example-skill/
            SKILL.md
            scripts/
```

The skill system supports:

- Skill discovery through Markdown frontmatter.
- Explicit invocation using slash commands.
- Multiple skill invocations.
- Positional argument substitution.
- Shared arguments through `$ARGUMENTS`.
- Bundled script execution.
- Forked skills with separate conversation contexts.

Example invocation:

```bash
./your_program.sh -p "/example-skill argument1 argument2"
```

Forked skills can be configured using `context: fork` in their
frontmatter. They execute through a recursive agent invocation
and return their final response to the parent agent.

## Language Server Protocol Integration

The assistant integrates with an available language server to
provide code-aware navigation and diagnostic feedback.

Supported capabilities include:

- Go to definition.
- Find references.
- Synchronization of modified files.
- Tracking opened files.
- Processing language server diagnostics.
- Returning diagnostic feedback to the language model.

The LSP tool is conditionally enabled when a language server
client is available.

## Technology Stack

| Technology | Usage |
|---|---|
| Python | Core implementation |
| OpenAI Python SDK | LLM communication and tool calling |
| OpenRouter | Language model API provider |
| JSON | Structured tool arguments and responses |
| Language Server Protocol | Code navigation and diagnostics |
| subprocess | Supported command execution |
| pathlib | File system operations |
| Regular Expressions | Skill argument processing |
| uv | Dependency and environment management |
| Git and GitHub | Version control |
| CodeCrafters | Challenge-based implementation and testing |

## Installation

### Prerequisites

- Git
- uv
- An OpenRouter API key for live LLM requests
- A compatible language server for LSP features

### Clone the Repository

```bash
git clone https://github.com/SilentAbstractDebugger/codecrafters-claude-code-python.git

cd codecrafters-claude-code-python
```

### Install Dependencies

```bash
uv sync
```

### Configure Environment Variables

Linux or macOS:

```bash
export OPENROUTER_API_KEY="YOUR_API_KEY"
```

Windows PowerShell:

```powershell
$env:OPENROUTER_API_KEY = "YOUR_API_KEY"
```

Optional configuration:

| Variable | Default |
|---|---|
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` |
| `OPENROUTER_MODEL` | `anthropic/claude-haiku-4.5` |

Never commit API credentials to version control.

## Usage

Linux or macOS:

```bash
./your_program.sh -p "Explain what dynamic programming is."
```

Windows PowerShell:

```powershell
uv run python -m app.main -p "Explain what dynamic programming is."
```

Read a project file:

```bash
uv run python -m app.main -p "Read README.md and summarize it."
```

Shell-based tools may require a compatible Unix-like environment.

## Testing and Validation

The implementation has been validated through Python compilation,
module import verification, and CodeCrafters challenge testing.

### Syntax Verification

```bash
uv run python -m compileall -f app
```

### Import Verification

```bash
uv run python -c "import app.main; print('All imports successful')"
```

### Static Analysis

```bash
uvx ruff check app --select F821,F822,F823
```

### CodeCrafters Tests

```bash
codecrafters test
```

### Validation Status

- Python syntax verification passed for all nine modules.
- Application import verification passed.
- CodeCrafters test run passed after modularization.
- Full post-refactoring regression coverage remains to be verified.

## Engineering Concepts Demonstrated

- Agentic AI system design
- LLM orchestration
- Structured function calling
- REST API integration
- Iterative agent execution
- Recursive subagent execution
- Context isolation
- Modular software architecture
- Language Server Protocol integration
- Diagnostic feedback loops
- Dependency management
- Software testing and debugging

## Current Limitations

This is an educational implementation rather than a
production-ready coding assistant.

- Shell execution is restricted to supported commands.
- Some commands are specific to challenge test scenarios.
- LSP functionality requires a compatible language server.
- Agent execution does not currently enforce a maximum iteration limit.
- File operations do not implement comprehensive sandboxing.
- Skill metadata parsing supports a limited frontmatter format.
- Shell command compatibility varies across operating systems.

Use the assistant only in trusted development environments.

## Future Improvements

- Configurable agent iteration limits.
- Improved exception handling and structured logging.
- Workspace-level file access restrictions.
- User approval for sensitive tool operations.
- Comprehensive automated unit and integration tests.
- More flexible and portable command execution.
- Additional language server operations.
- Conversation persistence and session management.
- Token usage and execution cost tracking.

## Acknowledgements

Developed as part of the
[CodeCrafters Build Your Own Claude Code Challenge](https://codecrafters.io/challenges/claude-code).

Inspired by Claude Code and modern tool-enabled AI coding assistants.

This project is an independent educational implementation and is
not an official Anthropic product.
