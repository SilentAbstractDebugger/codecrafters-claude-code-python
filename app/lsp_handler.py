import os
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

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