from pathlib import Path
from typing import Any


def _line_range(content: str) -> tuple[int, int]:
    lines = content.splitlines()
    if not lines:
        return 1, 1
    return 1, len(lines)


def smart_chunk(
    parsed_ast: dict[str, Any], raw_content: str, file_path: str, repo_url: str
) -> list[dict[str, Any]]:
    language = parsed_ast.get("language", "unknown")
    imports = parsed_ast.get("imports", [])
    functions = parsed_ast.get("functions", [])
    classes = parsed_ast.get("classes", [])

    chunks: list[dict[str, Any]] = []

    for function_node in functions:
        chunks.append(
            {
                "content": function_node.get("content", ""),
                "file_path": file_path,
                "repo_url": repo_url,
                "type": "function",
                "name": function_node.get("name", "anonymous"),
                "calls": function_node.get("calls", []),
                "called_by": [],
                "imports": imports,
                "start_line": function_node.get("start_line", 1),
                "end_line": function_node.get("end_line", 1),
                "language": language,
            }
        )

    for class_node in classes:
        chunks.append(
            {
                "content": class_node.get("content", ""),
                "file_path": file_path,
                "repo_url": repo_url,
                "type": "class",
                "name": class_node.get("name", "anonymous"),
                "calls": [],
                "called_by": [],
                "imports": imports,
                "start_line": class_node.get("start_line", 1),
                "end_line": class_node.get("end_line", 1),
                "language": language,
            }
        )

    if chunks:
        return chunks

    start_line, end_line = _line_range(raw_content)
    return [
        {
            "content": raw_content,
            "file_path": file_path,
            "repo_url": repo_url,
            "type": "module",
            "name": Path(file_path).name or "module",
            "calls": [],
            "called_by": [],
            "imports": imports,
            "start_line": start_line,
            "end_line": end_line,
            "language": language,
        }
    ]
