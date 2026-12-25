"""Colour sources, frozen properties and marker moves on private documents."""
import c4d
import fd_keys as keys
import fd_model as model


def _scene(*types):
    doc = c4d.documents.BaseDocument()
    doc.SetFps(25)
    doc.SetMaxTime(c4d.BaseTime(100, 25))
    objects = []
    for kind in types:
        obj = c4d.BaseObject(kind)
        doc.InsertObject(obj, pred=objects[-1] if objects else None)
        objects.append(obj)
    return doc, objects


def _layer(doc, name, color, parent=None):
    layer = c4d.documents.LayerObject()
    layer.SetName(name)
    layer[c4d.ID_LAYER_COLOR] = c4d.Vector(*color)
    if parent:
        layer.InsertUnder(parent)
    else:
        layer.InsertUnder(doc.GetLayerObjectRoot())
    return layer


def _default_labels():
    expected = [(c4d.Ocamera, 4), (c4d.Olight, 2), (c4d.Onull, 1), (c4d.Ocube, 8), (c4d.Osphere, 8),
                (c4d.Opolygon, 3), (c4d.Osplinecircle, 9), (c4d.Osplinetext, 6), (c4d.Obend, 5),
                (c4d.Oextrude, 15), (c4d.Osds, 15), (c4d.Osky, 14), (c4d.Ofloor, 14)]
    doc, objects = _scene(*[kind for kind, _ in expected])
    for obj, (_, label) in zip(objects, expected):
        assert model.label(obj) == label, (obj.GetTypeName(), model.label(obj), label)


def _both_systems_are_independent():
    doc, (a, b) = _scene(c4d.Ocube, c4d.Ocamera)
    blue = _layer(doc, 'Blue', (0, 0, 1))
    child = _layer(doc, 'Child', (0, 1, 0), blue)
    other = c4d.documents.BaseDocument()
    grey = _layer(other, 'Grey', (.5, .5, .5))
    for mode, shown in ((c4d.DOCUMENT_COLOR_MANAGEMENT_OCIO, 0xBCBCBC), (c4d.DOCUMENT_COLOR_MANAGEMENT_BASIC, 0x808080)):
        doc[c4d.DOCUMENT_COLOR_MANAGEMENT] = mode
        assert model.layer_color(doc, grey) == shown, (mode, hex(model.layer_color(doc, grey)))
    count = len(list(model.layers(doc)))
    assert [(x.GetName(), depth) for x, depth in model.layers(doc)] == [('Blue', 0), ('Child', 1)]
    assert model.object_color(doc, a, False) == model.COLORS[0]
    model.assign_layer(doc, [a, b], child)
    assert a.GetLayerObject(doc) == b.GetLayerObject(doc) == child
    assert model.object_color(doc, a, False) == 0x00FF00
    # A Layer Manager edit is visible at once.
    child[c4d.ID_LAYER_COLOR] = c4d.Vector(1, 0, 0)
    assert model.object_color(doc, a, False) == 0xFF0000
    # A manual label leaves the Cinema layer alone, and the reverse.
    with model.edit(doc):
        model.setflag(doc, a, model.LABEL, 11)
    assert a.GetLayerObject(doc) == child
    assert model.object_color(doc, a, True) == model.COLORS[11]
    assert model.object_color(doc, b, True) == model.COLORS[4]
    model.assign_layer(doc, [a], None)
    assert a.GetLayerObject(doc) is None and b.GetLayerObject(doc) == child
    assert model.label(a) == 11
    assert len(list(model.layers(doc))) == count
    # Each step is one undo.
    assert doc.DoUndo()
    a = doc.GetFirstObject()
    assert a.GetLayerObject(doc) == child and model.label(a) == 11
    assert doc.DoUndo()
    assert model.label(doc.GetFirstObject()) == 8
    assert doc.DoUndo()
    assert all(o.GetLayerObject(doc) is None for o in doc.GetObjects())


def _label_survives_copy_and_reset():
    doc, (a,) = _scene(c4d.Onull)
    with model.edit(doc):
        model.setflag(doc, a, model.LABEL, 0)
    assert model.label(a) == 0 and model.label(a.GetClone()) == 0
    with model.edit(doc):
        model.setflag(doc, a, model.LABEL, None)
    assert model.label(a) == 1


def _frozen_rows_need_keys():
    doc, (a, b) = _scene(c4d.Ocube, c4d.Ocube)
    m = model.Model(doc)
    groups = lambda obj: {ch.group for o, ch in m.rows if o == obj and ch}
    a.SetFrozenPos(c4d.Vector(10, 20, 30))
    a.SetFrozenScale(c4d.Vector(2, 2, 2))
    # An empty track is not animation.
    a.InsertTrackSorted(c4d.CTrack(a, keys.transform('FR', 0)))
    m.refresh()
    for command in ('ALL', 'U', 'UU'):
        m.reveal(command, force=True)
        assert not groups(a) & set(model.FROZEN), (command, groups(a))
    m.reveal('P', force=True)
    assert not m.reveal('A') and groups(a) == groups(b) == {'P'}
    m.query = 'frozen'
    m.refresh()
    assert not m.rows
    for group in model.FROZEN:
        m.toggle_keys(m.chans(a)[group])
        m.refresh()
        assert [ch.group for _, ch in m.rows if ch] == [group]
        m.toggle_keys(m.chans(a)[group])
        m.refresh()
        assert not m.rows
    m.query = ''
    m.toggle_keys(m.chans(a)['FS'])
    m.refresh()
    assert m.chans(a)['FS'].values() == [200, 200, 200]
    m.reveal('U', force=True)
    assert groups(a) == {'FS'} and not groups(b)
    m.toggle_keys(m.chans(a)['A'])
    m.refresh()
    assert m.reveal('A') and groups(a) == {'A'}
    assert m.focus == (model.uid(a), 'A')
    assert not m.opened(b)


def _marker_move_is_one_undo():
    doc, _ = _scene()
    m = model.Model(doc)
    m.now = 10
    m.marker('Intro')
    m.refresh()
    m.move_marker(m.markers[0][1], 37)
    m.refresh()
    assert [(f, x.GetName()) for f, x in m.markers] == [(37, 'Intro')]
    assert doc.DoUndo()
    m.refresh()
    assert [(f, x.GetName()) for f, x in m.markers] == [(10, 'Intro')]


def _old_scenes_keep_their_labels():
    import fd_range as ranges
    doc, (cube,) = _scene(c4d.Ocube)
    current = ranges.METADATA_ID
    try:
        ranges.METADATA_ID = ranges.OLD_ID
        with model.edit(doc): model.setflag(doc, cube, model.LABEL, 9)
        ranges.METADATA_ID = 1234567
        assert model.label(cube) == 9
        with model.edit(doc): model.setflag(doc, cube, model.SHY, True)
        assert model.label(cube) == 9 and model.flag(cube, model.SHY)
        assert cube.GetDataInstance().GetData(ranges.OLD_ID) is None
        assert doc.DoUndo() and model.label(cube) == 9 and not model.flag(cube, model.SHY)
    finally:
        ranges.METADATA_ID = current


def run():
    _old_scenes_keep_their_labels()
    _default_labels()
    _both_systems_are_independent()
    _label_survives_copy_and_reset()
    _frozen_rows_need_keys()
    _marker_move_is_one_undo()
    print('Colour, frozen and marker tests passed')
