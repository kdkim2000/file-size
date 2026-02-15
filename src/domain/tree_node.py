"""Domain model: tree node for a file or directory."""
from pathlib import Path
from typing import Optional


class TreeNode:
    """Represents a file or directory in the scan tree."""

    __slots__ = (
        "path",
        "name",
        "size_bytes",
        "is_dir",
        "children",
        "parent",
        "children_loaded",
        "is_expanded",
    )

    def __init__(
        self,
        path: Path | str,
        name: str,
        size_bytes: int,
        is_dir: bool,
        children: Optional[list["TreeNode"]] = None,
        parent: Optional["TreeNode"] = None,
        children_loaded: bool = False,
        is_expanded: bool = False,
    ):
        self.path = Path(path) if isinstance(path, str) else path
        self.name = name
        self.size_bytes = size_bytes
        self.is_dir = is_dir
        self.children = children if children is not None else []
        self.parent = parent
        self.children_loaded = children_loaded
        self.is_expanded = is_expanded

    def __repr__(self) -> str:
        kind = "dir" if self.is_dir else "file"
        return f"TreeNode({self.name!r}, {self.size_bytes}, {kind})"
