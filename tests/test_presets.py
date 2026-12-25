"""Integration tests for FrameDeck's flat Keyframe Bezier presets in C4D."""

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


def _key(track, frame):
    found = track.GetCurve().FindKey(c4d.BaseTime(frame, 30))
    assert found is not None, frame
    return found["key"]


def _near(actual, expected, tolerance=1e-6):
    assert math.isclose(actual, expected, rel_tol=1e-6, abs_tol=tolerance), (actual, expected)


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    obj = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(obj)
    did = keys.transform("P", 0)
    frames = [0, 12, 42, 60]
    values = [0.0, 100.0, 200.0, 300.0]
    with _undo(doc):
        for frame, value in zip(frames, values):
            keys.put(doc, obj, did, frame, value)

    # Each influence is a percentage of its adjacent segment's duration.
    presets = {
        "kb_in": (100.0, 16.66667),
        "kb_in_quick": (100.0, 0.1),
        "kb_out": (16.66667, 100.0),
        "kb_out_quick": (0.1, 100.0),
        "kb_in_out": (100.0, 50.0),
        "kb_out_in": (50.0, 100.0),
    }
    for mode, (left, right) in presets.items():
        track = obj.FindCTrack(did)
        with _undo(doc):
            keys.style(doc, track, frames, "linear")
        with _undo(doc):
            assert keys.style(doc, track, [12, 12, 999], mode) == 1

        track = obj.FindCTrack(did)
        center = _key(track, 12)
        assert center.GetInterpolation() == c4d.CINTERPOLATION_SPLINE
        assert not center.GetNBit(c4d.NBIT_CKEY_AUTO)
        _near(center.GetValueLeft(), 0.0)
        _near(center.GetValueRight(), 0.0)
        _near(center.GetTimeLeft().Get(), -(12 / 30) * left / 100)
        _near(center.GetTimeRight().Get(), (30 / 30) * right / 100)
        for frame, value in zip(frames, values):
            _near(_key(track, frame).GetValue(), value)
            if frame != 12:
                assert _key(track, frame).GetInterpolation() == c4d.CINTERPOLATION_LINEAR

        # Show actual C4D evaluations for comparison with the source curve.
        samples = [(frame, round(keys.value(doc, track, frame), 4))
                   for frame in (3, 6, 9, 15, 21, 27, 36)]
        print("FrameDeck", mode, "curve samples", samples)

        doc.DoUndo()
        track = obj.FindCTrack(did)
        assert _key(track, 12).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
        _near(keys.value(doc, track, 6), 50.0, 0.05)

    track = obj.FindCTrack(did)
    with _undo(doc):
        assert keys.style(doc, track, [12, 42], "kb_in_out") == 2
    for frame, before, after in ((12, 12, 30), (42, 30, 18)):
        key = _key(track, frame)
        _near(key.GetTimeLeft().Get(), -before / 30)
        _near(key.GetTimeRight().Get(), (after / 30) * 0.5)
        _near(key.GetValueLeft(), 0.0)
        _near(key.GetValueRight(), 0.0)
    assert _key(track, 0).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    assert _key(track, 60).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    doc.DoUndo()
    track = obj.FindCTrack(did)
    assert _key(track, 12).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    assert _key(track, 42).GetInterpolation() == c4d.CINTERPOLATION_LINEAR

    track = obj.FindCTrack(did)
    with _undo(doc):
        keys.style(doc, track, [12], "hold")
    _near(keys.value(doc, track, 41), 100.0, 0.05)
    assert _key(track, 0).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    doc.DoUndo()
    track = obj.FindCTrack(did)
    assert _key(track, 12).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    _near(keys.value(doc, track, 27), 150.0, 0.05)
    # A single linear predecessor masks incoming ease in Cinema. Select
    # both endpoints to exercise both influences on the same segment.
    samples = {}
    for mode in presets:
        track = obj.FindCTrack(did)
        with _undo(doc):
            keys.style(doc, track, [12, 42], mode)
        samples[mode] = tuple(round(keys.value(doc, track, f), 3)
                              for f in (15, 21, 27, 33, 39))
        print(mode, samples[mode])
        doc.DoUndo()
    assert len(set(samples.values())) == 6
    print("fd_keys presets: passed")
