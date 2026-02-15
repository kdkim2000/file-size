"""Export tree to CSV (v1 scope: PRD 7.1)."""
import csv
from pathlib import Path

from src.domain.size_formatter import format_size
from src.domain.tree_node import TreeNode


class ExportCsvUseCase:
    """Export scan result tree to a CSV file."""

    @staticmethod
    def export(root: TreeNode | None, out_path: Path | str) -> None:
        """
        Write tree to CSV: path, name, size_bytes, size_human, type (dir|file).
        Flattens tree with depth-first order; each row is one node.
        """
        if root is None:
            raise ValueError("No tree to export")
        out = Path(out_path)
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["path", "name", "size_bytes", "size_human", "type"])
            for node in _iter_nodes_depth_first(root):
                writer.writerow([
                    str(node.path),
                    node.name,
                    node.size_bytes,
                    format_size(node.size_bytes),
                    "dir" if node.is_dir else "file",
                ])


def _iter_nodes_depth_first(node: TreeNode):
    """Yield node and all descendants in depth-first order."""
    yield node
    for child in node.children:
        yield from _iter_nodes_depth_first(child)
