"""Scalar C4D animation editing. The caller owns the document undo group."""

import math
from fractions import Fraction

import c4d
from fd_presets import INFLUENCE


def transform(group, axis):
    """Return the animated DescID of one transform component."""
    groups = {
        "P": c4d.ID_BASEOBJECT_REL_POSITION,
        "R": c4d.ID_BASEOBJECT_REL_ROTATION,
        "S": c4d.ID_BASEOBJECT_REL_SCALE,
        "A": c4d.ID_BASEOBJECT_FROZEN_POSITION,
        "FS": c4d.ID_BASEOBJECT_FROZEN_SCALE,
        "FR": c4d.ID_BASEOBJECT_FROZEN_ROTATION,
    }
    axes = (c4d.VECTOR_X, c4d.VECTOR_Y, c4d.VECTOR_Z)
    if not isinstance(group, str) or group not in groups or type(axis) is not int or axis not in (0, 1, 2):
        raise ValueError("Invalid transform component")
    return c4d.DescID(
        c4d.DescLevel(groups[group], c4d.DTYPE_VECTOR, 0),
        c4d.DescLevel(axes[axis], c4d.DTYPE_REAL, 0),
    )


def _time(frame, fps):
    # Preserve subframes without BaseTime(float)'s millisecond rounding.
    return _base_time(Fraction(frame).limit_denominator(1000000) / fps)


def _base_time(fraction):
    return c4d.BaseTime(fraction.numerator, fraction.denominator)


def _as_fraction(time):
    return Fraction(time.GetNumerator()) / Fraction(time.GetDenominator())


def _numeric(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Only scalar numeric parameters support these key operations")
    if not math.isfinite(value):
        raise ValueError("Key values must be finite")
    return float(value)


def _curve(track):
    if track is None or track.GetTrackCategory() != c4d.CTRACK_CATEGORY_VALUE:
        raise ValueError("This animation track has no numeric value curve")
    curve = track.GetCurve()
    if curve is None:
        raise ValueError("Animation curve is unavailable")
    return curve


def _channel(obj, did):
    """Find or prepare a value track, without changing the document yet."""
    try:
        current = _numeric(obj[did])
    except (AttributeError, IndexError, TypeError, KeyError) as exc:
        raise ValueError("Parameter does not exist or is incompatible") from exc
    track = obj.FindCTrack(did)
    created = track is None
    if created:
        track = c4d.CTrack(obj, did)
    _curve(track)
    return track, created, current


def _dtype(track):
    did = track.GetDescriptionID()
    return did[did.GetDepth() - 1].dtype


def _register_change(doc, track, created):
    if not created:
        doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)


def _finish_change(doc, obj, track, created):
    track.GetCurve().SetKeyDirty()
    if created:
        obj.InsertTrackSorted(track)
        doc.AddUndo(c4d.UNDOTYPE_NEWOBJ, track)


def _selected(curve, frames, fps):
    """Resolve only exact key times and ignore stale selections."""
    result = {}
    for frame in frames:
        found = curve.FindKey(_time(frame, fps))
        if found is not None:
            result[found["idx"]] = found["key"]
    return sorted(result.items())


def put(doc, obj, did, frame, value=None):
    """Create or update a key, preserving the style of existing keys."""
    track, created, current = _channel(obj, did)
    number = current if value is None else _numeric(value)
    curve = _curve(track)
    time = _time(frame, doc.GetFps())
    found = curve.FindKey(time)
    _register_change(doc, track, created)
    if found is None:
        found = curve.AddKey(time)
        if found is None:
            raise RuntimeError("Cinema 4D could not create a key")
        found["key"].SetValue(curve, number)
        curve.SetKeyDefault(doc, found["nidx"])
    else:
        found["key"].SetValue(curve, number)
    _finish_change(doc, obj, track, created)
    return track


def erase(doc, track, frames):
    """Delete exact key times. Return the number deleted."""
    curve = _curve(track)
    selected = _selected(curve, frames, doc.GetFps())
    if selected:
        doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
        for index, _ in reversed(selected):
            if not curve.DelKey(index):
                raise RuntimeError("Cinema 4D could not delete a key")
        curve.SetKeyDirty()
    return len(selected)


def move(doc, track, frames, delta, value_offset=0):
    """Move selected keys as a group, rejecting collisions before any edit."""
    return _move(track, frames, delta, doc.GetFps(), doc, value_offset)


def shifted_copy(track, frames, delta, fps, value_offset=0):
    """Copy a track with the keys moved. Never edit the source track during a drag."""
    clone = track.GetClone()
    if clone is None:
        raise RuntimeError("Cinema 4D could not copy the animation track")
    _move(clone, frames, delta, fps, None, value_offset)
    return clone


