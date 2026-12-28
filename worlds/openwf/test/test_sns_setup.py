import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from Fill import distribute_items_restrictive
from test.general import setup_multiworld

from .. import sns_setup
from ..world import OpenWFWorld


def make_patch(folder: Path, options: dict[str, Any] | None = None) -> Path:
    multiworld = setup_multiworld(OpenWFWorld, options=options or {"skip_tutorial": True})
    distribute_items_restrictive(multiworld)
    multiworld.seed_name = "99999"
    multiworld.worlds[1].generate_output(str(folder))
    return next(folder.glob("*.apopenwf"))


def make_sns_folder(folder: Path) -> Path:
    (folder / "src").mkdir(parents=True)
    (folder / "package.json").write_text("{}")
    (folder / "config-vanilla.json").write_text("{}")
    (folder / "src" / "index.ts").write_text("")
    return folder


class TestHelpers(unittest.TestCase):
    def test_looks_like_sns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(sns_setup.looks_like_sns(Path(tmp)))
            make_sns_folder(Path(tmp) / "sns")
            self.assertTrue(sns_setup.looks_like_sns(Path(tmp) / "sns"))

    def test_parse_node_version(self) -> None:
        self.assertEqual(sns_setup.parse_node_version("v22.23.5\n"), (22, 23))
        self.assertEqual(sns_setup.parse_node_version("v20.11.1"), (20, 11))
        self.assertIsNone(sns_setup.parse_node_version("nonsense"))

    def test_commands_for_new_and_old_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder, patch = Path(tmp), Path(tmp) / "archipelago.apopenwf"
            setup, run = sns_setup.plan_commands(folder, (22, 23), patch)
            self.assertEqual(setup, [["npm", "install", "--omit=dev", "--omit=optional", "--no-audit"]])
            self.assertEqual(run[:3], ["node", "--experimental-strip-types", "src/index.ts"])
            self.assertEqual(run[-2:], ["--archipelagoPatch", str(patch)])

            setup, run = sns_setup.plan_commands(folder, (20, 11), patch)
            self.assertEqual(setup, [["npm", "install", "--omit=dev", "--no-audit"], ["npm", "run", "build"]])
            self.assertEqual(run[:2], ["node", "--enable-source-maps"])

    def test_nothing_to_set_up_once_installed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "node_modules").mkdir()
            (folder / "build" / "src").mkdir(parents=True)
            (folder / "build" / "src" / "index.js").write_text("")
            self.assertEqual(sns_setup.plan_commands(folder, (22, 23), folder / "p")[0], [])
            self.assertEqual(sns_setup.plan_commands(folder, (20, 0), folder / "p")[0], [])


class TestConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.patch = make_patch(self.folder)
        self.files = sns_setup.read_patch_files(self.patch)

    def test_created_when_there_is_none(self) -> None:
        config = self.folder / "config.json"
        self.assertEqual(sns_setup.apply_patch_config(self.files, config), "created")
        data = json.loads(config.read_text())
        self.assertTrue(data["skipTutorial"])
        self.assertEqual(data["archipelago"]["slotName"], json.loads(self.files["slot.json"])["slot_name"])
        self.assertEqual(
            data["inventoryDefaults"]["Suits"],
            [{"ItemType": "/Lotus/Powersuits/Excalibur/Excalibur"}],
        )

    def test_a_new_seed_replaces_the_config(self) -> None:
        config = self.folder / "config.json"
        config.write_text(json.dumps({"httpPort": 8080}))
        self.assertEqual(sns_setup.apply_patch_config(self.files, config), "replaced")
        self.assertEqual(json.loads(config.read_text())["httpPort"], 80)  # vanilla value, not ours
        record = json.loads((self.folder / sns_setup.SEED_RECORD_NAME).read_text())
        self.assertEqual((record["seedName"], record["wipeDatabase"]), ("99999", True))

    def test_merged_into_an_existing_config(self) -> None:
        config = self.folder / "config.json"
        sns_setup.apply_patch_config(self.files, config)  # records the seed
        config.write_text(
            json.dumps(
                {
                    "httpPort": 8080,
                    "skipTutorial": False,
                    "archipelago": {"enabled": False, "server": "localhost:38281", "password": "pw"},
                }
            )
        )
        self.assertEqual(sns_setup.apply_patch_config(self.files, config), "updated")
        data = json.loads(config.read_text())
        self.assertEqual(data["httpPort"], 8080)
        self.assertTrue(data["skipTutorial"])
        self.assertTrue(data["archipelago"]["enabled"])
        self.assertEqual(data["archipelago"]["server"], "localhost:38281")
        self.assertEqual(data["archipelago"]["password"], "pw")
        self.assertEqual(data["inventoryDefaults"]["LongGuns"], [{"ItemType": "/Lotus/Weapons/Tenno/Rifle/Rifle"}])
        self.assertTrue((self.folder / "config.json.bak").exists())
        self.assertEqual(sns_setup.apply_patch_config(self.files, config), "unchanged")

    def test_room_address(self) -> None:
        config = self.folder / "config.json"
        sns_setup.apply_patch_config(self.files, config)
        self.assertEqual(sns_setup.room_address(config), "")
        sns_setup.set_room(config, "archipelago.gg:38281", "secret")
        self.assertEqual(sns_setup.room_address(config), "archipelago.gg:38281")
        self.assertEqual(json.loads(config.read_text())["archipelago"]["password"], "secret")

    def test_a_file_that_is_not_a_patch_is_refused(self) -> None:
        bogus = self.folder / "bogus.apopenwf"
        bogus.write_bytes(b"not a zip")
        with self.assertRaises(Exception):
            sns_setup.read_patch_files(bogus)


