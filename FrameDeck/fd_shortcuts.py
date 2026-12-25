"""Timeline keyboard commands using the user's After Effects shortcuts."""

import time
import c4d as c
import fd_range as ranges
from fd_lang import tr
from fd_model import LOCK, edit, flag, track_frames


_ACTIONS = {
    ("F1", False, False, False): "help",
    ("F3", True, False, False): "graph",
    ("F", False, True, False): "search",
    ("J", True, False, True): "goto",
    ("SPACE", False, False, False): "play",
    ("SPACE", True, False, False): "play",
    ("Z", False, True, False): "undo",
    ("Z", True, True, False): "redo",
    ("Y", True, True, True): "new_null",
    ("A", False, True, False): "select_all",
    ("A", True, True, False): "clear",
    ("F2", False, False, False): "clear",
    ("ESC", False, False, False): "clear",
    (";", True, True, False): "snap",
    ("`", False, False, False): "maximize",
    ("*", False, False, True): "marker_dialog",
}


def _span_bounds(model, objects):
    spans = [ranges.span(model.d, obj) for obj in objects]
    return min(a for a, _ in spans), max(b for _, b in spans)


def _brackets(model, key, shift, alt, destination):
    objects = model.active()
    if not objects:
        return False
    left = key == "["
    if shift:
        first, last = _span_bounds(model, objects)
        delta = destination - (first if left else last)
        operation = ("left" if left else "right") if alt else "shift"
        model.bars(operation, delta, objects)
    else:
        operation = ("in" if left else "out") if alt else ("start" if left else "end")
        model.bars(operation, destination, objects)
    return True


def _select_layer(model, direction, extend):
    layers = [obj for obj, channel in model.rows if channel is None and not flag(obj, LOCK)]
    if not layers:
        return False
    active = model.active()
    indices = [i for i, obj in enumerate(layers) if obj in active]
    if indices:
        index = (max(indices) if direction > 0 else min(indices)) + direction
    else:
        index = 0 if direction > 0 else len(layers) - 1
    if 0 <= index < len(layers):
        model.select(layers[index], ctrl=extend)
    return True


def _jump(model, direction, selection_only):
    if not selection_only:
        frames = set(model.work)
        frames.update(frame for frame, _ in model.markers)
        frames.update(frame for _, channel in model.rows if channel for frame in channel.frames(model.fps))
    else:
        selection = model.selection()
        if selection:
            frames = {frame for channel, _ in selection for frame in channel.frames(model.fps)}
        elif model.focus and model.focus[0] in model.by:
            channel = model.chans(model.by[model.focus[0]]).get(model.focus[1])
            frames = set(channel.frames(model.fps)) if channel else set()
        else:
            objects = model.active()
            if not objects:
                return False
            frames = {frame for obj in objects for channel in model.chans(obj).values()
                      for frame in channel.frames(model.fps)}
    possible = [frame for frame in frames if (frame - model.now) * direction > 0]
    if possible:
        model.seek(min(possible) if direction > 0 else max(possible))
    return True


def _marker_number(model, number, create):
    marker = next(((frame, obj) for frame, obj in model.markers if obj.GetName() == number), None)
    if not create:
        if marker is None:
            return False
        model.seek(marker[0])
    elif marker is None:
        model.marker(number)
    else:
        model.move_marker(marker[1], model.now)
    return True


def _zoom_full(area):
    model = area.m
    if model.lo == model.first and model.hi == model.end + 1:
        previous = getattr(area, "_fd_zoom_before_full", None)
        if previous and previous[0] is model:
            lo, hi = previous[1:]
            if hi > lo:
                model.lo, model.hi = lo, hi
                model.zoom(1)
    else:
        area._fd_zoom_before_full = model, model.lo, model.hi
        model.full()


