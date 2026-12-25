"""Discover and animate native scalar Cinema 4D object parameters."""

import math
import c4d as c
import fd_keys as keys
from fd_lang import tr
from fd_model import FROZEN, LOCK, did_id, edit, flag, uid


_TRANSFORMS = {keys.transform(group, 0)[0].id for group in (*"APSR", *FROZEN)}


def _description_entries(obj):
    description = obj.GetDescription(c.DESCFLAGS_DESC_NONE)
    entries = list(description) if description is not None else []
    present = {did_id(did) for _, did, _ in entries}
    # Dynamic User Data is usually in GetDescription, but some object types
    # expose it only through this dedicated API.
    for did, data in obj.GetUserDataContainer() or []:
        if did_id(did) not in present:
            parent = data.GetData(c.DESC_PARENTGROUP)
            entries.append((data, did, parent if isinstance(parent, c.DescID) else None))
    return entries


def _visible(code, entries):
    visited = set()
    while code and code in entries and code not in visited:
        visited.add(code)
        data, parent = entries[code]
        if data.GetBool(c.DESC_HIDE) or data.GetBool(c.DESC_REPLACE_HIDE):
            return False
        code = parent
    return True


def available(obj):
    """Return visible, enabled and animatable real parameters as (name, DescID)."""
    if obj is None or not obj.IsAlive():
        return []
    records = _description_entries(obj)
    by_id = {did_id(did): (data, did_id(parent) if parent is not None else ())
             for data, did, parent in records}
    result = []
    seen = set()
    for data, did, _ in records:
        code = did_id(did)
        depth = did.GetDepth()
        if not depth or code in seen or code[0] in _TRANSFORMS:
            continue
        if did[depth - 1].dtype != c.DTYPE_REAL:
            continue
        if any(did[i].dtype == c.DTYPE_VECTOR for i in range(depth - 1)):
            continue
        if data.GetInt32(c.DESC_ANIMATE) != c.DESC_ANIMATE_ON or not _visible(code, by_id):
            continue
        name = data.GetString(c.DESC_NAME) or data.GetString(c.DESC_SHORT_NAME)
        if not name.strip():
            continue
        try:
            if not obj.GetEnabling(did):
                continue
            value = obj[did]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                continue
            track = obj.FindCTrack(did)
            if track is not None and track.GetTrackCategory() != c.CTRACK_CATEGORY_VALUE:
                continue
        except (AttributeError, TypeError, IndexError, KeyError, ValueError, RuntimeError):
            continue
        result.append((name, did))
        seen.add(code)
    return sorted(result, key=lambda entry: entry[0].casefold())


def create(model, obj, did):
    """Create a key, expose its channel in FrameDeck, and focus that channel."""
    if obj is None or obj.GetDocument() != model.d:
        raise ValueError(tr("The object is not in an open scene."))
    if flag(obj, LOCK):
        raise ValueError(tr("The layer is locked."))
    code = did_id(did)
    parameter = next((candidate for _, candidate in available(obj) if did_id(candidate) == code), None)
    if parameter is None:
        raise ValueError(tr("This parameter does not support numeric animation."))

    frame = model.d.GetTime().GetFrame(model.d.GetFps())
    with edit(model.d):
        track = keys.put(model.d, obj, parameter, frame)

    # Match the group identifier used by fd_model.channels(), including User Data.
    object_id = uid(obj)
    group = str(object_id) + str(did_id(track.GetDescriptionID()))
    model.expanded.setdefault(object_id, set()).add(group)
    model.focus = (object_id, group)
    model.selected.clear()
    model.refresh()
    channel = model.chans(obj)[group]
    if model.query and not any(ch is not None and ch.id == channel.id for _, ch in model.rows):
        model.query = ""
        model.refresh()
        channel = model.chans(obj)[group]
    return channel
