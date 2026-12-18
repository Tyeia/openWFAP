from pathlib import Path

import Utils
from settings import Group, OptionalUserFolderPath


class OpenWFSettings(Group):
    class SNSPath(OptionalUserFolderPath):
        """
        Folder of your SpaceNinjaServer install. Its config-vanilla.json is used as the base for the config.json that
        is generated for each OpenWF slot, so the config follows your SNS version. Leave empty to use the copy
        bundled with the world.
        """

        required = False

    sns_path: SNSPath = SNSPath("")


def configured_sns_path(setting: OpenWFSettings.SNSPath | str | None) -> str | None:
    """The SNS folder from host.yaml, or None when it is empty. (An empty folder setting reads back as the Archipelago
    folder itself, which is not a SpaceNinjaServer folder.)"""
    if not setting:
        return None
    if Path(str(setting)).resolve() == Path(Utils.user_path()).resolve():
        return None
    return str(setting)
