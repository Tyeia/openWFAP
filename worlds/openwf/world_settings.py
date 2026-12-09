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
