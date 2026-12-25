"""Discover additional channels in an isolated, in-memory Cinema 4D scene."""

import c4d as c
import fd_props
from fd_model import LOCK, Model, did_id, setflag, uid


def _listed(obj):
    properties = fd_props.available(obj)
    assert all(name.strip() for name, _ in properties)
    assert all(did[did.GetDepth() - 1].dtype == c.DTYPE_REAL for _, did in properties)
    result = {did_id(did): did for _, did in properties}
    assert len(result) == len(properties)
    return result


def _add_data(obj, name, data_type, animation):
    data = c.GetCustomDataTypeDefault(data_type)
    data.SetString(c.DESC_NAME, name)
    data.SetInt32(c.DESC_ANIMATE, animation)
    return obj.AddUserData(data)


def _assert_key(model, obj, did, value):
    channel = fd_props.create(model, obj, did)
    track = obj.FindCTrack(did)
    assert track is not None and track == channel.tracks()[0]
    result = track.GetCurve().FindKey(model.d.GetTime())
    assert result is not None
    assert abs(result['key'].GetValue() - value) < 1e-7
    assert model.focus == channel.id
    assert channel.group in model.expanded[uid(obj)]
    assert any(ch is not None and ch.id == channel.id for _, ch in model.rows)
    return channel


def run():
    doc = c.documents.BaseDocument()
    doc.SetFps(30)
    doc.SetTime(c.BaseTime(12, 30))
    sphere = c.BaseObject(c.Osphere)
    doc.InsertObject(sphere)
    sphere[c.PRIM_SPHERE_RAD] = 123.0

    real_data = _add_data(sphere, 'User real', c.DTYPE_REAL, c.DESC_ANIMATE_ON)
    sphere[real_data] = 0.75
    static_data = _add_data(sphere, 'User static', c.DTYPE_REAL, c.DESC_ANIMATE_OFF)
    integer_data = _add_data(sphere, 'User integer', c.DTYPE_LONG, c.DESC_ANIMATE_ON)
    props = _listed(sphere)
    assert (c.PRIM_SPHERE_RAD,) in props
    assert did_id(real_data) in props
    assert did_id(static_data) not in props
    assert did_id(integer_data) not in props
    assert (c.ID_BASEOBJECT_REL_POSITION,) not in props
    assert (c.ID_BASEOBJECT_VISIBILITY_EDITOR,) not in props
    assert not sphere.GetCTracks(), 'Discovery must leave the scene unchanged.'

    model = Model(doc)
    radius = props[(c.PRIM_SPHERE_RAD,)]
    channel = _assert_key(model, sphere, radius, 123.0)
    doc.DoUndo()
    assert sphere.FindCTrack(radius) is None
    doc.DoRedo()
    assert sphere.FindCTrack(radius) is not None
    model.refresh()
    doc.SetTime(c.BaseTime(20, 30))
    channel = _assert_key(model, sphere, radius, 123.0)
    assert channel.tracks()[0].GetCurve().GetKeyCount() == 2
    _assert_key(model, sphere, props[did_id(real_data)], 0.75)

    light = c.BaseObject(c.Olight)
    camera = c.BaseObject(c.Ocamera)
    doc.InsertObject(light)
    doc.InsertObject(camera)
    light_props = _listed(light)
    camera_props = _listed(camera)
    assert (c.LIGHT_BRIGHTNESS,) in light_props
    assert (c.CAMERA_FOCUS,) in camera_props
    model.refresh()
    intensity = light_props[(c.LIGHT_BRIGHTNESS,)]
    focal_length = camera_props[(c.CAMERA_FOCUS,)]
    _assert_key(model, light, intensity, light[intensity])
    _assert_key(model, camera, focal_length, camera[focal_length])

    doc.StartUndo()
    try:
        setflag(doc, sphere, LOCK, True)
    finally:
        doc.EndUndo()
    doc.SetTime(c.BaseTime(25, 30))
    try:
        fd_props.create(model, sphere, radius)
    except ValueError:
        pass
    else:
        raise AssertionError('A locked layer accepted a new key.')
    assert sphere.FindCTrack(radius).GetCurve().GetKeyCount() == 2
