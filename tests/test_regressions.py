"""Panel events and native visibility tracks on independent Cinema 4D documents."""
import c4d as c
import fd_draw
import fd_keys
import fd_model as model
import fd_panel
import fd_range as ranges
import fd_shortcuts
from test_draw import _Area
from test_model import _document, _append
from test_range import _add_track, _apply, _key_frames, _sample_modes


def _visibility(doc, obj, axis, pairs):
    did = c.DescID(c.DescLevel(axis, c.DTYPE_LONG, 0))
    return _add_track(doc, obj, did, pairs, c.CINTERPOLATION_STEP)


def empty_track():
    for axis in (c.ID_BASEOBJECT_VISIBILITY_EDITOR, c.ID_BASEOBJECT_VISIBILITY_RENDER):
        doc = _document()
        obj = _append(doc, 'Empty track')
        _visibility(doc, obj, axis, [])
        _apply(doc, ranges.shift, obj, 10)

        def check():
            obj = doc.GetFirstObject()
            assert ranges.span(doc, obj) == (10, 110), ranges.segments(doc, obj)
            assert sorted(ranges.is_gate(t) for t in obj.GetCTracks()) == [False, True]
            for t in obj.GetCTracks():
                assert _key_frames(doc, t) == [9, 10, 111]
            assert _sample_modes(doc, obj, 9) == ranges.OFF
            assert _sample_modes(doc, obj, 10) == ranges.DEFAULT
            assert _sample_modes(doc, obj, 111) == ranges.OFF

        check()
        assert doc.DoUndo()
        tracks = doc.GetFirstObject().GetCTracks()
        assert len(tracks) == 1 and not _key_frames(doc, tracks[0])
        assert doc.DoRedo()
        check()


def before_first_key():
    for frame in (5, 10):
        doc = _document()
        obj = _append(doc, 'Native visibility')
        _visibility(doc, obj, c.ID_BASEOBJECT_VISIBILITY_EDITOR,
                    [(10, c.MODE_ON), (20, c.MODE_OFF)])
        original = _sample_modes(doc, obj, 0)
        assert original == (c.MODE_ON, c.MODE_UNDEF)
        _apply(doc, ranges.transition, obj, frame, False)
        for f in (0, frame-1):
            assert _sample_modes(doc, obj, f) == original, (f, ranges.native(obj))
        assert _sample_modes(doc, obj, frame) == ranges.OFF
        assert doc.DoUndo()
        assert _sample_modes(doc, doc.GetFirstObject(), frame) == original
        assert doc.DoRedo()
        assert _sample_modes(doc, doc.GetFirstObject(), frame-1) == original
        assert _sample_modes(doc, doc.GetFirstObject(), frame) == ranges.OFF


def retained_keys():
    doc = _document()
    obj = _append(doc, 'Repeated native keys')
    t = _visibility(doc, obj, c.ID_BASEOBJECT_VISIBILITY_EDITOR,
                    [(10, c.MODE_ON), (15, c.MODE_ON), (20, c.MODE_OFF), (30, c.MODE_ON)])
    expected = [_sample_modes(doc, obj, f) for f in range(5, 41)]
    _apply(doc, ranges.trim, obj, 5, 40)
    assert {10, 15, 20, 30} <= set(_key_frames(doc, t)), _key_frames(doc, t)
    assert [_sample_modes(doc, obj, f) for f in range(5, 41)] == expected
    _apply(doc, ranges.trim, obj, 0, 60)
    assert ranges.span(doc, obj) == (0, 60)
    assert all(_sample_modes(doc, obj, f) != ranges.OFF for f in range(61))
    assert _sample_modes(doc, obj, 61) == ranges.OFF


def _scene():
    doc = _document()
    for name in ('First', 'Second'):
        obj = _append(doc, name)
        with model.edit(doc):
            for f, v in ((0, 0), (20, 50), (40, 10)):
                fd_keys.put(doc, obj, fd_keys.transform('P', 0), f, v)
    m = model.Model(doc)
    m.reveal('P')
    m.select(m.obs[0])
    a = _Area(m, 1, False, True)
    a.p = fd_draw.Painter(a, 1100, 400)
    a.p.draw()
    a.drag = lambda msg, update: (0, 0)
    return a, [m.chans(o)['P'] for o in m.obs]


def _mouse(area, op, ch, shift=False):
    msg = c.BaseContainer()
    msg.SetInt32(c.BFM_INPUT_CHANNEL, c.BFM_INPUT_MOUSELEFT)
    args = (ch, {(*ch.id, 0, 20)}) if op == 'key' else (ch,)
    fd_panel.Area.mouse(area, msg, op, args, 0, 0, shift, False, False)


