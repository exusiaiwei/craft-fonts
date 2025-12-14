"""
Build Script for Craft-Fonts
Creates standalone executable using PyInstaller.
"""
import subprocess
import sys
from pathlib import Path


def build():
    """Build standalone executable."""
    project_root = Path(__file__).parent

    # PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", "craft-fonts",
        "--add-data", f"{project_root / 'config'};config",
        "--hidden-import", "questionary",
        "--hidden-import", "rich",
        "--hidden-import", "fontTools",
        "--hidden-import", "yaml",
        str(project_root / "src" / "main.py"),
    ]

    print("Building craft-fonts executable...")
    print(f"Command: {' '.join(cmd)}")

    result = subprocess.run(cmd, cwd=str(project_root))

    if result.returncode == 0:
        print("\n✓ Build successful!")
        print(f"  Output: {project_root / 'dist' / 'craft-fonts.exe'}")
    else:
        print("\n✗ Build failed!")
        sys.exit(1)


if __name__ == "__main__":
    build()
