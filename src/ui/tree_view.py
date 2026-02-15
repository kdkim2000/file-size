"""Build Flet tree (ExpansionTile) from TreeNode. Drill-down and context menu support."""
from typing import Callable

import flet as ft

from src.domain.size_formatter import format_size
from src.domain.tree_node import TreeNode


def _size_text(node: TreeNode) -> str:
    if node.is_dir and not node.children_loaded and node.size_bytes == 0:
        return "…"
    return format_size(node.size_bytes)


# 들여쓰기: 레벨당 픽셀 (폴더/파일 행 왼쪽 여백)
TREE_INDENT_PX = 20
# 레벨별 배경색 (약한 대비로 깊이 구분, None이면 투명)
def _level_bgcolor(level: int) -> str | None:
    if level <= 0:
        return None
    # 매우 연한 회색 톤으로 깊이만 구분 (레벨 1,2,3...)
    shades = [
        None,
        "#f5f5f5",  # 1
        "#eeeeee",  # 2
        "#e8e8e8",  # 3
        "#e0e0e0",  # 4+
    ]
    idx = min(level, len(shades) - 1)
    return shades[idx] if idx > 0 else None


def build_tree_control(
    node: TreeNode,
    sort_by: str = "size_desc",
    on_node_click: Callable[[TreeNode], None] | None = None,
    on_expand: Callable[[TreeNode], None] | None = None,
    on_delete: Callable[[TreeNode], None] | None = None,
    on_move: Callable[[TreeNode], None] | None = None,
    level: int = 0,
) -> ft.Control:
    """Build one Flet control (ExpansionTile or ListTile) for the given node. level=depth for indent."""
    from src.application.sort_filter import sort_children

    size_str = _size_text(node)
    indent = level * TREE_INDENT_PX
    bg = _level_bgcolor(level)

    def wrap(ctrl: ft.Control) -> ft.Control:
        return ft.Container(
            content=ctrl,
            padding=ft.padding.only(left=indent),
            bgcolor=bg,
            border_radius=4,
        )

    if node.is_dir:
        sort_children(node, sort_by)
        children_controls = [
            build_tree_control(c, sort_by, on_node_click, on_expand, on_delete, on_move, level + 1)
            for c in node.children
        ]
        tile = ft.ExpansionTile(
            title=ft.Row(
                [
                    ft.Icon(ft.Icons.FOLDER, color=ft.Colors.AMBER),
                    ft.Text(node.name, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                    ft.Text(size_str, color=ft.Colors.GREY_600),
                ],
                tight=True,
            ),
            controls=children_controls,
            expanded=node.is_expanded,
            on_change=lambda e, n=node: _on_tile_change(e, n, on_expand),
            data=node,
        )
        if on_delete is not None or on_move is not None:
            menu_items = _context_menu_items(node, on_delete, on_move)
            out = ft.ContextMenu(
                content=tile,
                secondary_items=menu_items,
                secondary_trigger=ft.ContextMenuTrigger.DOWN,
            )
        else:
            out = tile
        return wrap(out)
    else:
        list_tile = ft.ListTile(
            leading=ft.Icon(ft.Icons.INSERT_DRIVE_FILE, color=ft.Colors.BLUE_400),
            title=ft.Text(node.name, overflow=ft.TextOverflow.ELLIPSIS),
            subtitle=ft.Text(size_str),
            on_click=lambda e, n=node: on_node_click(n) if on_node_click else None,
            data=node,
        )
        if on_delete is not None or on_move is not None:
            menu_items = _context_menu_items(node, on_delete, on_move)
            out = ft.ContextMenu(
                content=list_tile,
                secondary_items=menu_items,
                secondary_trigger=ft.ContextMenuTrigger.DOWN,
            )
        else:
            out = list_tile
        return wrap(out)


def _on_tile_change(
    e: ft.ControlEvent,
    node: TreeNode,
    on_expand: Callable[[TreeNode], None] | None,
) -> None:
    expanded = getattr(e.control, "expanded", None)
    if expanded is None and hasattr(e, "data"):
        expanded = e.data in (True, "true", "True")
    node.is_expanded = bool(expanded)
    if node.is_expanded and on_expand and node.is_dir and not node.children_loaded:
        on_expand(node)


def _context_menu_items(
    node: TreeNode,
    on_delete: Callable[[TreeNode], None] | None,
    on_move: Callable[[TreeNode], None] | None,
) -> list[ft.PopupMenuItem]:
    items: list[ft.PopupMenuItem] = []
    if on_delete:
        items.append(
            ft.PopupMenuItem(
                content="Delete (to Trash)",
                icon=ft.Icons.DELETE_OUTLINE,
                on_click=lambda e, n=node: on_delete(n),
            )
        )
    if on_move:
        items.append(
            ft.PopupMenuItem(
                content="Move to…",
                icon=ft.Icons.DRIVE_FILE_MOVE,
                on_click=lambda e, n=node: on_move(n),
            )
        )
    return items


def build_tree_view(
    root: TreeNode | None,
    sort_by: str = "size_desc",
    on_node_click: Callable[[TreeNode], None] | None = None,
    on_expand: Callable[[TreeNode], None] | None = None,
    on_delete: Callable[[TreeNode], None] | None = None,
    on_move: Callable[[TreeNode], None] | None = None,
) -> ft.Control:
    """Build the full tree view. If root is None, return empty message."""
    if root is None:
        return ft.Column(
            [
                ft.Text("Select a folder and click Scan.", color=ft.Colors.GREY_600, size=14),
            ],
            expand=True,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    control = build_tree_control(
        root, sort_by, on_node_click, on_expand, on_delete, on_move
    )
    return ft.ListView(
        [control],
        expand=True,
        padding=12,
        spacing=2,
        scroll=ft.ScrollMode.AUTO,
    )
