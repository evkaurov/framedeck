"""Integration tests for the FrameDeck document model on private documents."""

import math

import c4d
import fd_keys as keys
import fd_model as model
import fd_range as ranges


def _document():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    doc.SetMinTime(c4d.BaseTime(0, 30))
    doc.SetMaxTime(c4d.BaseTime(100, 30))
    doc.SetLoopMinTime(c4d.BaseTime(0, 30))
    doc.SetLoopMaxTime(c4d.BaseTime(100, 30))
    return doc


def _append(doc, name, type_id=c4d.Ocube):
    obj = c4d.BaseObject(type_id)
    obj.SetName(name)
    roots = doc.GetObjects()
    doc.InsertObject(obj, pred=roots[-1] if roots else None)
    return obj


def _near(actual, expected, tolerance=1e-6):
    assert math.isclose(actual, expected, abs_tol=tolerance), (actual, expected)


def _at(m, frame):
    # Set time on the private document without asking Cinema to draw a view.
    m.d.SetTime(c4d.BaseTime(frame, m.fps))
    m.refresh()


def _groups(m, obj):
    return {ch.group for o, ch in m.rows if o == obj and ch is not None}


def _channel(m, obj, group):
    return m.chans(obj)[group]


def _frames(m, obj, group, axis=0):
    tr = _channel(m, obj, group).tracks()[axis]
    return model.track_frames(tr, m.fps)


def _position(m, obj, frame, number):
    _at(m, frame)
    ch = _channel(m, obj, "P")
    m.set_value(ch, 0, number)
    m.toggle_keys(ch, put_only=True)


