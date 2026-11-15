from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

OUTPUT_FILE = PROJECT_ROOT / "docs" / "project_structure.txt"

EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
    "build",
    "dist",
}

EXCLUDE_SUFFIXES = {
    ".pyc",
    ".pyo",
}

def project_tree(
    root="..",
    max_depth=4,
):
    root = Path(root).resolve()

    lines = [f"{root.name}/"]

    def walk(path, prefix="", depth=0):
        if depth >= max_depth:
            return

        items = sorted(
            [
                p for p in path.iterdir()
                if p.name not in EXCLUDE_DIRS
                and p.suffix not in EXCLUDE_SUFFIXES
            ],
            key=lambda p: (p.is_file(), p.name.lower())
        )

        for i, item in enumerate(items):
            last = i == len(items) - 1

            branch = "└── " if last else "├── "
            lines.append(f"{prefix}{branch}{item.name}")

            if item.is_dir():
                extension = "    " if last else "│   "
                walk(
                    item,
                    prefix + extension,
                    depth + 1,
                )

    walk(root)

    return "\n".join(lines)


if __name__ == "__main__":
    tree = project_tree(PROJECT_ROOT)

    OUTPUT_FILE.parent.mkdir(exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(tree)

    print(f"Saved to: {OUTPUT_FILE}")