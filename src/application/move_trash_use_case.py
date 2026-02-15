"""Move or send to trash use case."""
from pathlib import Path

from src.domain.tree_node import TreeNode
from src.infrastructure.file_operations import FileOperations


class MoveTrashUseCase:
    """Execute move or send-to-trash for selected nodes."""

    @staticmethod
    def move(node: TreeNode, dest_dir: Path | str) -> None:
        FileOperations.move(node, dest_dir)

    @staticmethod
    def send_to_trash(node: TreeNode) -> None:
        FileOperations.send_to_trash(node)
