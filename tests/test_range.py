"""Run against Cinema 4D's Python API (c4dpy). No active scene is used."""

import c4d
import fd_range


def _apply(doc, action, *args):
    doc.StartUndo()
    try:
        return action(doc, *args)
    finally:
        doc.EndUndo()


def _time(doc, frame):
    return c4d.BaseTime(frame, doc.GetFps())


def _sample_modes(doc, obj, frame):
    doc.SetTime(_time(doc, frame))
    doc.AnimateObject(obj, doc.GetTime(), c4d.ANIMATEFLAGS_NONE)
    return obj.GetEditorMode(), obj.GetRenderMode()


def _add_track(doc, node, desc_id, pairs, interp):
    track = c4d.CTrack(node, desc_id)
    node.InsertTrackSorted(track)
    curve = track.GetCurve()
    for frame, value in pairs:
        key = curve.AddKey(_time(doc, frame))["key"]
        if track.GetTrackCategory() == c4d.CTRACK_CATEGORY_DATA:
            key.SetGeData(curve, value)
        else:
            key.SetValue(curve, float(value))
        key.SetInterpolation(curve, interp)
    return track


def _key_frames(doc, track):
    curve = track.GetCurve()
    return [curve.GetKey(i).GetTime().GetFrame(doc.GetFps()) for i in range(curve.GetKeyCount())]


def _curve_snapshot(track):
    curve = track.GetCurve()
    return [(curve.GetKey(i).GetValue(), curve.GetKey(i).GetInterpolation(),
             curve.GetKey(i).GetTimeLeft().Get(), curve.GetKey(i).GetTimeRight().Get(),
             curve.GetKey(i).GetValueLeft(), curve.GetKey(i).GetValueRight())
            for i in range(curve.GetKeyCount())]


def _assert_conflict(doc, action, *args):
    try:
        _apply(doc, action, *args)
    except ValueError:
        return
    raise AssertionError("Expected a ValueError")