def shift_select():
    for op in ('key', 'channel'):
        a, (first, second) = _scene()
        _mouse(a, op, first)
        _mouse(a, op, second, True)
        assert a.m.active() == a.m.obs, op
        expected = a.m.all_keys(first) | a.m.all_keys(second)
        if op == 'key':
            expected = {ref for ref in expected if ref[-1] == 20}
        assert a.m.selected == expected, (op, a.m.selected)
        _mouse(a, op, second)
        assert a.m.selected == {ref for ref in expected if ref[0] == second.id[0]}


def native_selection():
    a, (first, second) = _scene()
    m = a.m
    _mouse(a, 'key', first)
    m.refresh()
    assert m.selected
    # An Object Manager selection must release the previous object's keys.
    m.d.SetActiveObject(second.o, c.SELECTION_NEW)
    m.refresh()
    assert not m.selected and not m.focus and m.active() == [second.o]
    m.change_keys('move', 1)
    assert sorted(first.frames(m.fps)) == [0, 20, 40]
    # A marquee can intentionally select keys across unselected layers.
    m.selected = m.all_keys(first) | m.all_keys(second)
    m.refresh()
    assert len(m.selected) == 6


def hidden_anchor():
    a, (first, second) = _scene()
    m = a.m
    m.query = 'seCONd'
    m.refresh()
    assert [o for o, ch in m.rows if ch is None] == [second.o]
    m.select(second.o, shift=True)
    assert m.active() == [second.o]


def russian_shortcut():
    # Cinema 4D 2027 sends the physical U channel and the localized text.
    a, (first, _) = _scene()
    msg = c.BaseContainer(c.BFM_INPUT)
    msg.SetInt32(c.BFM_INPUT_CHANNEL, ord('U'))
    msg.SetString(c.BFM_INPUT_ASC, 'г')
    assert fd_panel.keyname(msg) == 'U'
    assert fd_shortcuts.handle(a, fd_panel.keyname(msg))
    assert not a.m.opened(first.o)
    assert msg.GetString(c.BFM_INPUT_ASC) == 'г'


def animated_tags():
    doc = _document()
    obj = _append(doc, 'Object')
    did = c.DescID(c.DescLevel(c.TEXTURETAG_OFFSETX, c.DTYPE_REAL, 0))
    with model.edit(doc):
        for value in (0.5, 0.7):
            tag = obj.MakeTag(c.Ttexture)
            tag.SetName('Тест • Tag')
            fd_keys.put(doc, tag, did, 12, value)
    m = model.Model(doc)
    m.query = 'тЕст'
    m.refresh()
    channels = [ch for _, ch in m.rows if ch]
    assert len(channels) == 2 and channels[0].id != channels[1].id
    first, second = channels
    m.selected = m.all_keys(first)
    m.refresh()
    m.change_keys('move', 3)
    assert sorted(first.frames(m.fps)) == [15]
    assert sorted(second.frames(m.fps)) == [12]
    assert doc.DoUndo()
    m.refresh()
    assert [sorted(ch.frames(m.fps)) for _, ch in m.rows if ch] == [[12], [12]]
    m.query = ''
    m.reveal('U')
    assert {ch.id for _, ch in m.rows if ch} == {first.id, second.id}


def graph_undo():
    a, (ch, _) = _scene()
    m = a.m
    m.graph = True
    m.focus = ch.id
    a.p = fd_draw.Painter(a, 1100, 400)
    a.p.draw()
    def drag(msg, update):
        dx, dy = 5*a.p.scale, -30*a.p.graph_scale
        update(dx, dy)
        return dx, dy
    a.drag = drag
    a.nearest = lambda f, shift: round(f)
    def check(frame, value):
        m.refresh()
        t = m.chans(m.obs[0])['P'].tracks()[0]
        frames = model.track_frames(t, m.fps)
        assert sorted(frames) == [0, frame, 40], sorted(frames)
        assert abs(frames[frame].GetValue()-value) < .001
    _mouse(a, 'key', ch)
    check(25, 80)
    assert m.d.DoUndo()
    check(20, 50)
    assert m.d.DoRedo()
    check(25, 80)


def small_graph():
    a, (ch, _) = _scene()
    a.m.graph = True
    a.m.focus = ch.id
    for a.ratio in (1, 1.5, 2):
        for a.m.speed in (False, True):
            p = fd_draw.Painter(a, 440, 155)
            p.draw()
            assert len(p.dots) == 3 and p.graph_scale > 0, (a.ratio, len(p.dots))
            assert all(p.top <= y < p.bottom for x, y, refs in p.dots)


CASES = (empty_track, before_first_key, retained_keys, shift_select, graph_undo,
         small_graph, native_selection, hidden_anchor, animated_tags, russian_shortcut)


def run():
    for case in CASES:
        case()
        print('PASS', case.__name__)
