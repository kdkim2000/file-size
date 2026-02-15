"""Recursive disk scan with os.scandir and size aggregation. Optimized for speed."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from src.domain.tree_node import TreeNode

# 진행 콜백 호출 간격 (UI 부하 감소)
_PROGRESS_INTERVAL = 300


def _safe_entry_size(entry: os.DirEntry) -> int:
    """파일 크기 조회. Windows에서는 DirEntry.stat()가 열거 시 이미 수집한 정보를 씀(추가 syscall 없음)."""
    try:
        return entry.stat(follow_symlinks=False).st_size
    except (OSError, PermissionError):
        return 0


class DiskScanner:
    """Scans a directory tree and builds TreeNode hierarchy with progress/cancel support."""

    def __init__(
        self,
        on_progress: Callable[[int, str], None] | None = None,
        on_node: Callable[[TreeNode], None] | None = None,
        cancel_check: Callable[[], bool] | None = None,
        max_workers: int = 0,
    ):
        self.on_progress = on_progress
        self.on_node = on_node
        self.cancel_check = cancel_check
        self._nodes_done = 0
        self._max_workers = max(0, max_workers)

    def scan(self, root_path: Path | str) -> TreeNode:
        """Build tree starting at root_path. Call on_progress and on_node during scan."""
        root_path = Path(root_path).resolve()
        if not root_path.is_dir():
            raise NotADirectoryError(str(root_path))
        self._nodes_done = 0
        if self._max_workers > 0:
            with ThreadPoolExecutor(max_workers=self._max_workers) as executor:
                root = self._scan_dir(root_path, None, executor)
        else:
            root = self._scan_dir(root_path, None, None)
        if self.on_progress:
            self.on_progress(100, "Done")
        return root

    def _scan_dir(
        self,
        path: Path,
        parent: TreeNode | None,
        executor: ThreadPoolExecutor | None,
    ) -> TreeNode:
        if self.cancel_check and self.cancel_check():
            raise InterruptedError("Scan cancelled")
        children: list[TreeNode] = []
        use_parallel = executor is not None and self._max_workers > 0
        dir_futures: list[object] = []
        try:
            entries = list(os.scandir(path)) if use_parallel else os.scandir(path)
        except (OSError, PermissionError):
            entries = [] if use_parallel else iter([])
        for entry in entries:
            if self.cancel_check and self.cancel_check():
                raise InterruptedError("Scan cancelled")
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
                if is_dir:
                    p = Path(entry.path)
                    if use_parallel:
                        dir_futures.append(executor.submit(self._scan_dir, p, None, executor))
                    else:
                        child = self._scan_dir(p, None, executor)
                        child.parent = parent
                        children.append(child)
                else:
                    size = _safe_entry_size(entry)
                    p = Path(entry.path)
                    child = TreeNode(p, p.name, size, False, [], None)
                    child.parent = parent
                    children.append(child)
                    if self.on_node:
                        self.on_node(child)
                self._nodes_done += 1
                if self.on_progress and self._nodes_done % _PROGRESS_INTERVAL == 0:
                    self.on_progress(0, f"{self._nodes_done} items...")
            except (OSError, PermissionError):
                pass
            except InterruptedError:
                raise
        for fut in dir_futures:
            child = None
            while True:
                if self.cancel_check and self.cancel_check():
                    raise InterruptedError("Scan cancelled")
                try:
                    child = fut.result(timeout=0.25)
                    break
                except TimeoutError:
                    continue
                except InterruptedError:
                    raise
                except (OSError, PermissionError):
                    break
            if child is not None:
                child.parent = parent
                children.append(child)
        total_size = sum(c.size_bytes for c in children)
        node = TreeNode(path, path.name, total_size, True, children, parent, children_loaded=True)
        for c in children:
            c.parent = node
        if self.on_node:
            self.on_node(node)
        return node

    def scan_one_level(self, path: Path | str) -> TreeNode:
        """Scan only immediate children (one level). For drill-down: fast first view."""
        path = Path(path).resolve()
        if not path.is_dir():
            raise NotADirectoryError(str(path))
        children: list[TreeNode] = []
        try:
            for entry in os.scandir(path):
                if self.cancel_check and self.cancel_check():
                    raise InterruptedError("Scan cancelled")
                try:
                    p = Path(entry.path)
                    is_dir = entry.is_dir(follow_symlinks=False)
                    if is_dir:
                        child = TreeNode(p, p.name, 0, True, [], None, children_loaded=False)
                    else:
                        size = _safe_entry_size(entry)
                        child = TreeNode(p, p.name, size, False, [], None)
                    child.parent = None
                    children.append(child)
                except (OSError, PermissionError):
                    pass
        except (OSError, PermissionError):
            pass
        total_size = sum(c.size_bytes for c in children)
        node = TreeNode(path, path.name, total_size, True, children, None, children_loaded=True)
        for c in children:
            c.parent = node
        return node


def get_folder_size(path: Path | str, cancel_check: Callable[[], bool] | None = None) -> int:
    """Sum size of a folder using an explicit stack (no recursion) to avoid Python recursion limit."""
    path = Path(path).resolve()
    if not path.is_dir():
        return 0
    total = 0
    stack: list[Path] = [path]
    try:
        while stack:
            if cancel_check and cancel_check():
                raise InterruptedError("Scan cancelled")
            current = stack.pop()
            try:
                for entry in os.scandir(current):
                    if cancel_check and cancel_check():
                        raise InterruptedError("Scan cancelled")
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        else:
                            total += _safe_entry_size(entry)
                    except (OSError, PermissionError):
                        pass
            except (OSError, PermissionError):
                pass
    except InterruptedError:
        raise
    return total
