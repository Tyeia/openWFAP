from test.bases import WorldTestBase

from ..world import OpenWFWorld


class OpenWFTestBase(WorldTestBase):
    game = "OpenWF"
    world: OpenWFWorld