def run():
    doc = c4d.documents.BaseDocument()
    doc.SetFps(30)
    doc.SetMinTime(_time(doc, 0))
    doc.SetMaxTime(_time(doc, 90))
    doc.SetTime(_time(doc, 0))
    cube = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(cube)
    inside = c4d.MODE_UNDEF, c4d.MODE_ON
    outside = c4d.MODE_OFF, c4d.MODE_OFF
    cube.SetEditorMode(inside[0])
    cube.SetRenderMode(inside[1])

    assert fd_range.span(doc, cube) == (0, 90)
    assert not fd_range.muted(cube)
    _apply(doc, fd_range.trim, cube, 15, 40)
    assert (cube.GetEditorMode(), cube.GetRenderMode()) == outside
    assert fd_range.span(doc, cube) == (15, 40)
    gates = cube.GetCTracks()
    assert len(gates) == 2 and all(fd_range.is_gate(track) for track in gates)
    for track in gates:
        assert _key_frames(doc, track) == [14, 15, 41]
        assert track.GetBefore() == track.GetAfter() == c4d.CLOOP_CONSTANT
        curve = track.GetCurve()
        for i in range(curve.GetKeyCount()):
            assert curve.GetKey(i).GetInterpolation() == c4d.CINTERPOLATION_STEP
    for frame, expected in [(0, outside), (14, outside), (15, inside),
                            (40, inside), (41, outside), (90, outside)]:
        assert _sample_modes(doc, cube, frame) == expected, frame

    # Extending the timeline beyond the original bounds still hides the object.
    doc.SetMinTime(_time(doc, -60))
    doc.SetMaxTime(_time(doc, 180))
    assert _sample_modes(doc, cube, -60) == outside
    assert _sample_modes(doc, cube, 180) == outside
    assert fd_range.span(doc, cube) == (15, 40)
    _assert_conflict(doc, fd_range.trim, cube, 22, 21)
    assert fd_range.span(doc, cube) == (15, 40)

    # Persisted metadata must survive Cinema's scene-node cloning.
    clone = cube.GetClone(c4d.COPYFLAGS_NONE)
    assert fd_range.span(doc, clone) == (15, 40)
    assert all(fd_range.is_gate(track) for track in clone.GetCTracks())

    # Both object and tag keys move, retaining all their curve settings.
    position = c4d.DescID(c4d.DescLevel(c4d.ID_BASEOBJECT_REL_POSITION, c4d.DTYPE_VECTOR, 0),
                          c4d.DescLevel(c4d.VECTOR_X, c4d.DTYPE_REAL, 0))
    track = _add_track(doc, cube, position, [(10, 5.0), (15, 20.0), (25, -5.0)],
                       c4d.CINTERPOLATION_SPLINE)
    tag = cube.MakeTag(c4d.Tphong)
    phong = c4d.DescID(c4d.DescLevel(c4d.PHONGTAG_PHONG_ANGLE, c4d.DTYPE_REAL, 0))
    tag_track = _add_track(doc, tag, phong, [(12, 0.5), (18, 1.5)], c4d.CINTERPOLATION_LINEAR)
    before = _curve_snapshot(track)
    before_tag = _curve_snapshot(tag_track)
    _apply(doc, fd_range.shift, cube, 10)
    assert fd_range.span(doc, cube) == (25, 50)
    assert _key_frames(doc, track) == [20, 25, 35]
    assert _key_frames(doc, tag_track) == [22, 28]
    assert _curve_snapshot(track) == before
    assert _curve_snapshot(tag_track) == before_tag
    assert _sample_modes(doc, cube, 24) == outside
    assert _sample_modes(doc, cube, 25) == inside
    assert not fd_range.is_gate(track) and not fd_range.is_gate(tag_track)
    _apply(doc, fd_range.shift, cube, -20)
    assert fd_range.span(doc, cube) == (5, 30)
    assert _key_frames(doc, track) == [0, 5, 15]
    assert _key_frames(doc, tag_track) == [2, 8]
    assert _curve_snapshot(track) == before
    assert _curve_snapshot(tag_track) == before_tag

    # Mute survives playback and a trim; moving the playhead affects unmute.
    assert _sample_modes(doc, cube, 12) == inside
    _apply(doc, fd_range.mute, cube, True)
    assert fd_range.muted(cube)
    assert _sample_modes(doc, cube, 15) == outside
    _apply(doc, fd_range.trim, cube, 20, 25)
    assert _sample_modes(doc, cube, 22) == outside
    _apply(doc, fd_range.mute, cube, False)
    assert not fd_range.muted(cube)
    assert (cube.GetEditorMode(), cube.GetRenderMode()) == inside
    assert _sample_modes(doc, cube, 26) == outside

    # Native visibility animation is readable and moves without converting it
    # into a FrameDeck track. A disabled track stays protected.
    foreign = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(foreign)
    editor_id = c4d.DescID(c4d.DescLevel(c4d.ID_BASEOBJECT_VISIBILITY_EDITOR, c4d.DTYPE_LONG, 0))
    user_track = _add_track(doc, foreign, editor_id, [(10, c4d.MODE_ON), (20, c4d.MODE_OFF)],
                            c4d.CINTERPOLATION_STEP)
    assert user_track[c4d.ID_CTRACK_ANIMOFF]
    assert fd_range.segments(doc, foreign)==[(-60,19,True,True),(20,180,False,True)]
    _apply(doc, fd_range.shift, foreign, 10)
    assert _key_frames(doc,user_track)==[20,30]
    _apply(doc, fd_range.shift, foreign, -10)
    assert len(foreign.GetCTracks()) == 1
    assert not fd_range.is_gate(user_track)
    assert _key_frames(doc, user_track) == [10, 20]
    assert _sample_modes(doc, foreign, 10)[0] == c4d.MODE_ON
    _apply(doc, fd_range.mute, foreign, True)
    assert _sample_modes(doc, foreign, 15) == outside
    _apply(doc, fd_range.mute, foreign, False)
    assert user_track[c4d.ID_CTRACK_ANIMOFF]
    assert _sample_modes(doc, foreign, 15)[0] == c4d.MODE_ON
    assert _sample_modes(doc, foreign, 20)[0] == c4d.MODE_OFF
    user_track[c4d.ID_CTRACK_ANIMOFF] = False
    _assert_conflict(doc, fd_range.trim, foreign, 5, 25)
    _assert_conflict(doc, fd_range.shift, foreign, 10)
    _apply(doc, fd_range.mute, foreign, True)
    _apply(doc, fd_range.mute, foreign, False)
    assert not user_track[c4d.ID_CTRACK_ANIMOFF]
    assert _key_frames(doc, user_track) == [10, 20]

    # An unanimated object can be muted before its first trim, then restored.
    plain = c4d.BaseObject(c4d.Ocube)
    doc.InsertObject(plain)
    plain.SetEditorMode(c4d.MODE_OFF)
    plain.SetRenderMode(c4d.MODE_ON)
    _apply(doc, fd_range.mute, plain, True)
    _apply(doc, fd_range.trim, plain, 15, 30)
    assert _sample_modes(doc, plain, 20) == outside
    _apply(doc, fd_range.mute, plain, False)
    assert _sample_modes(doc, plain, 20) == (c4d.MODE_OFF, c4d.MODE_ON)

    # A single-frame layer includes that frame and hides on either side.
    _apply(doc, fd_range.trim, plain, -9, -9)
    assert fd_range.span(doc, plain) == (-9, -9)
    assert _sample_modes(doc, plain, -10) == outside
    assert _sample_modes(doc, plain, -9) == (c4d.MODE_OFF, c4d.MODE_ON)
    assert _sample_modes(doc, plain, -8) == outside
