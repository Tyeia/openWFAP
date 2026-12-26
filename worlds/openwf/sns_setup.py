"""
Opening an .apopenwf patch file in the Archipelago Launcher sets up SpaceNinjaServer for your slot:

1. asks where SpaceNinjaServer is (and remembers it in host.yaml as `openwf_options: sns_path`),
2. puts the patch's settings into its config.json (creating it, or merging into yours),
3. copies the patch into the server folder, so the server finds it,
4. asks for the room's address if config.json does not have one yet,
5. installs the server's dependencies the first time, and starts it.

Needs Node.js and npm. See docs/setup_en.md.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

import Utils

from . import display_items, server_config
from .patch import OpenWFPatch

logger = logging.getLogger("OpenWF")

PATCH_COPY_NAME = "archipelago.apopenwf"
SEED_RECORD_NAME = "archipelago-seed.json"  # shared with SpaceNinjaServer (patchFile.ts)
RAW_NODE_VERSION = (22, 6)  # from this version on, SpaceNinjaServer runs its TypeScript directly (npm run raw)

PREREQUISITES = (
    "- Node.js (22.6 or newer is simplest; older versions also work but build the server first) and npm\n"
    "- An internet connection the first time: npm downloads the server's dependencies, and the server downloads its\n"
    "  embedded MongoDB when it first starts\n"
    "- No separate MongoDB install, unless your config.json sets `database` to a connection string"
)


def read_patch_files(patch_path: str | Path) -> dict[str, str]:
    patch = OpenWFPatch()
    patch.read(str(patch_path))
    missing = {"config.json", "slot.json"} - set(patch.files)
    if missing:
        raise ValueError(f"{patch_path} is missing {', '.join(sorted(missing))}; is it an OpenWF patch?")
    return patch.files


def looks_like_sns(folder: Path) -> bool:
    return (
        (folder / "package.json").is_file()
        and (folder / "config-vanilla.json").is_file()
        and (folder / "src" / "index.ts").is_file()
    )


def apply_patch_config(files: dict[str, str], config_path: Path) -> str:
    """
    Makes config.json match the patch. For a new seed or slot (or when none is recorded) the whole file is replaced
    ("created" or "replaced") and the server is told to wipe its database. For the same seed, only the settings the
    YAML asked for are applied, keeping the room address and password ("updated" or "unchanged").
    """
    slot = json.loads(files["slot.json"])
    record_path = config_path.with_name(SEED_RECORD_NAME)
    record = json.loads(record_path.read_text(encoding="utf-8")) if record_path.exists() else {}
    new_seed = (record.get("seedName"), record.get("slotName")) != (slot["seed_name"], slot["slot_name"])
    exists = config_path.exists()
    if new_seed or not exists:
        if exists:
            shutil.copyfile(config_path, config_path.with_name(config_path.name + ".bak"))
        config_path.write_text(json.dumps(json.loads(files["config.json"]), indent=4) + "\n", encoding="utf-8")
        if new_seed:
            new_record = {"seedName": slot["seed_name"], "slotName": slot["slot_name"], "wipeDatabase": True}
            if "seedName" in record:
                new_record["previousSeedName"] = record["seedName"]
            record_path.write_text(json.dumps(new_record, indent=2) + "\n", encoding="utf-8")
        return "replaced" if exists else "created"
    current = json.loads(config_path.read_text(encoding="utf-8"))
    wanted = server_config.deep_merge(current, slot["slot_data"].get("server_config_overrides", {}))
    archipelago = dict(wanted.get("archipelago") or {})
    archipelago.update({"enabled": True, "slotName": slot["slot_name"]})
    wanted["archipelago"] = archipelago
    if wanted == current:
        return "unchanged"
    backup = config_path.with_name(config_path.name + ".bak")
    if not backup.exists():
        shutil.copyfile(config_path, backup)
    config_path.write_text(json.dumps(wanted, indent=4) + "\n", encoding="utf-8")
    return "updated"


def room_address(config_path: Path) -> str:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    return str((config.get("archipelago") or {}).get("server") or "")


def set_room(config_path: Path, server: str, password: str | None = None) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config.setdefault("archipelago", {})["server"] = server
    if password is not None:
        config["archipelago"]["password"] = password
    config_path.write_text(json.dumps(config, indent=4) + "\n", encoding="utf-8")


def parse_node_version(output: str) -> tuple[int, int] | None:
    match = re.search(r"v?(\d+)\.(\d+)", output)
    return (int(match.group(1)), int(match.group(2))) if match else None


def installed_node_version() -> tuple[int, int] | None:
    node = shutil.which("node")
    if node is None:
        return None
    try:
        output = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_node_version(output)


def plan_commands(folder: Path, node_version: tuple[int, int], patch_path: Path) -> tuple[list[list[str]], list[str]]:
    """The commands that get the server ready (setup) and the one that runs it, like SNS's own update script."""
    raw = node_version >= RAW_NODE_VERSION
    setup: list[list[str]] = []
    if not (folder / "node_modules").is_dir():
        setup.append(["npm", "install", "--omit=dev", *(["--omit=optional"] if raw else []), "--no-audit"])
    if not raw and not (folder / "build" / "src" / "index.js").is_file():
        setup.append(["npm", "run", "build"])
    if raw:
        run = ["node", "--experimental-strip-types", "src/index.ts"]
    else:
        run = ["node", "--enable-source-maps", "build/src/index.js"]
    return setup, [*run, "--archipelagoPatch", str(patch_path)]


