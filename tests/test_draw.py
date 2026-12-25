"""Draw the whole panel on a fake area: both scales, both time formats, both colour modes."""
from types import SimpleNamespace
import c4d
import fd_draw
import fd_model as model


class _Area:
    font_h = 15
    divider = 417
    snap = searching = False
    preview = marquee = drop = entry = hover = graph_range = None
    curves = {}
    note = err = ''

    def __init__(self, m, ratio, frames, ae_labels):
        self.m = m
        self.ratio = ratio
        self.prefs = SimpleNamespace(frames=frames, ae_labels=ae_labels)

    def GetPixelRatio(self): return self.ratio
    def DrawGetFontHeight(self): return 15
    def DrawGetTextWidth(self, text): return 6*len(text)
    def editing_time(self): return False
    def HasFocus(self): return False
    def __getattr__(self, name):
        if name.startswith(('Draw', 'SetClip', 'ClearClip')): return lambda *a, **k: None
        raise AttributeError(name)


def _column(record, x, y, rows, ratio, across=False):
    """Screen pixels of one column (or row) as Cinema paints the recorded shapes.

    Rectangles round to whole pixels. Polygons are half a unit off and antialiased."""
    out = [0x2E2E2E]*rows
    near = lambda v: int((v*ratio)+.5+1e-6)
    for kind, *shape in record:
        if kind == 'rect':
            left, top, w, h, color = shape
            box = [near(v) for v in (left, top, left+w, top+h)]
        elif kind == 'poly':
            pts, color = shape
            box = [(v+.5)*ratio for v in (*pts[0], *pts[2])]
            assert all(abs(v-round(v)) < 1e-6 for v in box), ('blurred edge', box)
            box = [round(v) for v in box]
        else:
            continue
        if across: box = [box[1], box[0], box[3], box[2]]
        if box[0] <= x < box[2]:
            for i in range(max(0, box[1]-y), min(rows, box[3]-y)): out[i] = color
    return out


def _edges_like_after_effects():
    """Bar edges at 150%, compared with screen pixels of After Effects 2027."""
    doc = c4d.documents.BaseDocument()
    record = []
    p = fd_draw.Painter(_Area(model.Model(doc), 1.5, False, True), 1384, 423, record)
    near = lambda a, b: all(abs(((a >> s) & 255)-((b >> s) & 255)) <= 4 for s in (16, 8, 0))
    p.rect(0, 87, 1000, 1, 0x0E0E0E)
    p.bar(500, 700, 68, model.COLORS[15], False, False, True, True)
    got = _column(record, 900, 102, 30, 1.5)
    expected = {0: 0x72695C, 1: 0x605A4F, 2: 0x6C6353, 26: 0x6C6353, 27: 0x534D42, 28: 0x595043, 29: 0x0E0E0E}
    for i, color in expected.items(): assert near(got[i], color), (i, hex(got[i]), hex(color))
    got = _column(record, 115, 750, 300, 1.5, True)
    expected = {0: 0x72695C, 1: 0x6F6758, 2: 0x6C6353, 297: 0x6C6353, 298: 0x675E4D, 299: 0x595043}
    for i, color in expected.items(): assert near(got[i], color), (i, hex(got[i]), hex(color))


def run():
    _edges_like_after_effects()
    doc = c4d.documents.BaseDocument()
    doc.SetFps(25)
    doc.SetMaxTime(c4d.BaseTime(100, 25))
    for kind in (c4d.Ocube, c4d.Ocamera, c4d.Onull):
        doc.InsertObject(c4d.BaseObject(kind))
    m = model.Model(doc)
    m.select(m.obs[0])
    for ratio in (1, 1.5, 2):
        for frames in (False, True):
            for ae_labels in (False, True):
                record = []
                p = fd_draw.Painter(_Area(m, ratio, frames, ae_labels), 1384, 423, record)
                p.draw()
                ops = [entry[4] for entry in p.hit]
                assert ops.count('label') == ops.count('span') == 3, ops
                assert 'goto' in ops and 'marker_dialog' in ops
                assert 'new_null' not in ops
                # The highlight is one screen pixel thick at every scale.
                record.clear()
                p.hair(500, 68, 100, p.pixel, 0xFFFFFF)
                kind, *shape = record[0]
                height = shape[3] if kind == 'rect' else shape[0][2][1]-shape[0][1][1]
                assert abs(height*ratio-1) < 1e-6, (ratio, kind, height)
    print('Panel drawing tests passed')
