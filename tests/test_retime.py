"""Retime integration tests in an isolated Cinema document."""

import math
import c4d
import fd_keys as keys
import fd_model as model
import fd_retime


def _near(a, b):
    assert math.isclose(a, b, abs_tol=1e-6), (a, b)


def _frames(track):
    curve = track.GetCurve()
    return [model.at(curve.GetKey(i).GetTime(), 30) for i in range(curve.GetKeyCount())]


def _key(track, frame):
    return model.track_frames(track, 30)[frame]


def _handles(key):
    return (key.GetTimeLeft().Get(), key.GetTimeRight().Get(),
            key.GetValueLeft(), key.GetValueRight())


def _select(m, ch, x, y):
    m.selected = {(*ch.id, axis, frame) for axis, frames in enumerate((x, y)) for frame in frames}


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    doc.SetMaxTime(c4d.BaseTime(120, 30))
    obj = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(obj)
    x, y = keys.transform("P", 0), keys.transform("P", 1)
    with model.edit(doc):
        xt = keys.put(doc, obj, x, 10, 0)
        keys.put(doc, obj, x, 20, 100)
        keys.put(doc, obj, x, 30, 300)
        keys.put(doc, obj, x, 60, 600)
        yt = keys.put(doc, obj, y, 15, 20)
        keys.put(doc, obj, y, 25, 120)
        keys.put(doc, obj, y, 40, 400)
        keys.style(doc, xt, [10, 30], "ease")
        keys.style(doc, xt, [20], "in")
        keys.style(doc, yt, [15], "linear")
        keys.style(doc, yt, [25], "hold")

    m = model.Model(doc)
    ch = m.chans(obj)["P"]
    _select(m, ch, [10, 20, 30], [15, 25])
    original_selection = m.selected.copy()
    before = _handles(_key(xt, 20))

    # One target is occupied on Y: reject the entire multi-track operation.
    try:
        fd_retime.retime(m, 2.0)
    except ValueError:
        pass
    else:
        raise AssertionError("Occupied destination accepted")
    assert _frames(xt) == [10, 20, 30, 60]
    assert _frames(yt) == [15, 25, 40]
    assert m.selected == original_selection

    with model.edit(doc):
        keys.erase(doc, yt, [40])

    assert fd_retime.retime(m, 2.0) == 5
    assert _frames(xt) == [10, 30, 50, 60]
    assert _frames(yt) == [20, 40]
    _near(_key(xt, 30).GetValue(), 100)
    after = _handles(_key(xt, 30))
    for a, b in zip(after, (before[0] * 2, before[1] * 2, before[2], before[3])):
        _near(a, b)
    assert keys.key_style(_key(xt, 30)) == "in"
    assert m.selected == {(*ch.id, i, f) for i, frames in enumerate(([10, 30, 50], [20, 40])) for f in frames}

    assert fd_retime.retime(m, 0.5) == 5
    assert _frames(xt) == [10, 20, 30, 60]
    assert _frames(yt) == [15, 25]
    for a, b in zip(_handles(_key(xt, 20)), before):
        _near(a, b)

    # Reflect both time and handle sides while preserving the value offsets.
    old_first = _handles(_key(xt, 10))
    old_last = _handles(_key(xt, 30))
    assert fd_retime.retime(m, -1.0) == 5
    assert _frames(xt) == [10, 20, 30, 60]
    assert _frames(yt) == [15, 25]
    assert [_key(xt, frame).GetValue() for frame in (10, 20, 30, 60)] == [300, 100, 0, 600]
    for current, old in ((20, before), (10, old_last), (30, old_first)):
        expected = (-old[1], -old[0], old[3], old[2])
        for a, b in zip(_handles(_key(xt, current)), expected):
            _near(a, b)
    assert keys.key_style(_key(xt, 20)) == "out"
    assert [_key(yt, frame).GetValue() for frame in (15, 25)] == [120, 20]
    assert _key(yt, 15).GetInterpolation() == c4d.CINTERPOLATION_LINEAR
    assert _key(yt, 25).GetInterpolation() == c4d.CINTERPOLATION_STEP

    assert doc.DoUndo()
    m.refresh()
    obj = m.obs[0]
    ch = m.chans(obj)["P"]
    xt, yt, _ = ch.tracks()
    assert [_key(xt, f).GetValue() for f in (10, 20, 30)] == [0, 100, 300]
    assert [_key(yt, f).GetValue() for f in (15, 25)] == [20, 120]
    for a, b in zip(_handles(_key(xt, 20)), before):
        _near(a, b)

    _select(m, ch, [10, 20, 30], [15, 25])
    assert fd_retime.retime(m, 0.5) == 5
    assert _frames(xt) == [10, 15, 20, 60]
    assert _frames(yt) == [12.5, 17.5]
    _near(_key(yt, 12.5).GetValue(), 20)
    assert (*ch.id, 1, 12.5) in m.selected
    assert doc.DoUndo()
    m.refresh()
    xt, yt, _ = m.chans(m.obs[0])["P"].tracks()
    assert _frames(xt) == [10, 20, 30, 60] and _frames(yt) == [15, 25]