# ---------------------------------------------------------------------------------------------------------------------
# Talking to the user and the system. Kept in small functions so that tests can replace them.


def choose_file() -> str | None:
    return Utils.open_filename("Select your OpenWF patch file", (("OpenWF patch", (".apopenwf",)),))


def choose_folder(suggest: str) -> str | None:
    return Utils.open_directory("Select your SpaceNinjaServer folder", suggest)


def ask_text(title: str, prompt: str) -> str | None:
    try:
        import tkinter
        from tkinter import simpledialog

        root = tkinter.Tk()
        root.withdraw()
        try:
            return simpledialog.askstring(title, prompt, parent=root)
        finally:
            root.destroy()
    except Exception:  # no display, or no tkinter: the caller explains how to set it by hand
        return None


def show(title: str, text: str, error: bool = False) -> None:
    Utils.messagebox(title, text, error)


def remembered_sns_path() -> str:
    from settings import get_settings

    from .world_settings import configured_sns_path

    return configured_sns_path(get_settings().openwf_options.sns_path) or ""


def remember_sns_path(folder: Path) -> None:
    from settings import get_settings

    from .world_settings import OpenWFSettings

    settings = get_settings()
    settings.openwf_options.sns_path = OpenWFSettings.SNSPath(str(folder))
    settings.save()


def looks_like_warframe(folder: Path) -> bool:
    return (folder / "Warframe.x64.exe").is_file() or (folder / "OpenWF").is_dir()


def find_warframe_folder() -> Path | None:
    from settings import get_settings

    from .world_settings import OpenWFSettings, configured_sns_path

    settings = get_settings()
    remembered = configured_sns_path(settings.openwf_options.warframe_path) or ""
    if remembered and looks_like_warframe(Path(remembered)):
        return Path(remembered)
    chosen = Utils.open_directory("Select your Warframe folder (with Warframe.x64.exe)", remembered)
    if not chosen or not looks_like_warframe(Path(chosen)):
        return None
    settings.openwf_options.warframe_path = OpenWFSettings.WarframePath(chosen)
    settings.save()
    return Path(chosen)


def install_display_items(files: dict[str, str]) -> str:
    """Writes this slot's item definitions where the Bootstrapper reads them. Returns a note for the player."""
    encoded = files.get(display_items.PATCH_ENTRY)
    if encoded is None:
        return "This patch has no item display definitions."
    folder = find_warframe_folder()
    if folder is None:
        return "Item display was not installed: no Warframe folder chosen. Open the patch again to pick it."
    target = folder / "OpenWF" / "Metadata Patches" / display_items.INSTALLED_NAME
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(display_items.decode(encoded), encoding="utf-8")
    return "Item display installed. Restart Warframe if it is running."


