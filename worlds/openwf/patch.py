"""
The .apopenwf patch file: what the SpaceNinjaServer needs to play one OpenWF slot, like a ROM patch for an emulator.

It is a zip (an Archipelago player container) with these files besides archipelago.json:

    config.json     the server config for this slot (vanilla base + the YAML's server settings + the archipelago block)
    slot.json       identifies the slot and the seed, and holds the slot data (the options, the goal, ...)
    items.json      item id -> {"name", "grant"} for every item this slot can receive. `grant` says what to do with it
    locations.json  location id -> {"name", "trigger", "item"} for every location in this slot. `trigger` says which
                    game event completes it, and `item` says what is in it (for showing "Archipelago: <item> for
                    <player>" without asking the Archipelago server)
"""
from __future__ import annotations

import zipfile
from typing import Any

from worlds.Files import APPatch

PATCH_FORMAT_VERSION = 1


class OpenWFPatch(APPatch):
    game = "OpenWF"
    patch_file_ending = ".apopenwf"

    def __init__(self, *args: Any, files: dict[str, str] | None = None, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.files: dict[str, str] = files or {}

    def get_manifest(self) -> dict[str, Any]:
        manifest = super().get_manifest()
        manifest["openwf_patch_format"] = PATCH_FORMAT_VERSION
        return manifest

    def write_contents(self, opened_zipfile: zipfile.ZipFile) -> None:
        super().write_contents(opened_zipfile)
        for name, text in self.files.items():
            opened_zipfile.writestr(name, text)

    def read_contents(self, opened_zipfile: zipfile.ZipFile) -> dict[str, Any]:
        manifest = super().read_contents(opened_zipfile)
        self.files = {
            name: opened_zipfile.read(name).decode("utf-8")
            for name in opened_zipfile.namelist()
            if name != self.manifest_path
        }
        return manifest
