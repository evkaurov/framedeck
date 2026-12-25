"""FrameDeck symbols, pre-rendered from the vector masters in tools/build_icons.py."""
from pathlib import Path
from fd_presets import LABELS

NAMES = (
    'eye audio solo lock label shy shy_down collapse quality quality_draft fx film blur adjust cube '
    'pick parent search graph stopwatch diamond diamond_empty ease ease_in ease_out hold '
    'left right down up play pause marker menu zoom_in zoom_out snap switches null camera '
    'light solid folder speed fit plus minus next prev object auto power hierarchy xray knob'
).split() + list(LABELS)
COLORS = (0xB6B6B6, 0x4099FA, 0x767676, 0xF1BF59, 0x101010, 0xD5D5D5)
COLS = 10
TILE = 36
PAD = 2
ROWS = (len(NAMES)+COLS-1)//COLS
SLOTS = {name:divmod(i,COLS) for i,name in enumerate(NAMES)}
_bitmap = None


def atlas():
    global _bitmap
    if _bitmap is None:
        import c4d
        bmp = c4d.bitmaps.BaseBitmap()
        result, _ = bmp.InitWith(str(Path(__file__).with_name('fd_symbols.png')))
        if result != c4d.IMAGERESULT_OK or (bmp.GetBw(),bmp.GetBh()) != (COLS*TILE, ROWS*TILE*len(COLORS)):
            raise RuntimeError('FrameDeck icons were not loaded')
        _bitmap = bmp
    return _bitmap


def object_icon(p, obj, x, y, size=16):
    """Use the object's live Cinema icon, including plugin-specific artwork."""
    import c4d
    data = obj.GetIcon()
    if not data or data.get('bmp') is None or min(data['w'], data['h']) <= 0:
        icon(p, 'object', x, y, 0x8A8A8A, size)
        return
    p.u.DrawBitmap(data['bmp'], round(x-size/2), round(y-size/2), size, size,
                   data['x'], data['y'], data['w'], data['h'],
                   c4d.BMP_NORMALSCALED | c4d.BMP_ALLOWALPHA)
    if p.rec is not None:
        p.rec.append(('icon', 'object', x, y, 0, size))


def icon(p, name, x, y, color, size=14):
    import c4d
    if size <= 0: return
    row, column = SLOTS[name]
    palette = {0x54A7FF:1, 0x3694ED:1, 0x8A8A8A:2, 0xF4C854:3,
               0x141414:4, 0xFFFFFF:5}.get(color,0)
    if (name in LABELS or name in ('diamond','ease','ease_in','ease_out','hold','auto')) and color==0xD2D2D2:
        palette=5
    if p.hot(x,y) and palette not in (2,4) and name not in ('ease','ease_in','ease_out','hold','diamond','auto'):
        palette=5
    size = int(size)
    p.u.DrawBitmap(atlas(),round(x-size/2),round(y-size/2),size,size,
                   column*TILE+PAD,(row+palette*ROWS)*TILE+PAD,
                   TILE-2*PAD,TILE-2*PAD,c4d.BMP_NORMALSCALED|c4d.BMP_ALLOWALPHA)
    if p.rec is not None:
        p.rec.append(('icon',name,x,y,palette,size))
