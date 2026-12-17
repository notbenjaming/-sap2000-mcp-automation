"""冒烟测试：mcp_server.py 文档声明的工具数必须与实际注册数一致。

背景：docstring 曾写"工具集（8 个）"，而源码实际注册 12 个 —— 文档漂移没有任何机制能发现，
只能靠人眼。本用例把"声明"与"实际"绑在一起：新增或删除工具却忘了改文档时，CI 立刻失败。

不需要 SAP2000 在运行，也不发起任何 COM 连接；但会 import mcp_server，
因此运行环境仍需装齐 requirements.txt（pywin32 等）。
"""

import ast
import re
from pathlib import Path

SRC = Path(__file__).parent / "mcp_server.py"
_DECL_RE = re.compile(r"工具集\s*[（(]\s*(\d+)\s*个")


def _parse_tree() -> ast.Module:
    return ast.parse(SRC.read_text(encoding="utf-8"))


def _declared_count() -> int:
    """从模块 docstring 的『工具集（N 个）』中解析声明的数量。"""
    doc = ast.get_docstring(_parse_tree()) or ""
    m = _DECL_RE.search(doc)
    assert m, (
        "mcp_server.py 的模块 docstring 里找不到『工具集（N 个）』声明 —— "
        "新增或删除 MCP 工具时必须同步更新该声明"
    )
    return int(m.group(1))


def _is_mcp_tool_decorator(dec: ast.expr) -> bool:
    """判断装饰器是否为 @mcp.tool()（只认 mcp.tool，避免 foo.mcp.tool 之类被误计）。"""
    if isinstance(dec, ast.Call):
        dec = dec.func
    if not isinstance(dec, ast.Attribute) or dec.attr != "tool":
        return False
    return isinstance(dec.value, ast.Name) and dec.value.id == "mcp"


def _registered_count() -> int:
    """统计源码里用 @mcp.tool() 注册的工具函数数量。"""
    n = 0
    for node in ast.walk(_parse_tree()):
        if not isinstance(node, ast.FunctionDef):
            continue
        for dec in node.decorator_list:
            if _is_mcp_tool_decorator(dec):
                n += 1
    return n


def test_declared_tool_count_matches_source():
    """源码层：docstring 声明数 == 带 @mcp.tool 装饰器的函数数。"""
    declared = _declared_count()
    registered = _registered_count()
    assert declared == registered, (
        f"mcp_server.py 文档声明 {declared} 个工具，源码实际注册 {registered} 个 —— 两者必须一致"
    )


def test_declared_tool_count_matches_runtime():
    """运行期：docstring 声明数 == FastMCP 实例真正暴露的工具数。"""
    import asyncio

    from mcp_server import mcp

    registered = len(asyncio.run(mcp.list_tools()))
    declared = _declared_count()
    assert declared == registered, (
        f"mcp_server.py 文档声明 {declared} 个工具，FastMCP 运行期实际暴露 {registered} 个 —— 两者必须一致"
    )
