"""Render interrupted visibility spans without touching the active scene."""

import c4d
import fd_keys
import fd_range
from test_render import SIZE, _render


def _snapshot(track, fps):
    curve = track.GetCurve()
    data_track = track.GetTrackCategory() == c4d.CTRACK_CATEGORY_DATA
    rows = []
    for index in range(curve.GetKeyCount()):
        key = curve.GetKey(index)
        rows.append((key.GetTime().GetFrame(fps),
                     key.GetGeData() if data_track else key.GetValue(),
                     key.GetInterpolation(), key.GetTimeLeft().Get(),
                     key.GetTimeRight().Get(), key.GetValueLeft(), key.GetValueRight()))
    return rows


def run():
    doc = c4d.documents.BaseDocument()
    fps = 30
    doc.SetFps(fps)
    doc.SetMinTime(c4d.BaseTime(0, fps))
    doc.SetMaxTime(c4d.BaseTime(120, fps))
    doc.SetTime(c4d.BaseTime(0, fps))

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

    settings = doc.GetActiveRenderData().GetDataInstance()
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

    def apply(action, *args):
        doc.StartUndo()
        try:
            return action(doc, sphere, *args)
        finally:
            doc.EndUndo()

    def check(samples, render=False):
        for frame, visible in samples:
            doc.SetTime(c4d.BaseTime(frame, fps))
            doc.ExecutePasses(None, True, True, True, c4d.BUILDFLAGS_NONE)
            modes = fd_range.native(sphere)
            assert tuple(mode != c4d.MODE_OFF for mode in modes) == (visible, visible), (frame, modes)
            if render:
                mean, center = _render(doc, settings, frame)
                if visible:
                    assert mean > 10.0 and center > 40.0, (frame, mean, center)
                else:
                    assert max(mean, center) < 2.0, (frame, mean, center)

    # Add a separate animation curve to ensure visibility editing leaves it
    # intact, and a layer shift translates it without changing its tangents.
    rotation = fd_keys.transform("R", 1)
    track = apply(fd_keys.put, rotation, 12, 0.0)
    apply(fd_keys.put, rotation, 35, 0.7)
    apply(fd_keys.put, rotation, 62, 1.9)
    doc.StartUndo()
    try:
        fd_keys.style(doc, track, [12, 35, 62], "ease")
    finally:
        doc.EndUndo()
    original_keys = _snapshot(track, fps)

    apply(fd_range.trim, 10, 79)
    apply(fd_range.transition, 30, False)
    apply(fd_range.transition, 50, True)
    assert fd_range.span(doc, sphere) == (10, 79)
    print("Visibility 10..29 and 50..79", flush=True)
    check([(9, False), (10, True), (29, True), (30, False),
           (49, False), (50, True), (79, True), (80, False)], render=True)
    assert _snapshot(track, fps) == original_keys

    apply(fd_range.move_edge, 30, 35)
    assert fd_range.span(doc, sphere) == (10, 79)
    check([(9, False), (10, True), (30, True), (34, True), (35, False),
           (49, False), (50, True), (79, True), (80, False)])
    assert _snapshot(track, fps) == original_keys

    apply(fd_range.shift, 10)
    assert fd_range.span(doc, sphere) == (20, 89)
    shifted_samples = [(19, False), (20, True), (44, True), (45, False),
                       (59, False), (60, True), (89, True), (90, False)]
    check(shifted_samples)
    shifted_keys = [(frame + 10, *rest) for frame, *rest in original_keys]
    assert _snapshot(track, fps) == shifted_keys

    gates = [track for track in sphere.GetCTracks() if fd_range.is_gate(track)]
    assert len(gates) == 2
    gate_keys = [_snapshot(gate, fps) for gate in gates]
    apply(fd_range.mute, True)
    assert fd_range.muted(sphere)
    check([(20, False), (44, False), (45, False), (60, False), (89, False)])
    assert [_snapshot(gate, fps) for gate in gates] == gate_keys
    assert _snapshot(track, fps) == shifted_keys

    # Unmute at an on-frame and check the gap, both ends, and the saved keys.
    doc.SetTime(c4d.BaseTime(60, fps))
    apply(fd_range.mute, False)
    assert not fd_range.muted(sphere)
    check(shifted_samples)
    assert [_snapshot(gate, fps) for gate in gates] == gate_keys
    assert _snapshot(track, fps) == shifted_keys

    # Raw Cinema key edits are reflected without any call to trim or refresh.
    for gate in gates:
        cv=gate.GetCurve()
        k=cv.FindKey(c4d.BaseTime(60,fps))['key']
        k.SetTime(cv,c4d.BaseTime(65,fps))
        cv.SetKeyDirty()
    assert fd_range.segments(doc,sphere)==[(20,44,True,True),(65,89,True,True)]
    apply(fd_range.trim, 12, 77)
    assert fd_range.segments(doc,sphere)==[(12,44,True,True),(65,77,True,True)]
    check([(11,False),(12,True),(44,True),(45,False),(64,False),(65,True),(77,True),(78,False)],render=True)
    assert doc.DoUndo()
    sphere=next(o for o in doc.GetObjects() if o.GetType()==c4d.Osphere)
    assert fd_range.segments(doc,sphere)==[(20,44,True,True),(65,89,True,True)]
