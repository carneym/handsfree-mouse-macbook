"""Install the Head Mouse GNOME extension and application launcher for this user."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def exec_argument(value):
    # Escape for Desktop Entry Exec quoting, then for Desktop Entry string values.
    quoted = "".join("\\" + char if char in '\\"$`' else char for char in str(value))
    return '"' + quoted.replace("\\", "\\\\").replace("%", "%%") + '"'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, help="Use an existing Head Mouse launcher")
    args = parser.parse_args()
    desktop = Path(__file__).resolve().parent
    if args.launcher:
        launcher = args.launcher.resolve()
        if not launcher.is_file() or not os.access(launcher, os.X_OK):
            parser.error("--launcher must point to an executable file")
        command = [launcher]
    else:
        command = [sys.executable, desktop / "head_mouse.py"]
    command_line = " ".join(exec_argument(part) for part in command) + " --show-setup"

    with tempfile.TemporaryDirectory() as output:
        subprocess.run(["gnome-extensions", "pack", "--extra-source=menu.js", "--out-dir", output,
                        desktop / "gnome-extension"], check=True)
        bundle = Path(output) / "head-mouse-badge@carneym.github.shell-extension.zip"
        subprocess.run(["gnome-extensions", "install", "--force", bundle], check=True)

    apps = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share")) / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    (apps / "head-mouse.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Head Mouse\n"
        "Icon=input-mouse\nCategories=Accessibility;Utility;\n"
        f"Exec={command_line}\nTerminal=false\n", encoding="utf-8")
    print("Head Mouse was installed. Sign out and back in to load the updated extension.")


if __name__ == "__main__":
    main()
