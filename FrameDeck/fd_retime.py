"""Time scaling and reversal for the selection of a FrameDeck Model."""

from fractions import Fraction
import math

import c4d
import fd_keys as keys
from fd_lang import tr
from fd_model import at, edit


def _selection(model):
    """Resolve selected frames to the exact BaseTimes stored in each curve."""
    result = []
    for (channel, axis), frames in model.selection().items():
        track = channel.tracks()[axis]
        curve = keys._curve(track)
        wanted = set(frames)
        selected = []
        occupied = set()
        for i in range(curve.GetKeyCount()):
            key = curve.GetKey(i)
            time = key.GetTime()
            exact = keys._as_fraction(time)
            if at(time, model.fps) in wanted:
                selected.append((i, key, exact))
            else:
                occupied.add(exact)
        if selected:
            result.append((channel, axis, track, selected, occupied))
    return result


def _tangents(key, factor):
    left = keys._as_fraction(key.GetTimeLeft())
    right = keys._as_fraction(key.GetTimeRight())
    lv, rv = key.GetValueLeft(), key.GetValueRight()
    if factor < 0:
        return right * factor, left * factor, rv, lv
    return left * factor, right * factor, lv, rv


def _write_tangents(key, curve, tangents):
    # Temporarily unlink the handles to set both coordinates independently.
    flags = {
        c4d.NBIT_CKEY_AUTO: False,
        c4d.NBIT_CKEY_AUTOWEIGHT: False,
        c4d.NBIT_CKEY_LOCK_O: False,
        c4d.NBIT_CKEY_LOCK_L: False,
        c4d.NBIT_CKEY_KEEPVISUALANGLE: False,
        c4d.NBIT_CKEY_BREAK: True,
    }
    saved = {bit: key.GetNBit(bit) for bit in flags}
    for bit, state in flags.items():
        keys._set_bit(key, bit, state)
    left, right, lv, rv = tangents
    key.SetTimeLeft(curve, keys._base_time(left))
    key.SetTimeRight(curve, keys._base_time(right))
    key.SetValueLeft(curve, lv)
    key.SetValueRight(curve, rv)
    for bit, state in saved.items():
        keys._set_bit(key, bit, state)


def retime(model, factor):
    """Scale time from the first selected key; reverse around the selection."""
    if not math.isfinite(factor) or factor == 0:
        raise ValueError("Invalid key time scale")
    if factor == 1:
        return 0
    factor = Fraction(str(factor))
    selection = _selection(model)
    if not selection:
        return 0

    times = [time for _, _, _, chosen, _ in selection for _, _, time in chosen]
    start, end = min(times), max(times)
    if start == end:
        return 0
    anchor = start if factor > 0 else end

    # Preflight every track before registering any undo or changing keys.
    plans = []
    selected = set()
    for channel, axis, track, chosen, occupied in selection:
        targets = [anchor + (time - start) * factor for _, _, time in chosen]
        if len(set(targets)) != len(targets) or set(targets) & occupied:
            raise ValueError(tr("There is already a key at this frame."))
        curve = track.GetCurve()
        replacements = []
        interpolations = [key.GetInterpolation() for _, key, _ in chosen]
        if factor < 0:
            # C4D stores the interpolation of an interval on its first key.
            # Reversing the intervals therefore shifts the interpolation to
            # the predecessor, retaining the last outgoing type at the end.
            interpolations = interpolations[-1:] + interpolations[:-1]
        for (_, key, _), target, interpolation in zip(chosen, targets, interpolations):
            time = keys._base_time(target)
            hit = curve.FindKey(time)
            if hit is not None and keys._as_fraction(hit["key"].GetTime()) in occupied:
                raise ValueError(tr("There is already a key at this frame."))
            clone = key.GetClone()
            if clone is None:
                raise RuntimeError("Cinema 4D could not clone a selected key")
            replacements.append((time, clone, interpolation, _tangents(key, factor)))
            selected.add((*channel.id, axis, at(time, model.fps)))
        plans.append((track, chosen, replacements))

    with edit(model.d):
        for track, chosen, replacements in plans:
            curve = track.GetCurve()
            model.d.AddUndo(c4d.UNDOTYPE_CHANGE, track)
            for i, _, _ in reversed(chosen):
                if not curve.DelKey(i):
                    raise RuntimeError("Cinema 4D could not detach a selected key")
            replacements.sort(key=lambda replacement: replacement[0].Get())
            for time, clone, _, _ in replacements:
                clone.SetTime(curve, time)
                if not curve.InsertKey(clone):
                    raise RuntimeError("Cinema 4D could not insert a retimed key")
            for time, _, interpolation, tangents in replacements:
                key = curve.FindKey(time)["key"]
                key.SetInterpolation(curve, interpolation)
                _write_tangents(key, curve, tangents)
            curve.SetKeyDirty()
    model.selected = selected
    model.evaluate()
    return len(selected)
