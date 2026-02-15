"""File operations: move, copy, send to trash (OS-specific)."""
import shutil
from pathlib import Path
from typing import Callable

from src.domain.tree_node import TreeNode


class FileOperations:
    """Move, copy, and send files/folders to trash."""

    @staticmethod
    def move(node: TreeNode, dest_dir: Path | str) -> None:
        """Move the file or directory to dest_dir."""
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / node.name
        shutil.move(str(node.path), str(dest))

    @staticmethod
    def copy(node: TreeNode, dest_dir: Path | str) -> None:
        """Copy the file or directory to dest_dir."""
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / node.name
        if node.is_dir:
            shutil.copytree(node.path, dest)
        else:
            shutil.copy2(node.path, dest)

    @staticmethod
    def send_to_trash(node: TreeNode) -> None:
        """Send file or directory to OS trash (recoverable)."""
        try:
            from send2trash import send2trash
            send2trash(str(node.path))
        except ImportError:
            raise RuntimeError("send2trash is required for trash. Install: pip install send2trash") from None
