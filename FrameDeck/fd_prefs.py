"""Panel preferences kept by Cinema 4D between sessions, separate from scenes."""
import c4d as c
import fd_lang
from fd_id import PLUGIN_ID as PLUGIN

_FRAMES, _AE_LABELS, _RUSSIAN = 1, 2, 3


class Prefs:
    def __init__(self):
        data = c.plugins.GetWorldPluginData(PLUGIN) or c.BaseContainer()
        self.frames = data.GetBool(_FRAMES)
        # Cinema 4D Layers is the default colour source.
        self.ae_labels = data.GetBool(_AE_LABELS)
        self.russian = fd_lang.russian = data.GetBool(_RUSSIAN)

    def save(self):
        data = c.plugins.GetWorldPluginData(PLUGIN) or c.BaseContainer()
        data.SetBool(_FRAMES, self.frames)
        data.SetBool(_AE_LABELS, self.ae_labels)
        data.SetBool(_RUSSIAN, self.russian)
        c.plugins.SetWorldPluginData(PLUGIN, data)
