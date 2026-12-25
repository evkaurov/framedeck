"""Render a trimmed sphere to memory and verify the actual image pixels."""

import c4d
import fd_range


SIZE = 80


def _render(doc, settings, frame):
    time = c4d.BaseTime(frame, doc.GetFps())
    doc.SetTime(time)
    settings.SetTime(c4d.RDATA_FRAMEFROM, time)
    settings.SetTime(c4d.RDATA_FRAMETO, time)
    bitmap = c4d.bitmaps.BaseBitmap()
    assert bitmap.Init(SIZE, SIZE, 24) == c4d.IMAGERESULT_OK
    # Let the Standard Renderer itself evaluate animation at this frame.
    result = c4d.documents.RenderDocument(doc, settings, bitmap, c4d.RENDERFLAGS_EXTERNAL)
    assert result == c4d.RENDERRESULT_OK, f"Render failed at frame {frame}: {result}"
    mean = sum(sum(bitmap.GetPixel(x, y)) for y in range(SIZE) for x in range(SIZE))
    mean /= SIZE * SIZE * 3
    center_pixels = range(SIZE // 2 - 3, SIZE // 2 + 4)
    center_mean = sum(sum(bitmap.GetPixel(x, y)) for y in center_pixels for x in center_pixels)
    center_mean /= len(center_pixels) ** 2 * 3
    print(f"Frame {frame}: mean RGB = {mean:.3f}, center RGB = {center_mean:.3f}", flush=True)
    return mean, center_mean


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    doc.SetMinTime(c4d.BaseTime(0))
    doc.SetMaxTime(c4d.BaseTime(1))
    doc.SetTime(c4d.BaseTime(0))

    sphere = c4d.BaseObject(c4d.Osphere)
    sphere[c4d.PRIM_SPHERE_RAD] = 100.0
    doc.InsertObject(sphere)

    material = c4d.BaseMaterial(c4d.Mmaterial)
    material[c4d.MATERIAL_USE_COLOR] = False
    material[c4d.MATERIAL_USE_REFLECTION] = False
    material[c4d.MATERIAL_USE_LUMINANCE] = True
    material[c4d.MATERIAL_LUMINANCE_COLOR] = c4d.Vector(1.0, 1.0, 1.0)
    material[c4d.MATERIAL_LUMINANCE_BRIGHTNESS] = 1.0
    doc.InsertMaterial(material)
    tag = c4d.TextureTag()
    tag.SetMaterial(material)
    sphere.InsertTag(tag)

    camera = c4d.BaseObject(c4d.Ocamera)
    camera.SetRelPos(c4d.Vector(0, 0, -450))
    camera.SetRelRot(c4d.Vector(0))
    doc.InsertObject(camera)
    doc.ForceCreateBaseDraw()
    draw = doc.GetRenderBaseDraw() or doc.GetBaseDraw(0)
    assert draw is not None
    draw.SetSceneCamera(camera)
    assert draw.GetSceneCamera(doc) == camera

    render_data = doc.GetActiveRenderData()
    settings = render_data.GetDataInstance()
    settings.SetInt32(c4d.RDATA_RENDERENGINE, c4d.RDATA_RENDERENGINE_STANDARD)
    settings.SetInt32(c4d.RDATA_FRAMESEQUENCE, c4d.RDATA_FRAMESEQUENCE_CURRENTFRAME)
    settings.SetInt32(c4d.RDATA_SIZEUNIT, c4d.RDATA_SIZEUNIT_PIXELS)
    settings.SetBool(c4d.RDATA_LOCKRATIO, False)
    settings.SetFloat(c4d.RDATA_FILMASPECT, 1.0)
    settings.SetFloat(c4d.RDATA_XRES, float(SIZE))
    settings.SetFloat(c4d.RDATA_YRES, float(SIZE))
    settings.SetFloat(c4d.RDATA_XRES_VIRTUAL, float(SIZE))
    settings.SetFloat(c4d.RDATA_YRES_VIRTUAL, float(SIZE))
    settings.SetBool(c4d.RDATA_SAVEIMAGE, False)
    settings.SetBool(c4d.RDATA_MULTIPASS_ENABLE, False)
    settings.SetBool(c4d.RDATA_MULTIPASS_SAVEIMAGE, False)

    doc.StartUndo()
    try:
        fd_range.trim(doc, sphere, 10, 20)
    finally:
        doc.EndUndo()

    # All images are held in memory. Scene never enters the active documents.
    before = _render(doc, settings, 9)
    inside = _render(doc, settings, 15)
    after = _render(doc, settings, 21)
    assert max(*before, *after) < 2.0, (before, after)
    assert inside[0] > 10.0 and inside[1] > 40.0, inside

    def apply(action, *args):
        doc.StartUndo()
        try:
            action(doc, sphere, *args)
        finally:
            doc.EndUndo()

    def check(frame, editor, render):
        doc.SetTime(c4d.BaseTime(frame, doc.GetFps()))
        doc.ExecutePasses(None, True, True, True, c4d.BUILDFLAGS_NONE)
        state = fd_range.native(sphere)
        assert tuple(mode != c4d.MODE_OFF for mode in state) == (editor, render), (frame, state)
        pixel = _render(doc, settings, frame)[1]
        assert (pixel > 40 if render else pixel < 2), (frame, pixel)

    print('Inclusive ends / eye disabled / eye restored')
    check(10, True, True)
    check(20, True, True)
    apply(fd_range.toggle_eye)
    check(15, False, False)
    apply(fd_range.toggle_eye)
    check(15, True, True)
    print('Native render off, then native editor off')
    old = fd_range.snapshot(sphere)
    sphere.SetRenderMode(c4d.MODE_OFF)
    modes = fd_range.manual_change(doc, sphere, old, fd_range.snapshot(sphere))
    assert modes == (c4d.MODE_UNDEF, c4d.MODE_OFF), modes
    apply(fd_range.set_inside, modes)
    check(15, True, False)
    apply(fd_range.set_inside, (c4d.MODE_OFF, c4d.MODE_UNDEF))
    check(15, False, True)
    check(21, False, False)
    print('Both dots disabled before first trim on a new object')
    sphere.Remove()
    sphere = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(sphere)
    sphere.SetEditorMode(c4d.MODE_OFF)
    sphere.SetRenderMode(c4d.MODE_OFF)
    assert fd_range.eye_state(sphere) == (False, False)
    apply(fd_range.trim, 10, 20)
    check(15, False, False)
    apply(fd_range.toggle_eye)
    check(9, False, False)
    check(15, True, True)
    check(21, False, False)