def run_command(command: list[str], folder: Path) -> bool:
    executable = shutil.which(command[0])
    if executable is None:
        return False
    logger.info(f"Running: {' '.join(command)}")
    return subprocess.run([executable, *command[1:]], cwd=folder).returncode == 0


def start_server(command: list[str], folder: Path) -> Path | None:
    """Starts the server in its own console window (Windows) or in the background with a log file. Returns the log."""
    executable = shutil.which(command[0])
    assert executable is not None
    full = [executable, *command[1:]]
    if sys.platform == "win32":
        subprocess.Popen(full, cwd=folder, creationflags=subprocess.CREATE_NEW_CONSOLE)  # type: ignore[attr-defined]
        return None
    log_path = folder / "openwf-server.log"
    with open(log_path, "ab") as log:
        subprocess.Popen(full, cwd=folder, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    return log_path


# ---------------------------------------------------------------------------------------------------------------------


def find_sns_folder() -> Path | None:
    """The remembered folder if it still is a SpaceNinjaServer, otherwise one the user picks."""
    remembered = remembered_sns_path()
    if remembered and looks_like_sns(Path(remembered)):
        return Path(remembered)
    suggest = remembered
    for _ in range(3):
        chosen = choose_folder(suggest)
        if not chosen:
            return None
        if looks_like_sns(Path(chosen)):
            remember_sns_path(Path(chosen))
            return Path(chosen)
        show("OpenWF", f"{chosen} does not look like a SpaceNinjaServer folder (no package.json, "
                       "config-vanilla.json and src/index.ts). Please pick the folder you cloned.", True)
        suggest = chosen
    return None


def main(*args: str) -> None:
    patch_arg = args[0] if args and args[0].endswith(".apopenwf") else choose_file()
    if not patch_arg:
        return
    patch_path = Path(patch_arg).resolve()
    try:
        files = read_patch_files(patch_path)
    except Exception as e:
        show("OpenWF", f"Could not read the patch file:\n{e}", True)
        return
    slot = json.loads(files["slot.json"])

    folder = find_sns_folder()
    if folder is None:
        show("OpenWF", "No SpaceNinjaServer folder was chosen. Open the patch again and pick it.", True)
        return

    # The patch goes into the server folder under one name, so the server (which uses the only .apopenwf file there)
    # always finds the current one.
    copied = folder / PATCH_COPY_NAME
    shutil.copyfile(patch_path, copied)
    config_path = folder / "config.json"
    result = apply_patch_config(files, config_path)
    notes = [f"Slot {slot['slot_name']}: config.json {result} in {folder}."]
    if result == "replaced":
        notes.append("New seed: the server wipes its database (after saving a copy in db-backups) when it next starts. "
                     "Close any server that is still running.")

    if not room_address(config_path):
        address = ask_text("OpenWF", "Address of the Archipelago room (for example archipelago.gg:38281):")
        if address and address.strip():
            password = ask_text("OpenWF", "Room password (leave empty if there is none):")
            set_room(config_path, address.strip(), password or "")
            notes.append(f"Room address set to {address.strip()}.")
        else:
            notes.append(
                'Set "archipelago": {"server": ...} in config.json to the room\'s address, then open the patch again.'
            )
            show("OpenWF", "\n".join(notes), False)
            return

    notes.insert(1, install_display_items(files))

    node_version = installed_node_version()
    if node_version is None or shutil.which("npm") is None:
        notes.append("The server was not started because Node.js and npm were not found. You need:\n" + PREREQUISITES)
        show("OpenWF", "\n".join(notes), True)
        return

    setup, run = plan_commands(folder, node_version, copied)
    if setup:
        wait = "Setting up SpaceNinjaServer for the first time. This can take a few minutes."
        show("OpenWF", "\n".join([*notes, "", wait]))
    for command in setup:
        if not run_command(command, folder):
            notes.append(f"`{' '.join(command)}` failed. Run it yourself in {folder} to see why.")
            show("OpenWF", "\n".join(notes), True)
            return

    log_path = start_server(run, folder)
    notes.append("SpaceNinjaServer was started." + (f" Its log is {log_path}." if log_path else ""))
    show("OpenWF", "\n".join(notes), False)
