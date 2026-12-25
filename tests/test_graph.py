"""Graph Editor: handles match the curve, and dragging works on a copy."""
import math
import c4d
import fd_draw
import fd_keys as keys
import fd_model as model
from test_draw import _Area

FPS = 30


def _slope(curve, frame):
    a, b = (curve.GetValue(c4d.BaseTime(frame*1000+d, FPS*1000), FPS) for d in (-20, 20))
    return (b-a)/(.04/FPS)


def _drawn(area):
    painter = fd_draw.Painter(area, 1384, 420, [])
    painter.draw()
    return painter


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(FPS)
    doc.SetMaxTime(c4d.BaseTime(100, FPS))
    cube = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(cube)
    did = keys.transform('P', 1)
    frames = [0, 20, 40, 60]
    for frame, value in zip(frames, (0, 50, -40, 10)):
        track = keys.put(doc, cube, did, frame, value)
    keys.style(doc, track, frames, 'auto')
    curve = track.GetCurve()
    for index, frame in enumerate(frames[1:-1], 1):
        for seconds, value in keys.handles(curve, index).values():
            assert abs(value/seconds-_slope(curve, frame)) < 3, (frame, value/seconds, _slope(curve, frame))

    # Dragging draws a copy. The scene keeps its keys until the drop.
    m = model.Model(doc)
    m.select(cube)
    m.reveal('P')
    m.graph = True
    area = _Area(m, 1, False, True)
    ch = next(ch for _, ch in m.rows if ch)
    axis = next(i for i, t in enumerate(ch.tracks()) if t)
    m.focus = ch.id
    m.selected = {(*ch.id, axis, 20)}
    area.graph_range = _drawn(area).graph_range
    before = _drawn(area).dots
    area.curves = m.moved_curves(5, 30)
    moved = _drawn(area).dots
    find = lambda dots: next((x, y) for x, y, refs in dots if (*ch.id, axis, 20) in refs)
    assert find(moved)[0] > find(before)[0] and find(moved)[1] < find(before)[1]
    assert sorted(ch.frames(FPS)) == frames and curve.GetKey(1).GetValue() == 50
    assert m.moved_curves(20, 0) == {} # Another key is already there.

    # One handle moves. The other one stays where it was seen.
    left = keys.handles(curve, 1)['Left']
    keys.set_handle(track, 20, 'Right', 8, 25, FPS)
    now = keys.handles(track.GetCurve(), 1)
    assert math.isclose(now['Right'][0], 8/FPS, abs_tol=1e-4) and math.isclose(now['Right'][1], 25, abs_tol=1e-4)
    assert all(math.isclose(a, b, abs_tol=1e-3) for a, b in zip(now['Left'], left)), (now['Left'], left)
    assert not track.GetCurve().GetKey(1).GetNBit(c4d.NBIT_CKEY_AUTO)
