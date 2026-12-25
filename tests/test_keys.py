"""Integration tests for FrameDeck keys, run inside the C4D Python runtime."""

import math
from contextlib import contextmanager

import c4d
import fd_keys as keys


@contextmanager
def _undo(doc):
    doc.StartUndo()
    try:
        yield
    finally:
        doc.EndUndo()


def _key(track, frame, fps=30):
    hit = track.GetCurve().FindKey(c4d.BaseTime(frame, fps))
    return hit["key"] if hit is not None else None


def _near(actual, expected, tolerance=1e-5):
    assert math.isclose(actual, expected, abs_tol=tolerance), (actual, expected)


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    obj = c4d.BaseObject(c4d.Ocube)
    other = c4d.BaseObject(c4d.Onull)
    doc.InsertObject(obj)
    doc.InsertObject(other)

    px = keys.transform("P", 0)
    py = keys.transform("P", 1)
    pz = keys.transform("P", 2)
    assert px[0].id == c4d.ID_BASEOBJECT_REL_POSITION
    assert px[1].id == c4d.VECTOR_X
    assert keys.transform("S", 1)[0].id == c4d.ID_BASEOBJECT_REL_SCALE
    assert keys.transform("R", 2)[0].id == c4d.ID_BASEOBJECT_REL_ROTATION
    assert keys.transform("A", 0)[0].id == c4d.ID_BASEOBJECT_FROZEN_POSITION

    try:
        keys.transform("P", 3)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid component accepted")

    obj[px] = 5.0
    with _undo(doc):
        track = keys.put(doc, obj, px, 0)
        keys.put(doc, obj, px, 12, 100.0)
        keys.put(doc, obj, px, 24, 250.0)
        keys.put(doc, obj, px, 0, 0.0)
    assert obj.FindCTrack(px) == track
    assert track.GetCurve().GetKeyCount() == 3
    _near(_key(track, 12).GetValue(), 100.0)
    _near(_key(track, 0).GetValue(), 0.0)

    with _undo(doc):
        ytrack = keys.put(doc, obj, py, 0)
    assert _key(ytrack, 0).GetValue() == obj[py]

    with _undo(doc):
        keys.style(doc, track, [0, 12, 24], "linear")
    assert keys.key_style(_key(track, 12)) == "linear"
    _near(keys.value(doc, track, 3), 25.0)

    with _undo(doc):
        keys.style(doc, track, [0, 12, 24], "hold")
    assert keys.key_style(_key(track, 0)) == "hold"
    _near(keys.value(doc, track, 11), 0.0)

    with _undo(doc):
        keys.style(doc, track, [0, 12, 24], "ease")
    center = _key(track, 12)
    assert keys.key_style(center) == "ease"
    assert not center.GetNBit(c4d.NBIT_CKEY_AUTO)
    _near(center.GetValueLeft(), 0.0)
    _near(center.GetValueRight(), 0.0)
    _near(center.GetTimeLeft().Get(), -4 / 30)
    _near(center.GetTimeRight().Get(), 4 / 30)
    left_value, right_value, left_time, right_time = track.GetCurve().GetTangents(1)
    _near(left_value, 0.0)
    _near(right_value, 0.0)
    _near(abs(left_time), 4 / 30)
    _near(abs(right_time), 4 / 30)
    _near(keys.value(doc, track, 3), 15.625, 0.05)

    with _undo(doc):
        keys.style(doc, track, [12], "in")
    assert keys.key_style(_key(track, 12)) == "in"
    _near(_key(track, 12).GetValueLeft(), 0.0)
    _near(_key(track, 12).GetValueRight(), 50.0)

    with _undo(doc):
        keys.style(doc, track, [12], "out")
    assert keys.key_style(_key(track, 12)) == "out"
    _near(_key(track, 12).GetValueLeft(), -100 / 3)
    _near(_key(track, 12).GetValueRight(), 0.0)

    with _undo(doc):
        keys.style(doc, track, [24], "auto")
    assert keys.key_style(_key(track, 24)) == "auto"

    # A blocked move has no side effect, even when the first target is free.
    with _undo(doc):
        try:
            keys.move(doc, track, [0, 12], 12)
        except ValueError:
            pass
        else:
            raise AssertionError("Unselected key was overwritten")
    assert _key(track, 0) is not None
    assert _key(track, 12) is not None
    assert _key(track, 24) is not None

    preview = keys.preview_value(track, [0, 12], -12, doc.GetFps(), c4d.BaseTime(6, 30))
    assert _key(track, 12) is not None and _key(track, -12) is None
    with _undo(doc):
        assert keys.move(doc, track, [0, 12], -12) == 2
    _near(preview, keys.value(doc, track, 6))
    assert _key(track, 12) is None
    assert _key(track, -12) is not None
    moved = _key(track, 0)
    _near(moved.GetValue(), 100.0)
    _near(moved.GetValueLeft(), -100 / 3)
    _near(moved.GetTimeLeft().Get(), -4 / 30)
    assert keys.key_style(moved) == "out"

    # Clipboard stores independent clones, supports repeat use, and preserves
    # key styles, timing offsets, tangent values, and lengths.
    packet = keys.copy_keys(track, [-12, 0, 24], doc.GetFps())
    assert [frame for frame, _ in packet["keys"]] == [-12, 0, 24]
    with _undo(doc):
        pasted = keys.paste_keys(doc, other, pz, packet, 30)
        repeated = keys.paste_keys(doc, obj, pz, packet, 60)
    assert keys.key_style(_key(pasted, 30)) == "out"
    assert keys.key_style(_key(pasted, 54)) == "auto"
    _near(_key(pasted, 30).GetValue(), 100.0)
    _near(_key(pasted, 30).GetValueLeft(), -100 / 3)
    _near(_key(pasted, 30).GetTimeLeft().Get(), -4 / 30)
    _near(_key(repeated, 60).GetValue(), 100.0)
    assert _key(track, 0) is not None

    # Jump across an unselected key but keep it in its original location.
    with _undo(doc):
        assert keys.move(doc, repeated, [48], 54) == 1
    assert _key(repeated, 48) is None
    _near(_key(repeated, 60).GetValue(), 100.0)
    _near(_key(repeated, 84).GetValue(), 250.0)
    _near(_key(repeated, 102).GetValue(), 0.0)
    repeated_curve = repeated.GetCurve()
    assert [repeated_curve.GetKey(i).GetTime().GetFrame(30) for i in range(3)] == [60, 84, 102]
    with _undo(doc):
        assert keys.move(doc, repeated, [102], -36) == 1
    _near(_key(repeated, 66).GetValue(), 0.0)
    assert [repeated_curve.GetKey(i).GetTime().GetFrame(30) for i in range(3)] == [60, 66, 84]
    with _undo(doc):
        try:
            keys.move(doc, repeated, [66], -6)
        except ValueError:
            pass
        else:
            raise AssertionError("Moving over an occupied frame overwrote a key")
    _near(_key(repeated, 60).GetValue(), 100.0)
    _near(_key(repeated, 66).GetValue(), 0.0)

    with _undo(doc):
        assert keys.erase(doc, track, [0, 0, 99]) == 1
        assert keys.erase(doc, track, [24, -12]) == 2
    assert track.GetCurve().GetKeyCount() == 0
    assert _key(pasted, 30).GetValue() == 100.0

    # Test incompatible values before any track creation.
    vector_did = c4d.DescID(c4d.DescLevel(c4d.ID_BASEOBJECT_REL_POSITION, c4d.DTYPE_VECTOR, 0))
    with _undo(doc):
        try:
            keys.paste_keys(doc, other, vector_did, packet, 0)
        except ValueError:
            pass
        else:
            raise AssertionError("Vector channel accepted a scalar packet")

    print("fd_keys: passed")
