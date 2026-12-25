"""FrameDeck, a dockable layer timeline for Cinema 4D 2027."""
import c4d
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fd_id import PLUGIN_ID as COMMAND


class TimelineCommand(c4d.plugins.CommandData):
    dialog = None

    def get_dialog(self):
        if self.dialog is None:
            import fd_panel
            self.dialog = fd_panel.Timeline()
        return self.dialog

    def Execute(self, doc):
        return self.get_dialog().Open(c4d.DLG_TYPE_ASYNC, pluginid=COMMAND,
                                     defaultw=1300, defaulth=500)

    def RestoreLayout(self, sec_ref):
        return self.get_dialog().Restore(pluginid=COMMAND, secret=sec_ref)


command = TimelineCommand()

if __name__ == '__main__':
    registered = c4d.plugins.RegisterCommandPlugin(
        COMMAND, "FrameDeck", 0, None, "Timeline  •  FrameDeck", command)
    if not registered:
        print(f"FrameDeck was not registered. Another plugin may use the ID {COMMAND}.")
