"""Main page: toolbar (folder picker, scan/cancel), progress, tree view, actions (delete/move)."""
from pathlib import Path

import flet as ft

from src.application.export_csv_use_case import ExportCsvUseCase
from src.application.move_trash_use_case import MoveTrashUseCase
from src.application.scan_use_case import ScanUseCase
from src.domain.tree_node import TreeNode
from src.ui.tree_view import build_tree_view


def main_page(page: ft.Page) -> ft.Control:
    """Build the main page: folder picker, scan/cancel, progress, tree, selection actions."""
    selected_path = ft.Ref[ft.Text]()
    progress_bar = ft.Ref[ft.ProgressBar]()
    status_text = ft.Ref[ft.Text]()
    tree_container = ft.Ref[ft.Container]()
    action_bar = ft.Ref[ft.Row]()
    root_node: list[TreeNode | None] = [None]
    scan_use_case: list[ScanUseCase | None] = [None]
    selected_node: list[TreeNode | None] = [None]
    pending_move_node: list[TreeNode | None] = [None]
    sort_by: list[str] = ["size_desc"]  # FR-7: 정렬 옵션 (기본 크기 내림차순)

    def refresh_tree() -> None:
        root = root_node[0]
        view = build_tree_view(
            root,
            sort_by=sort_by[0],
            on_node_click=lambda n: _set_selected(n),
            on_expand=lambda n: _on_expand(n),
            on_delete=lambda n: _delete_node(n),
            on_move=lambda n: _move_node(n),
        )
        tree_container.current.content = view
        tree_container.current.update()

    def _set_selected(n: TreeNode) -> None:
        selected_node[0] = n
        if action_bar.current:
            action_bar.current.visible = True
            action_bar.current.update()
        page.update()

    def _on_expand(node: TreeNode) -> None:
        if not scan_use_case[0] or not node.is_dir or node.children_loaded:
            return

        def on_loaded() -> None:
            refresh_tree()
            page.update()

        scan_use_case[0].load_children(node, on_loaded)

    def _delete_node(node: TreeNode) -> None:
        try:
            MoveTrashUseCase.send_to_trash(node)
            if status_text.current:
                status_text.current.value = f"Moved to trash: {node.name}"
            if selected_node[0] == node:
                selected_node[0] = None
                if action_bar.current:
                    action_bar.current.visible = False
                    action_bar.current.update()
            refresh_tree()
        except Exception as ex:
            if status_text.current:
                status_text.current.value = str(ex)
        page.update()

    def _move_node(node: TreeNode) -> None:
        pending_move_node[0] = node
        page.run_task(pick_move_dest_async)

    async def pick_move_dest_async() -> None:
        path = await file_picker.get_directory_path()
        node = pending_move_node[0]
        pending_move_node[0] = None
        if path and node:
            try:
                MoveTrashUseCase.move(node, Path(path))
                if status_text.current:
                    status_text.current.value = f"Moved to: {path}"
                refresh_tree()
            except Exception as ex:
                if status_text.current:
                    status_text.current.value = str(ex)
        page.update()

    def set_tree(root: TreeNode | None) -> None:
        root_node[0] = root
        selected_node[0] = None
        refresh_tree()
        if action_bar.current:
            action_bar.current.visible = False
            action_bar.current.update()

    def on_progress(percent: int, message: str) -> None:
        if progress_bar.current:
            progress_bar.current.visible = True
            progress_bar.current.value = percent / 100.0 if percent >= 0 else None
        if status_text.current:
            status_text.current.value = message
        page.update()

    def on_finished(root: TreeNode | None, error: str | None) -> None:
        if progress_bar.current:
            progress_bar.current.visible = False
        if status_text.current:
            status_text.current.value = error if error else "Done."
        set_tree(root)
        page.update()

    def on_sizes_updated(_root: TreeNode) -> None:
        refresh_tree()
        page.update()

    scan_use_case[0] = ScanUseCase(
        on_progress=on_progress,
        on_finished=on_finished,
        on_sizes_updated=on_sizes_updated,
    )
    file_picker = ft.FilePicker()
    save_file_picker = ft.FilePicker()

    async def pick_folder(_: ft.ControlEvent) -> None:
        path = await file_picker.get_directory_path()
        if path:
            if selected_path.current:
                selected_path.current.value = path
                selected_path.current.update()
            if progress_bar.current:
                progress_bar.current.visible = True
                progress_bar.current.value = None
            if status_text.current:
                status_text.current.value = "Loading…"
            page.update()
            scan_use_case[0].start_one_level(Path(path))

    def on_save_csv_result(e) -> None:
        path = getattr(e, "path", None)
        if path is None and hasattr(e, "control") and e.control is not None:
            path = getattr(e.control, "result", None)
        if path and root_node[0]:
            try:
                ExportCsvUseCase.export(root_node[0], path)
                if status_text.current:
                    status_text.current.value = f"Exported to {path}"
            except Exception as ex:
                if status_text.current:
                    status_text.current.value = str(ex)
        page.update()

    save_file_picker.on_result = on_save_csv_result
    if hasattr(page, "services") and page.services is not None:
        page.services.append(file_picker)
        page.services.append(save_file_picker)

    def start_scan(_: ft.ControlEvent) -> None:
        path_val = selected_path.current.value if selected_path.current else ""
        if path_val:
            if progress_bar.current:
                progress_bar.current.visible = True
                progress_bar.current.value = None
            if status_text.current:
                status_text.current.value = "Loading…"
            page.update()
            scan_use_case[0].start_one_level(Path(path_val))
        else:
            page.run_task(pick_folder_async)

    async def pick_folder_async() -> None:
        path = await file_picker.get_directory_path()
        if path:
            if selected_path.current:
                selected_path.current.value = path
                selected_path.current.update()
            if progress_bar.current:
                progress_bar.current.visible = True
                progress_bar.current.value = None
            if status_text.current:
                status_text.current.value = "Loading…"
            page.update()
            scan_use_case[0].start_one_level(Path(path))
        page.update()

    def cancel_scan(_: ft.ControlEvent) -> None:
        if scan_use_case[0]:
            scan_use_case[0].cancel()

    def export_csv(_: ft.ControlEvent) -> None:
        if not root_node[0]:
            if status_text.current:
                status_text.current.value = "Scan a folder first, then export."
            page.update()
            return
        save_file_picker.save_file(dialog_title="Export CSV", file_name="tree-size-export.csv")

    def delete_selected(_: ft.ControlEvent) -> None:
        if selected_node[0]:
            _delete_node(selected_node[0])

    def move_selected(_: ft.ControlEvent) -> None:
        if selected_node[0]:
            _move_node(selected_node[0])

    path_display = ft.Container(
        content=ft.Text(
            ref=selected_path,
            value="",
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=1,
            size=13,
            color=ft.Colors.ON_SURFACE_VARIANT,
        ),
        expand=True,
        padding=ft.padding.symmetric(horizontal=12, vertical=8),
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=6,
    )
    def on_sort_change(e: ft.ControlEvent) -> None:
        if e.control.value:
            sort_by[0] = e.control.value
            refresh_tree()
            page.update()

    sort_dropdown = ft.Dropdown(
        width=160,
        value="size_desc",
        label="Sort by",
        options=[
            ft.dropdown.Option("size_desc", "Size (desc)"),
            ft.dropdown.Option("size_asc", "Size (asc)"),
            ft.dropdown.Option("name_asc", "Name (A–Z)"),
            ft.dropdown.Option("name_desc", "Name (Z–A)"),
        ],
        on_select=on_sort_change,
    )
    toolbar = ft.Row(
        [
            ft.ElevatedButton(
                "Open folder",
                icon=ft.Icons.FOLDER_OPEN,
                on_click=pick_folder,
            ),
            path_display,
            ft.ElevatedButton("Scan", icon=ft.Icons.PLAY_ARROW, on_click=start_scan),
            ft.OutlinedButton("Cancel", icon=ft.Icons.STOP, on_click=cancel_scan),
            sort_dropdown,
            ft.OutlinedButton("Export CSV", icon=ft.Icons.TABLE_CHART, on_click=export_csv),
        ],
        alignment=ft.MainAxisAlignment.START,
        wrap=False,
        spacing=10,
    )

    action_bar_row = ft.Row(
        ref=action_bar,
        visible=False,
        spacing=10,
        alignment=ft.MainAxisAlignment.START,
        controls=[
            ft.Text("Selected:", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.OutlinedButton(
                "Delete (to Trash)",
                icon=ft.Icons.DELETE_OUTLINE,
                on_click=delete_selected,
            ),
            ft.OutlinedButton(
                "Move to…",
                icon=ft.Icons.DRIVE_FILE_MOVE,
                on_click=move_selected,
            ),
        ],
    )

    progress_bar_control = ft.ProgressBar(
        ref=progress_bar,
        visible=False,
        width=float("inf"),
        bar_height=6,
    )
    status = ft.Text(
        ref=status_text,
        value="Select a folder and click Scan. Right-click items for Delete / Move.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    tree_holder = ft.Container(
        ref=tree_container,
        content=build_tree_view(None),
        expand=True,
        border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
        border_radius=8,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
    )

    return ft.Column(
        [
            ft.Text("Tree-Size", size=22, weight=ft.FontWeight.BOLD),
            toolbar,
            action_bar_row,
            progress_bar_control,
            status,
            ft.Divider(height=1),
            tree_holder,
        ],
        expand=True,
        scroll=ft.ScrollMode.HIDDEN,
    )
