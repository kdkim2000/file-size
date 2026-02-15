"""Scan use case: run DiskScanner in a background thread and report progress/results."""
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from src.domain.tree_node import TreeNode
from src.infrastructure.disk_scanner import DiskScanner, get_folder_size

# 기본 병렬 스캔 워커 수 (0=비활성). 전체 재귀 스캔 시에만 사용
_DEFAULT_SCAN_WORKERS = min(4, (os.cpu_count() or 2) + 1)
# 하위 폴더 전체 용량 계산 시 사용할 워커 수
_SIZE_FILL_WORKERS = min(6, (os.cpu_count() or 2) + 2)


def _fill_folder_sizes(
    node: TreeNode,
    cancel_check: Callable[[], bool],
    on_progress: Callable[[int, str], None] | None,
    workers: int,
    on_size_filled: Callable[[], None] | None = None,
) -> None:
    """node의 자식 중 폴더에 대해 전체 용량을 채우고, node.size_bytes를 합으로 갱신. 폴더 하나 채울 때마다 on_size_filled 호출."""
    dir_children = [c for c in node.children if c.is_dir]
    if not dir_children:
        node.size_bytes = sum(c.size_bytes for c in node.children)
        return
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(get_folder_size, c.path, cancel_check): c
            for c in dir_children
        }
        done = 0
        for fut in as_completed(futures):
            if cancel_check():
                raise InterruptedError("Scan cancelled")
            c = futures[fut]
            try:
                c.size_bytes = fut.result()
            except (OSError, PermissionError, InterruptedError):
                pass
            done += 1
            node.size_bytes = sum(c.size_bytes for c in node.children)
            if on_size_filled:
                on_size_filled()
            if on_progress and done % 2 == 0:
                on_progress(0, f"Calculating sizes… {done}/{len(dir_children)}")


class ScanUseCase:
    """Starts a scan in a worker thread and invokes callbacks on progress and completion."""

    def __init__(
        self,
        on_progress: Callable[[int, str], None],
        on_finished: Callable[[TreeNode | None, str | None], None],
        scan_workers: int = _DEFAULT_SCAN_WORKERS,
        on_sizes_updated: Callable[[TreeNode], None] | None = None,
    ):
        self.on_progress = on_progress
        self.on_finished = on_finished
        self.on_sizes_updated = on_sizes_updated
        self._cancel = False
        self._thread: threading.Thread | None = None
        self._scan_workers = max(0, scan_workers)

    def start(self, root_path: Path | str) -> None:
        """Full recursive scan (legacy). Prefer start_one_level for large roots like C:\\."""
        self._cancel = False
        root_path = Path(root_path)

        def run() -> None:
            try:
                scanner = DiskScanner(
                    on_progress=self.on_progress,
                    on_node=None,
                    cancel_check=lambda: self._cancel,
                    max_workers=self._scan_workers,
                )
                root = scanner.scan(root_path)
                self.on_finished(root, None)
            except InterruptedError:
                self.on_finished(None, "Cancelled")
            except Exception as e:
                self.on_finished(None, str(e))

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def start_one_level(self, root_path: Path | str) -> None:
        """Quick 1-Level: 1단계만 스캔 후 즉시 화면 표시, 폴더 용량은 백그라운드에서 점진적으로 채움."""
        self._cancel = False
        root_path = Path(root_path)

        def run() -> None:
            try:
                if self.on_progress:
                    self.on_progress(0, "Loading…")
                scanner = DiskScanner(
                    on_progress=self.on_progress,
                    on_node=None,
                    cancel_check=lambda: self._cancel,
                    max_workers=0,
                )
                root = scanner.scan_one_level(root_path)
                self.on_finished(root, None)
                _fill_folder_sizes(
                    root,
                    cancel_check=lambda: self._cancel,
                    on_progress=self.on_progress,
                    workers=_SIZE_FILL_WORKERS,
                    on_size_filled=(
                        (lambda: self.on_sizes_updated(root)) if self.on_sizes_updated else None
                    ),
                )
                if self.on_progress:
                    self.on_progress(100, "Done")
            except InterruptedError:
                self.on_finished(None, "Cancelled")
            except Exception as e:
                self.on_finished(None, str(e))

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def load_children(self, node: TreeNode, on_loaded: Callable[[], None]) -> None:
        """드릴다운: 해당 폴더의 1단계 자식 로드 후, 각 하위 폴더 전체 용량을 채운 뒤 on_loaded 호출."""
        if not node.is_dir or node.children_loaded:
            on_loaded()
            return

        def run() -> None:
            try:
                scanner = DiskScanner(
                    on_progress=None,
                    on_node=None,
                    cancel_check=lambda: self._cancel,
                    max_workers=0,
                )
                result = scanner.scan_one_level(node.path)
                node.children = result.children
                for c in node.children:
                    c.parent = node
                _fill_folder_sizes(
                    node,
                    cancel_check=lambda: self._cancel,
                    on_progress=None,
                    workers=_SIZE_FILL_WORKERS,
                )
                node.children_loaded = True
                on_loaded()
            except Exception:
                on_loaded()

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        """Request scan cancellation."""
        self._cancel = True