def _assert_blocked(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Expected a ValueError")


def _selection_and_properties():
    doc = _document()
    a = _append(doc, "First")
    b = _append(doc, "Second", c4d.Onull)
    z = _append(doc, "Third")
    m = model.Model(doc)
    assert m.obs == [a, b, z]
    assert m.rows == [(a, None), (b, None), (z, None)]
    assert m.active() == []

    m.select(a)
    assert m.active() == [a]
    m.select(z, shift=True)
    assert m.active() == [a, b, z]
    m.select(b, ctrl=True)
    assert m.active() == [a, z]
    m.select(a)
    assert m.active() == [a]

    m.reveal("P")
    assert _groups(m, a) == {"P"}
    m.reveal("R", add=True)
    assert _groups(m, a) == {"P", "R"}
    m.reveal("R", add=True)
    assert _groups(m, a) == {"P"}
    m.reveal("P")
    assert _groups(m, a) == set()
    m.reveal("ALL")
    assert _groups(m, a) == {"P", "R", "S", "T"}  # Frozen values need keys.
    assert _groups(m, b) == set()

    p, r, s, t = [_channel(m, a, g) for g in ("P", "R", "S", "T")]
    assert t.owner is None and a.GetTag(c4d.Tdisplay) is None
    assert s.values() == [100.0, 100.0, 100.0]
    assert t.values() == [100.0]
    m.set_value(p, 0, 47.0)
    _near(a[keys.transform("P", 0)], 47.0)
    m.set_value(r, 1, 90.0)
    _near(a[keys.transform("R", 1)], math.pi / 2)
    _near(r.values()[1], 90.0)
    m.set_value(s, 2, 150.0)
    _near(a[keys.transform("S", 2)], 1.5)
    _near(s.values()[2], 150.0)
    m.set_value(t, 0, 37.0)
    disp = a.GetTag(c4d.Tdisplay)
    assert disp is not None and t.owner == disp
    assert disp[c4d.DISPLAYTAG_AFFECT_VISIBILITY]
    _near(disp[c4d.DISPLAYTAG_VISIBILITY], 0.37)
    m.set_value(t, 0, 140.0)
    _near(t.values()[0], 100.0)
    m.set_value(t, 0, 25.0)
    assert all(not any(ch.tracks()) for ch in (p, r, s, t))

    m.reveal("UU", force=True)
    assert {"P", "R", "S", "T"} <= _groups(m, a)
    assert "A" not in _groups(m, a)
    m.query = "Second"
    m.refresh()
    assert [o for o, ch in m.rows if ch is None] == [b]
    m.query = "rotation"
    m.refresh()
    assert _groups(m, a) == _groups(m, b) == _groups(m, z) == {"R"}
    m.query = ""
    m.refresh()

    assert model.label(a) == 8 and model.label(b) == 1
    with model.edit(doc):
        model.setflag(doc, a, model.LABEL, 11)
    assert model.label(a) == 11

    m.toggle(b, "shy")
    assert model.flag(b, model.SHY)
    m.hide = True
    m.refresh()
    assert all(o != b for o, _ in m.rows)
    m.hide = False
    m.refresh()
    assert (b, None) in m.rows
    m.toggle(b, "shy")
    assert not model.flag(b, model.SHY)

    m.select(b)
    m.toggle(b, "lock")
    m.refresh()
    assert model.flag(b, model.LOCK) and b not in m.active()
    before = b[keys.transform("P", 0)]
    m.set_value(_channel(m, b, "P"), 0, 500.0)
    m.toggle_keys(_channel(m, b, "P"))
    _near(b[keys.transform("P", 0)], before)
    assert _frames(m, b, "P") == {}
    m.select(b)
    assert b not in m.active()
    m.toggle(b, "lock")
    m.select(b)
    assert m.active() == [b]


def _keys_and_clipboard():
    doc = _document()
    a = _append(doc, "Source")
    b = _append(doc, "Destination")
    m = model.Model(doc)
    m.select(a)
    _position(m, a, 10, 5.0)
    _position(m, a, 20, 100.0)
    assert set(_frames(m, a, "P")) == {10, 20}
    assert _frames(m, a, "P")[20].GetValue() == 100.0
    m.reveal("U")
    assert _groups(m, a) == {"P"}
    p = _channel(m, a, "P")
    assert len(m.all_keys(p)) == 6  # Two frames across all three axes.

    # Select a subset of one axis and change only those keys.
    m.selected = {(*p.id, 0, 10.0), (*p.id, 0, 20.0)}
    m.change_keys("ease")
    assert all(keys.key_style(k) == "ease" for k in _frames(m, a, "P").values())
    assert len(m.selection()) == 1
    m.selected = {(*p.id, 0, 10.0)}
    _assert_blocked(lambda: m.change_keys("move", 10))
    assert set(_frames(m, a, "P")) == {10, 20}
    m.change_keys("move", 15)
    assert set(_frames(m, a, "P")) == {20, 25}
    assert m.selected == {(*p.id, 0, 25.0)}
    _near(_frames(m, a, "P")[25].GetValue(), 5.0)
    assert set(_frames(m, a, "P", 1)) == {10, 20}

    m.selected = {(*p.id, 0, 20.0), (*p.id, 0, 25.0)}
    m.change_keys("copy")
    m.select(b)
    _at(m, 40)
    m.paste()
    m.refresh()
    assert set(_frames(m, b, "P")) == {40, 45}
    _near(_frames(m, b, "P")[40].GetValue(), 100.0)
    _near(_frames(m, b, "P")[45].GetValue(), 5.0)
    assert all(keys.key_style(k) == "ease" for k in _frames(m, b, "P").values())
    assert _frames(m, b, "P", 1) == {}
    assert "P" in _groups(m, b)
    assert m.selected == {(*_channel(m, b, "P").id, 0, f) for f in (40.0, 45.0)}

    m.change_keys("cut")
    assert _frames(m, b, "P") == {} and not m.selected
    _at(m, 70)
    m.paste()
    assert set(_frames(m, b, "P")) == {70, 75}
    m.change_keys("delete")
    assert _frames(m, b, "P") == {}

    # A group button adds/deletes all three keys at the playhead, without
    # invoking the stopwatch's destructive-confirmation dialog.
    _at(m, 30)
    p = _channel(m, b, "P")
    m.toggle_keys(p)
    assert all(set(_frames(m, b, "P", axis)) == {30} for axis in range(3))
    m.toggle_keys(p)
    assert all(_frames(m, b, "P", axis) == {} for axis in range(3))

    _at(m, 55)
    t = _channel(m, b, "T")
    m.set_value(t, 0, 45.0)
    m.toggle_keys(t)
    _near(_frames(m, b, "T")[55].GetValue(), 0.45)
    assert set(_frames(m, a, "P")) == {20, 25}


def _hierarchy_and_visibility():
    doc = _document()
    a = _append(doc, "Parent", c4d.Onull)
    b = _append(doc, "Child")
    c = _append(doc, "Already muted")
    d = _append(doc, "Other")
    a.SetRelPos(c4d.Vector(100.0, 50.0, -10.0))
    b.SetRelPos(c4d.Vector(30.0, 20.0, 10.0))
    m = model.Model(doc)
    before = b.GetMg()
    m.parent(b, a)
    m.refresh()
    assert b.GetUp() == a
    assert (b.GetMg().off - before.off).GetLength() < 1e-6
    m.parent(a, b)  # Cycle must be ignored.
    assert a.GetUp() is None and b.GetUp() == a

    m.toggle(c, "eye")
    assert ranges.muted(c)
    m.toggle(b, "solo")
    assert model.flag(b, model.SOLO)
    assert not ranges.muted(a) and not ranges.muted(b)
    assert ranges.muted(c) and ranges.muted(d)
    assert model.flag(c, model.FORCED) and model.flag(d, model.FORCED)
    m.toggle(d, "eye")  # Solo-forced mute cannot be independently changed.
    assert ranges.muted(d)
    m.toggle(b, "solo")
    assert ranges.muted(c) and not ranges.muted(d)
    assert not model.flag(d, model.FORCED)

    m.toggle(a, "solo")
    assert not ranges.muted(b)  # Solo includes descendants.
    assert ranges.muted(d)
    m.toggle(a, "solo")
    m.toggle(c, "eye")
    assert not ranges.muted(c)

    m.parent(b, None)
    m.refresh()
    assert b.GetUp() is None
    assert (b.GetMg().off - before.off).GetLength() < 1e-6


def _markers_spans_and_undo():
    doc = _document()
    a = _append(doc, "Layer")
    m = model.Model(doc)
    m.select(a)
    _at(m, 18)
    m.marker("Beat")
    m.refresh()
    assert len(m.markers) == 1 and m.markers[0][0] == 18
    assert m.markers[0][1].GetName() == "Beat"
    m.workarea(12, 80)
    assert m.work == (12, 80)
    assert doc.GetLoopMinTime().GetFrame(30) == 12
    assert doc.GetLoopMaxTime().GetFrame(30) == 80

    _position(m, a, 10, 10.0)
    _position(m, a, 30, 40.0)
    m.bars("in", 10, obs=[a])
    m.bars("out", 50, obs=[a])
    assert ranges.span(doc, a) == (10, 50)
    m.bars("shift", 5, obs=[a])
    # The object follows its moved keys at once, without a change of time.
    curve = a.FindCTrack(keys.transform("P", 0)).GetCurve()
    _near(a.GetRelPos().x, curve.GetValue(doc.GetTime(), 30))
    m.refresh()
    assert ranges.span(doc, a) == (15, 55)
    assert set(_frames(m, a, "P")) == {15, 35}
    _near(_frames(m, a, "P")[15].GetValue(), 10.0)
    _near(_frames(m, a, "P")[35].GetValue(), 40.0)
    assert set(m.chans(a)) == {"A", "FS", "FR", "P", "R", "S", "T"}  # Gates hidden.

    # Split the selected object into two adjacent visibility spans, preserving
    # its complete animation on each half. The split is a single undo action.
    _at(m, 30)
    m.select(a)
    original_uid = model.uid(a)
    m.duplicate(split=True)
    m.refresh()
    assert len(m.obs) == 2
    clone = next(o for o in m.obs if model.uid(o) != original_uid)
    assert m.active() == [clone]
    assert ranges.span(doc, m.by[original_uid]) == (15, 29)
    assert ranges.span(doc, clone) == (30, 55)
    assert set(_frames(m, clone, "P")) == {15, 35}
    assert set(_frames(m, m.by[original_uid], "P")) == {15, 35}

    assert doc.DoUndo()
    m.refresh()
    assert len(m.obs) == 1 and original_uid in m.by
    a = m.by[original_uid]
    assert ranges.span(doc, a) == (15, 55)
    assert set(_frames(m, a, "P")) == {15, 35}

    # A simple nonanimated property edit also round-trips through undo/redo.
    r = _channel(m, a, "R")
    _near(r.values()[0], 0.0)
    m.set_value(r, 0, 60.0)
    _near(r.values()[0], 60.0)
    assert doc.DoUndo()
    m.refresh()
    _near(_channel(m, m.by[original_uid], "R").values()[0], 0.0)
    assert doc.DoRedo()
    m.refresh()
    _near(_channel(m, m.by[original_uid], "R").values()[0], 60.0)


def run():
    _selection_and_properties()
    _keys_and_clipboard()
    _hierarchy_and_visibility()
    _markers_spans_and_undo()
