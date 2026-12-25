"""Hierarchy integration tests on private Cinema 4D documents."""

import c4d
import fd_model as model


def _document():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    return doc


def _append(doc, name, position=None):
    obj = c4d.BaseObject(c4d.Onull)
    obj.SetName(name)
    if position is not None:
        obj.SetRelPos(c4d.Vector(*position))
    roots = doc.GetObjects()
    doc.InsertObject(obj, pred=roots[-1] if roots else None)
    return obj


def _names(objects):
    return [obj.GetName() for obj in objects]


def _position_matches(obj, position):
    assert (obj.GetMg().off - position).GetLength() < 1e-6


def _move_order_and_world():
    doc = _document()
    a = _append(doc, "A", (100, 50, -10))
    b = _append(doc, "B", (30, 20, 10))
    c = _append(doc, "C", (4, 8, 12))
    d = _append(doc, "D")
    old_b, old_c = b.GetMg().off, c.GetMg().off
    m = model.Model(doc)

    assert m.move_objects([b, c], a, "child")
    m.refresh()
    assert _names(a.GetChildren()) == ["B", "C"]
    _position_matches(b, old_b)
    _position_matches(c, old_c)
    assert doc.DoUndo()
    assert _names(doc.GetObjects()) == ["A", "B", "C", "D"]
    assert doc.DoRedo()
    a,d=doc.GetObjects()
    b,c=a.GetChildren()
    assert _names([b,c]) == ["B", "C"]
    _position_matches(b, old_b)
    _position_matches(c, old_c)

    # A later drop goes before existing children.
    assert m.move_objects([d], a, "child")
    assert _names(a.GetChildren()) == ["D", "B", "C"]
    assert m.move_objects([d], None, "root")
    assert _names(doc.GetObjects()) == ["A", "D"]

    assert m.move_objects([b, c], d, "before")
    m.refresh()
    assert _names(doc.GetObjects()) == ["A", "B", "C", "D"]
    assert b.GetUp() is None and c.GetUp() is None
    _position_matches(b, old_b)
    _position_matches(c, old_c)

    assert m.move_objects([b, c], d, "after")
    assert _names(doc.GetObjects()) == ["A", "D", "B", "C"]
    assert m.move_objects([b, c], None, "root")
    assert _names(doc.GetObjects()) == ["A", "D", "B", "C"]


def _ancestor_and_rejections():
    doc = _document()
    a = _append(doc, "Ancestor", (10, 0, 0))
    b = _append(doc, "Child", (20, 0, 0))
    target = _append(doc, "Target", (50, 0, 0))
    m = model.Model(doc)
    assert m.move_objects([b], a, "child")
    before = b.GetMg().off

    # A selected descendant travels with its selected ancestor.
    assert m.move_objects([a, b], target, "child")
    assert a.GetUp() == target and b.GetUp() == a
    _position_matches(b, before)
    assert not m.move_objects([a], b, "child")
    assert not m.move_objects([a], a, "before")
    assert a.GetUp() == target and b.GetUp() == a

    m.toggle(a, "lock")
    assert not m.move_objects([a], None, "root")
    assert a.GetUp() == target


def _copy_and_undo():
    doc = _document()
    a = _append(doc, "Source", (12, 34, 56))
    b = _append(doc, "Child")
    target = _append(doc, "Target", (100, 0, 0))
    m = model.Model(doc)
    assert m.move_objects([b], a, "child")
    source_uid = model.uid(a)
    target_uid = model.uid(target)
    before = a.GetMg().off
    assert m.move_objects([a], target, "child", copy=True)
    m.refresh()
    assert a.GetUp() is None and b.GetUp() == a
    copies = target.GetChildren()
    assert len(copies) == 1 and model.uid(copies[0]) != source_uid
    assert _names(copies[0].GetChildren()) == ["Child"]
    _position_matches(copies[0], before)

    assert doc.DoUndo()
    m.refresh()
    assert not m.by[target_uid].GetChildren()
    assert doc.DoRedo()
    m.refresh()
    assert len(m.by[target_uid].GetChildren()) == 1


def _targets():
    from fd_draw import Painter
    from types import SimpleNamespace
    doc = _document()
    a = _append(doc, "Parent")
    b = _append(doc, "Child")
    c = _append(doc, "Other")
    m = model.Model(doc)
    assert m.move_objects([b], a, "child")
    m.refresh()
    area = SimpleNamespace(m=m, font_h=15, divider=420, GetPixelRatio=lambda: 1)
    p = Painter(area, 1000, 480)
    p.names_end = 310
    assert p.drop_at(180,69,[c],0)[:3] == ('before',a,0)
    assert p.drop_at(180,78,[c],0)[:3] == ('child',a,0)
    assert p.drop_at(180,87,[c],0)[:3] == ('after',a,2)
    assert p.drop_at(180,98,[a],0) is None
    assert p.drop_at(140,98,[b],-47)[:3] == ('after',a,2)
    assert p.drop_at(180,160,[b],0)[0] == 'root'
    assert p.drop_at(450,78,[c],0) is None
    m.reveal('P',only=a,force=True)
    assert p.drop_at(180,98,[c],0) is None
    assert p.drop_at(180,87,[c],0)[2] == 3


def run():
    _targets()
    _move_order_and_world()
    _ancestor_and_rejections()
    _copy_and_undo()