def preview_value(track, frames, delta, fps, time, value_offset=0):
    """Evaluate a shifted copy at the given time."""
    clone = shifted_copy(track, frames, delta, fps, value_offset)
    return _curve(clone).GetValue(time, fps)


def handles(curve, index):
    """Tangents the curve really uses, as {side: (seconds, value)}.

    A key with automatic tangents can store other numbers than it plays."""
    left, right, left_time, right_time = curve.GetTangents(index)
    return {"Left": (left_time, left), "Right": (right_time, right)}


def set_handle(track, frame, side, distance, value, fps):
    """Move one tangent handle. The opposite handle keeps its visible place."""
    curve = _curve(track)
    index, key = _selected(curve, [frame], fps)[0]
    for name, (seconds, number) in handles(curve, index).items():
        if name == side:
            seconds, number = distance / fps, value
        time = c4d.BaseTime(round(seconds * fps * 1000), fps * 1000)
        getattr(key, "SetTime" + name)(curve, time)
        getattr(key, "SetValue" + name)(curve, number)
    _tangent_flags(key, False)
    curve.SetKeyDirty()


def _move(track, frames, delta, fps, doc, value_offset=0):
    offset = _time(delta, fps)
    curve = _curve(track)
    selected = _selected(curve, frames, fps)
    if not selected or (offset == c4d.BaseTime() and not value_offset):
        return 0
    if offset == c4d.BaseTime():
        if doc is not None:
            doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
        for _, key in selected:
            key.SetValue(curve, key.GetValue()+value_offset)
        curve.SetKeyDirty()
        return len(selected)

    indices = {index for index, _ in selected}
    targets = [key.GetTime() + offset for _, key in selected]
    for target in targets:
        hit = curve.FindKey(target)
        if hit is not None and hit["idx"] not in indices:
            raise ValueError("A key already exists at the destination frame")

    # SetTime alone does not reorder C4D keys when crossing other keys, and
    # MoveKey can return -1 for a valid move. Reinsert independent clones to
    # let the SDK maintain the sorted curve and preserve all key properties.
    clones = []
    for (_, key), target in zip(selected, targets):
        clone = key.GetClone()
        if clone is None:
            raise RuntimeError("Cinema 4D could not clone a selected key")
        clones.append((target, clone))

    if doc is not None:
        doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
    for index, _ in reversed(selected):
        if not curve.DelKey(index):
            raise RuntimeError("Cinema 4D could not detach a selected key")
    for target, clone in clones:
        clone.SetTime(curve, target)
        if value_offset:
            clone.SetValue(curve, clone.GetValue()+value_offset)
        if not curve.InsertKey(clone):
            raise RuntimeError("Cinema 4D could not move a key")
    curve.SetKeyDirty()
    return len(selected)


def _set_bit(key, bit, on):
    control = c4d.NBITCONTROL_SET if on else c4d.NBITCONTROL_CLEAR
    key.ChangeNBit(bit, control)


def _tangent_flags(key, automatic):
    for bit in (
        c4d.NBIT_CKEY_AUTO,
        c4d.NBIT_CKEY_AUTOWEIGHT,
        c4d.NBIT_CKEY_REMOVEOVERSHOOT,
    ):
        _set_bit(key, bit, automatic)
    for bit in (
        c4d.NBIT_CKEY_CLAMP,
        c4d.NBIT_CKEY_LOCK_O,
        c4d.NBIT_CKEY_LOCK_L,
        c4d.NBIT_CKEY_KEEPVISUALANGLE,
    ):
        _set_bit(key, bit, False)
    _set_bit(key, c4d.NBIT_CKEY_WEIGHTEDTANGENT, True)
    _set_bit(key, c4d.NBIT_CKEY_BREAK, not automatic)


def _manual_tangents(curve, index, mode, fps):
    key = curve.GetKey(index)
    before = curve.GetKey(index - 1) if index > 0 else None
    after = curve.GetKey(index + 1) if index < curve.GetKeyCount() - 1 else None
    time = key.GetTime()
    number = key.GetValue()
    # Handles on an unused side are extrapolated from the other side.
    # Offsets are relative to the key, and the incoming time is negative.
    if before is not None:
        left_time = _as_fraction(before.GetTime() - time) / 3
        left_value = (before.GetValue() - number) / 3
    elif after is not None:
        left_time = _as_fraction(time - after.GetTime()) / 3
        left_value = (number - after.GetValue()) / 3
    else:
        left_time, left_value = -Fraction(1, 3 * fps), 0.0
    if after is not None:
        right_time = _as_fraction(after.GetTime() - time) / 3
        right_value = (after.GetValue() - number) / 3
    else:
        right_time, right_value = -left_time, -left_value

    if mode in INFLUENCE:
        incoming, outgoing = INFLUENCE[mode]
        # Limit precision to keep BaseTime fractions within Cinema's range.
        left_time *= 3 * Fraction(incoming / 100).limit_denominator(100000)
        right_time *= 3 * Fraction(outgoing / 100).limit_denominator(100000)
        left_value = right_value = 0.0
    key.SetTimeLeft(curve, _base_time(left_time))
    key.SetTimeRight(curve, _base_time(right_time))
    key.SetValueLeft(curve, 0.0 if mode in ("ease", "in") else left_value)
    key.SetValueRight(curve, 0.0 if mode in ("ease", "out") else right_value)


