"""Sort and filter tree nodes (by size, name)."""
from src.domain.tree_node import TreeNode


def sort_children(node: TreeNode, by: str = "size_desc") -> None:
    """
    Sort node.children in place.
    by: "size_desc" | "size_asc" | "name_asc" | "name_desc"
    """
    if by == "size_desc":
        node.children.sort(key=lambda c: c.size_bytes, reverse=True)
    elif by == "size_asc":
        node.children.sort(key=lambda c: c.size_bytes)
    elif by == "name_asc":
        node.children.sort(key=lambda c: c.name.lower())
    elif by == "name_desc":
        node.children.sort(key=lambda c: c.name.lower(), reverse=True)
    for child in node.children:
        if child.is_dir:
            sort_children(child, by)
