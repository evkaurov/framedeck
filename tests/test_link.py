"""Verify linked Scale preview, animation and undo on a private document."""

import math

import c4d
import fd_keys as keys
import fd_model as model


def _close(actual, expected):
    assert len(actual) == len(expected)
    assert all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(actual, expected)), (actual, expected)


def _key(track, frame):
    return track.GetCurve().FindKey(c4d.BaseTime(frame, 30))["key"].GetValue()


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    a = c4d.BaseObject(c4d.Ocube)
    b = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(a)
    doc.InsertObject(b)
    b.SetRelScale(c4d.Vector(1, 2, 4))

    m = model.Model(doc)
    a_id, b_id = model.uid(a), model.uid(b)
    sa, sb = m.chans(a)["S"], m.chans(b)["S"]
    assert m.scale_linked(sa) and not m.scale_linked(sb)
    _close(m.scaled_values(sa, 1, 250), [250, 250, 250])
    _close(sa.values(), [100, 100, 100])  # Preview has no scene side effects.
    _close(m.scaled_values(sb, 1, 300), [100, 300, 400])

    m.set_value(sa, 1, 150)
    _close(sa.values(), [150, 150, 150])
    assert doc.DoUndo()
    m.refresh()
    a, b = m.by[a_id], m.by[b_id]
    sa, sb = m.chans(a)["S"], m.chans(b)["S"]
    _close(sa.values(), [100, 100, 100])

    assert not m.toggle_scale(sa)
    m.set_value(sa, 2, 200)
    _close(sa.values(), [100, 100, 200])
    assert m.toggle_scale(sb)
    _close(m.scaled_values(sb, 1, 300), [150, 300, 600])
    m.set_value(sb, 1, 300)
    _close(sb.values(), [150, 300, 600])
    m.refresh()
    sa, sb = m.chans(a)["S"], m.chans(b)["S"]
    assert not m.scale_linked(sa) and m.scale_linked(sb)

    # Existing animation on all components receives a key on each component
    # at the same playhead time, and the property edit is a single Undo.
    m.toggle_keys(sb, put_only=True)
    doc.SetTime(c4d.BaseTime(10, 30))
    m.refresh()
    sb = m.chans(b)["S"]
    m.set_value(sb, 0, 300)
    _close(sb.values(), [300, 600, 1200])
    _close([_key(t, 10) for t in sb.tracks()], [3, 6, 12])
    assert doc.DoUndo()
    m.refresh()
    b = m.by[b_id]
    sb = m.chans(b)["S"]
    _close(sb.values(), [150, 300, 600])
    for track in sb.tracks():
        assert track.GetCurve().GetKeyCount() == 1

    # Only existing tracks are keyed, as with the original value editor.
    sa = m.chans(m.by[a_id])["S"]
    assert m.toggle_scale(sa)
    with model.edit(doc):
        keys.put(doc, sa.owner, sa.dids[0], 0, 1.0)
    m.set_value(sa, 0, 200)
    _close(sa.values(), [200, 200, 400])
    assert sa.tracks()[1:] == [None, None]
    assert _key(sa.tracks()[0], 10) == 2.0

    # The ratio toggle has no effect on a different property.
    p = m.chans(m.by[a_id])["P"]
    assert not m.scale_linked(p)
    _close(m.scaled_values(p, 1, 25), [0, 25, 0])

    # Cinema can normalize degenerate transforms, so test the zero-ratio
    # preview directly on an otherwise real Channel.
    sb.values = lambda: [0, 0, 0]
    _close(m.scaled_values(sb, 0, 175), [175, 175, 175])
    sb.values = lambda: [0, 100, 200]
    _close(m.scaled_values(sb, 0, 175), [175, 100, 200])