def style(doc, track, frames, mode):
    """Apply linear, hold, easy ease, ease in/out or automatic spline keys."""
    interpolations = {
        "linear": c4d.CINTERPOLATION_LINEAR,
        "hold": c4d.CINTERPOLATION_STEP,
        "ease": c4d.CINTERPOLATION_SPLINE,
        "in": c4d.CINTERPOLATION_SPLINE,
        "out": c4d.CINTERPOLATION_SPLINE,
        "auto": c4d.CINTERPOLATION_SPLINE,
    }
    if mode in INFLUENCE:
        interpolations[mode] = c4d.CINTERPOLATION_SPLINE
    if mode not in interpolations:
        raise ValueError("Unknown key interpolation")

    fps = doc.GetFps()
    curve = _curve(track)
    selected = _selected(curve, frames, fps)
    if not selected:
        return 0
    doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
    for index, key in selected:
        key.SetInterpolation(curve, interpolations[mode])
        if mode == "auto":
            key.SetAutomaticTangentMode(curve, c4d.CAUTOMODE_CLASSIC)
            _tangent_flags(key, True)
        elif mode in ("ease", "in", "out") or mode in INFLUENCE:
            _tangent_flags(key, False)
            _manual_tangents(curve, index, mode, fps)
    curve.SetKeyDirty()
    return len(selected)


def key_style(key):
    """Classify the actual interpolation of an existing Cinema 4D key."""
    interpolation = key.GetInterpolation()
    if interpolation == c4d.CINTERPOLATION_LINEAR:
        return "linear"
    if interpolation == c4d.CINTERPOLATION_STEP:
        return "hold"
    if key.GetNBit(c4d.NBIT_CKEY_AUTO):
        return "auto"
    left_flat = math.isclose(key.GetValueLeft(), 0.0, abs_tol=1e-9)
    right_flat = math.isclose(key.GetValueRight(), 0.0, abs_tol=1e-9)
    if left_flat and right_flat:
        return "ease"
    if left_flat:
        return "in"
    if right_flat:
        return "out"
    return "spline"


def copy_keys(track, frames, fps):
    """Copy independent CKey clones. The packet can outlive the source curve."""
    curve = _curve(track)
    keys = []
    for _, key in _selected(curve, frames, fps):
        frame = _as_fraction(key.GetTime()) * fps
        clone = key.GetClone()
        if clone is None:
            raise RuntimeError("Cinema 4D could not copy a key")
        keys.append((int(frame) if frame.denominator == 1 else float(frame), clone))
    return {"fps": fps, "dtype": _dtype(track), "keys": tuple(keys)}


def paste_keys(doc, obj, did, packet, delta):
    """Paste a reusable key packet with its frame offset and original style."""
    track, created, _ = _channel(obj, did)
    curve = _curve(track)
    if packet["dtype"] != _dtype(track) or not packet["keys"]:
        raise ValueError("No compatible keys to paste")
    fps = doc.GetFps()
    ratio = Fraction(packet["fps"], fps)
    clones = []
    for frame, source in packet["keys"]:
        key = source.GetClone()
        if key is None:
            raise RuntimeError("Cinema 4D could not clone a copied key")
        clones.append((_time(frame + delta, fps), key))

    _register_change(doc, track, created)
    for time, key in clones:
        found = curve.FindKey(time)
        if found is not None and not curve.DelKey(found["idx"]):
            raise RuntimeError("Cinema 4D could not replace a key")
        key.SetTime(curve, time)
        if not curve.InsertKey(key):
            raise RuntimeError("Cinema 4D could not insert a key")
        if ratio != 1:
            # Frame-relative handle lengths must survive a change of project FPS.
            inserted = curve.FindKey(time)["key"]
            left = _as_fraction(inserted.GetTimeLeft()) * ratio
            right = _as_fraction(inserted.GetTimeRight()) * ratio
            inserted.SetTimeLeft(curve, _base_time(left))
            inserted.SetTimeRight(curve, _base_time(right))
    _finish_change(doc, obj, track, created)
    return track


def value(doc, track, frame):
    """Read the actual evaluated numeric curve, including its interpolation."""
    fps = doc.GetFps()
    return float(_curve(track).GetValue(_time(frame, fps), fps))