class TestMain(unittest.TestCase):
    """The whole flow with the dialogs and the processes replaced."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.patch = make_patch(self.root)
        self.sns = make_sns_folder(self.root / "SpaceNinjaServer")
        self.messages: list[tuple[str, bool]] = []
        self.ran: list[list[str]] = []
        self.started: list[list[str]] = []
        self.remembered: list[Path] = []
        self.answers = ["archipelago.gg:38281", "pw"]

    def run_main(
        self,
        node_version: tuple[int, int] | None = (22, 23),
        npm: bool = True,
        remembered: str = "",
        commands_ok: bool = True,
    ) -> None:
        def ask_text(title: str, prompt: str) -> str | None:
            return self.answers.pop(0) if self.answers else None

        def run(command: list[str], folder: Path) -> bool:
            self.ran.append(command)
            return commands_ok

        def start(command: list[str], folder: Path) -> None:
            self.started.append(command)

        def remember(folder: Path) -> None:
            self.remembered.append(folder)

        def show(title: str, text: str, error: bool = False) -> None:
            self.messages.append((text, error))

        with (
            mock.patch.object(sns_setup, "remembered_sns_path", return_value=remembered),
            mock.patch.object(sns_setup, "choose_folder", return_value=str(self.sns)),
            mock.patch.object(sns_setup, "remember_sns_path", side_effect=remember),
            mock.patch.object(sns_setup, "ask_text", side_effect=ask_text),
            # would open a real folder dialog, which on Linux looks for kdialog with the mocked shutil.which
            mock.patch.object(sns_setup, "find_warframe_folder", return_value=None),
            mock.patch.object(sns_setup, "show", side_effect=show),
            mock.patch.object(sns_setup, "installed_node_version", return_value=node_version),
            mock.patch("shutil.which", return_value="/usr/bin/npm" if npm else None),
            mock.patch.object(sns_setup, "run_command", side_effect=run),
            mock.patch.object(sns_setup, "start_server", side_effect=start),
        ):
            sns_setup.main(str(self.patch))

    def test_sets_up_and_starts_the_server(self) -> None:
        self.run_main()
        config = json.loads((self.sns / "config.json").read_text())
        self.assertTrue(config["skipTutorial"])
        self.assertEqual(config["archipelago"]["server"], "archipelago.gg:38281")
        self.assertEqual(config["archipelago"]["password"], "pw")
        self.assertTrue((self.sns / "archipelago.apopenwf").is_file())
        self.assertEqual(self.remembered, [self.sns])
        self.assertEqual(len(self.ran), 1)  # npm install
        self.assertEqual(len(self.started), 1)
        self.assertEqual(self.started[0][-2], "--archipelagoPatch")
        self.assertFalse(any(error for _, error in self.messages))

    def test_remembered_folder_is_used_without_asking(self) -> None:
        with mock.patch.object(sns_setup, "choose_folder", side_effect=AssertionError("should not ask")):
            self.run_main(remembered=str(self.sns))
        self.assertEqual(len(self.started), 1)

    def test_no_room_address_means_no_start(self) -> None:
        self.answers = []
        self.run_main()
        self.assertEqual(self.started, [])
        self.assertTrue((self.sns / "config.json").is_file())
        self.assertIn("archipelago", self.messages[-1][0])

    def test_without_node_nothing_starts_and_the_prerequisites_are_listed(self) -> None:
        self.run_main(node_version=None)
        self.assertEqual(self.started, [])
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertIn("Node.js", text)
        self.assertIn("MongoDB", text)

    def test_a_failed_setup_command_stops_before_starting(self) -> None:
        self.run_main(commands_ok=False)
        self.assertEqual(self.started, [])
        self.assertTrue(self.messages[-1][1])


class TestConfiguredSnsPath(unittest.TestCase):
    def test_empty_setting_is_none(self) -> None:
        import Utils

        from ..world_settings import configured_sns_path

        self.assertIsNone(configured_sns_path(""))
        self.assertIsNone(configured_sns_path(None))
        # an empty setting reads back as the Archipelago folder
        self.assertIsNone(configured_sns_path(Utils.user_path()))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(configured_sns_path(tmp), tmp)