def handle(area, key, shift=False, ctrl=False, alt=False):
    """Return True when the FrameDeck command was handled."""
    model = area.m
    if key == "U" and not ctrl and not alt:
        now = time.monotonic()
        previous = getattr(area, "_fd_last_u", None)
        double = previous is not None and previous[0] is model and previous[1] == shift and now - previous[2] < 0.42
        area._fd_last_u = None if double else (model, shift, now)
        model.reveal("UU" if double else "U", add=shift, force=double)
        return True
    area._fd_last_u = None

    action = _ACTIONS.get((key, shift, ctrl, alt))
    if action:
        area.action(action)
        return True

    if key in {"P", "S", "R", "A", "T"} and not ctrl:
        if not alt:
            if not model.reveal(key, add=shift):
                area.note = tr("Frozen Position has no keys")
                area.notice_until = time.monotonic() + 2
            return True
        if shift:
            objects = model.active()
            if not objects:
                return False
            for obj in objects:
                # Key first: frozen properties have no row until they are animated.
                model.toggle_keys(model.chans(obj)[key])
                model.reveal(key, add=True, only=obj, force=True)
            return True

    if key == "`" and ctrl and not alt:
        model.reveal("ALL", add=shift)
        return True

    if key in ("[", "]") and not ctrl:
        return _brackets(model, key, shift, alt, model.now)
    if key in ("HOME", "END") and not ctrl:
        if alt and not shift:
            return _brackets(model, "[" if key == "HOME" else "]", False, False,
                             model.first if key == "HOME" else model.end)
        if not alt:
            start, end = model.work if shift else (model.first, model.end)
            model.seek(start if key == "HOME" else end)
            return True

    if key in ("PGUP", "PGDOWN") and not ctrl:
        delta = (-1 if key == "PGUP" else 1) * (10 if shift else 1)
        if alt:
            if not model.active():
                return False
            model.bars("shift", delta)
        else:
            model.seek(model.now + delta)
        return True

    if key in ("LEFT", "RIGHT"):
        delta = (-1 if key == "LEFT" else 1) * (10 if shift else 1)
        if ctrl and not alt:
            model.seek(model.now + delta)
            return True
        if alt and not ctrl and model.selection():
            model.change_keys("move", delta)
            return True

    if key in ("UP", "DOWN") and ctrl and not alt:
        return _select_layer(model, -1 if key == "UP" else 1, shift)

    if key in ("I", "O") and not (shift or ctrl or alt):
        objects = model.active()
        if not objects:
            return False
        model.seek(_span_bounds(model, objects)[0 if key == "I" else 1])
        return True
    if key in ("J", "K") and not ctrl and not alt:
        return _jump(model, -1 if key == "J" else 1, shift)

    if key in ("B", "N") and not (shift or ctrl or alt):
        start, end = model.work
        if key == "B":
            model.workarea(model.now, max(model.now, end))
        else:
            model.workarea(min(model.now, start), model.now)
        return True
    if key == "B" and ctrl and alt and not shift:
        objects = model.active()
        model.workarea(*(_span_bounds(model, objects) if objects else (model.first, model.end)))
        return True

    if key == "*" and not (shift or ctrl or alt):
        model.marker(tr("Marker"))
        return True
    if key in "0123456789" and len(key) == 1 and not ctrl and not alt:
        return _marker_number(model, key, shift)

    if key in ("=", "+", "-") and not ctrl and not alt and (not shift or key == "+"):
        model.zoom(1.5 if key != "-" else 1 / 1.5)
        return True
    if key == ";" and not ctrl and not alt:
        if shift:
            _zoom_full(area)
        elif model.hi - model.lo <= 4:
            model.full()
        else:
            model.zoom((model.hi - model.lo) / 4)
        return True
    if key == "D" and not (shift or ctrl or alt):
        model.pan(model.now - (model.lo + model.hi) / 2)
        return True

    if key == "F9" and not alt and (not ctrl or shift) and model.selection():
        model.change_keys("out" if ctrl else "in" if shift else "ease")
        return True
    if key == "H" and ctrl and alt and not shift:
        selection = model.selection()
        if not selection:
            return False
        chosen = [key for (channel, i), frames in selection.items()
                  for frame, key in track_frames(channel.tracks()[i], model.fps).items()
                  if frame in frames]
        if not chosen:
            return False
        all_held = all(key.GetInterpolation() == c.CINTERPOLATION_STEP for key in chosen)
        model.change_keys("auto" if all_held else "hold")
        return True

    if key in ("C", "X") and ctrl and not shift and not alt:
        if not model.selection():
            model.clip = []  # Native object copy/cut now owns the clipboard.
            return False
        model.change_keys("copy" if key == "C" else "cut")
        return True
    if key == "V" and ctrl and not shift and not alt:
        if not model.clip:
            return False
        model.paste()
        return True

    if key in ("DELETE", "BACKSPACE") and not (shift or ctrl or alt):
        if model.selection():
            model.change_keys("delete")
            return True
        if model.active():
            area.action("delete_objects")
            return True
        return False

    if (key == "F2" and shift and not ctrl and not alt or
            key == "A" and ctrl and alt and shift):
        model.selected.clear()
        model.focus = None
        return True
    if key == "A" and ctrl and alt and not shift:
        model.selected = {item for obj, channel in model.rows if channel and not flag(obj, LOCK)
                          for item in model.all_keys(channel)}
        return True

    if key == "D" and ctrl and not alt:
        if not model.active():
            return False
        model.duplicate(split=shift)
        return True
    if key == "ENTER" and not (shift or ctrl or alt) and model.active():
        area.action("rename")
        return True

    return False
