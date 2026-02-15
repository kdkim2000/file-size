"""Tree-Size application entry point."""
import sys
from pathlib import Path

# Ensure project root is on path (run from src/ as 'python main.py' or from root as 'python -m src.main')
_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

import flet as ft

from src.ui.main_page import main_page


def main(page: ft.Page) -> None:
    page.title = "Tree-Size"
    page.window.min_width = 800
    page.window.min_height = 600
    page.window.width = 1000
    page.window.height = 700
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 12
    # 트리 영역만 스크롤되도록 페이지 스크롤 비활성화
    page.scroll = ft.ScrollMode.HIDDEN
    page.add(main_page(page))


if __name__ == "__main__":
    ft.run(main)
