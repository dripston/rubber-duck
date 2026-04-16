import ast
from pathlib import Path
from typing import Any


def _empty_result(language: str) -> dict[str, Any]:
    return {"language": language, "functions": [], "classes": [], "imports": []}


def _slice_content(content: str, start_line: int, end_line: int) -> str:
    lines = content.splitlines()
    if not lines:
        return ""
    start_idx = max(start_line - 1, 0)
    end_idx = max(end_line, start_line)
    return "\n".join(lines[start_idx:end_idx])


def _python_call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _python_call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    if isinstance(node, ast.Call):
        return _python_call_name(node.func)
    return None


def _python_import_to_string(node: ast.AST, content: str) -> str | None:
    src = ast.get_source_segment(content, node)
    if src:
        return src.strip()
    if isinstance(node, ast.Import):
        names = ", ".join(alias.name for alias in node.names)
        return f"import {names}"
    if isinstance(node, ast.ImportFrom):
        module = node.module or ""
        names = ", ".join(alias.name for alias in node.names)
        dots = "." * node.level
        return f"from {dots}{module} import {names}"
    return None


def _parse_python(content: str) -> dict[str, Any]:
    result = _empty_result("python")
    try:
        tree = ast.parse(content)
    except Exception:
        return result

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            import_stmt = _python_import_to_string(node, content)
            if import_stmt:
                result["imports"].append(import_stmt)

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start_line = getattr(node, "lineno", 1)
            end_line = getattr(node, "end_lineno", start_line)
            calls = []
            for sub_node in ast.walk(node):
                if isinstance(sub_node, ast.Call):
                    name = _python_call_name(sub_node.func)
                    if name:
                        calls.append(name)
            result["functions"].append(
                {
                    "name": node.name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "calls": sorted(set(calls)),
                    "content": _slice_content(content, start_line, end_line),
                }
            )
        elif isinstance(node, ast.ClassDef):
            start_line = getattr(node, "lineno", 1)
            end_line = getattr(node, "end_lineno", start_line)
            result["classes"].append(
                {
                    "name": node.name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "content": _slice_content(content, start_line, end_line),
                }
            )

    return result


def _get_js_parser():
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_javascript

        try:
            language = Language(tree_sitter_javascript.language())
        except TypeError:
            language = tree_sitter_javascript.language()

        try:
            parser = Parser(language)
        except TypeError:
            parser = Parser()
            parser.set_language(language)

        return parser
    except Exception:
        return None


def _node_text(content_bytes: bytes, node: Any) -> str:
    try:
        return content_bytes[node.start_byte : node.end_byte].decode("utf-8")
    except Exception:
        return ""


def _node_line_range(node: Any) -> tuple[int, int]:
    start_line = int(node.start_point[0]) + 1
    end_line = int(node.end_point[0]) + 1
    return start_line, end_line


def _find_child_by_type(node: Any, node_type: str) -> Any | None:
    for child in node.children:
        if child.type == node_type:
            return child
    return None


def _js_call_name(content_bytes: bytes, call_node: Any) -> str | None:
    target = (
        call_node.child_by_field_name("function")
        or call_node.child_by_field_name("callee")
        or call_node.child_by_field_name("constructor")
    )
    if target is None:
        return None
    text = _node_text(content_bytes, target).strip()
    return text or None


def _js_function_name(node: Any, parent: Any, content_bytes: bytes) -> str:
    name_node = node.child_by_field_name("name")
    if name_node is not None:
        text = _node_text(content_bytes, name_node).strip()
        if text:
            return text

    if parent is not None and parent.type == "variable_declarator":
        var_name = parent.child_by_field_name("name")
        if var_name is not None:
            text = _node_text(content_bytes, var_name).strip()
            if text:
                return text

    return "anonymous"


def _parse_javascript(content: str) -> dict[str, Any]:
    result = _empty_result("javascript")
    parser = _get_js_parser()
    if parser is None:
        return result

    content_bytes = content.encode("utf-8")
    try:
        tree = parser.parse(content_bytes)
    except Exception:
        return result

    function_types = {
        "function_declaration",
        "generator_function_declaration",
        "method_definition",
        "arrow_function",
        "function",
    }

    def walk(node: Any, parent: Any = None):
        if node.type == "import_statement":
            statement = _node_text(content_bytes, node).strip()
            if statement:
                result["imports"].append(statement)

        if node.type == "class_declaration":
            name_node = node.child_by_field_name("name") or _find_child_by_type(node, "identifier")
            class_name = _node_text(content_bytes, name_node).strip() if name_node else "anonymous"
            start_line, end_line = _node_line_range(node)
            result["classes"].append(
                {
                    "name": class_name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "content": _slice_content(content, start_line, end_line),
                }
            )

        if node.type in function_types:
            fn_name = _js_function_name(node, parent, content_bytes)
            start_line, end_line = _node_line_range(node)
            calls: list[str] = []
            stack = [node]
            while stack:
                current = stack.pop()
                if current.type == "call_expression":
                    call_name = _js_call_name(content_bytes, current)
                    if call_name:
                        calls.append(call_name)
                stack.extend(current.children)

            result["functions"].append(
                {
                    "name": fn_name,
                    "start_line": start_line,
                    "end_line": end_line,
                    "calls": sorted(set(calls)),
                    "content": _slice_content(content, start_line, end_line),
                }
            )

        for child in node.children:
            walk(child, node)

    walk(tree.root_node)
    return result


def parse_file(file_path: str, content: str) -> dict[str, Any]:
    ext = Path(file_path).suffix.lower()
    if ext == ".py":
        return _parse_python(content)
    if ext in {".js", ".jsx", ".ts", ".tsx"}:
        return _parse_javascript(content)
    return _empty_result("unknown")
