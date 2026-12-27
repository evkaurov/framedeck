"""Object layer spans and visibility, backed by native Cinema 4D keyframes."""

import c4d
from fd_id import OLD_ID, PLUGIN_ID
from fd_lang import tr


METADATA_ID = PLUGIN_ID

_HAS_RANGE = 1
_START = 2
_STOP = 3  # Exclusive end time.
_INSIDE_EDITOR = 4
_INSIDE_RENDER = 5
_MUTED = 6
_PRE_MUTE_EDITOR = 7
_PRE_MUTE_RENDER = 8

_GATE = 20
_PRE_MUTE_ENABLED = 21  # Present on a track only while FrameDeck mutes it.

_EDITOR = c4d.ID_BASEOBJECT_VISIBILITY_EDITOR
_RENDER = c4d.ID_BASEOBJECT_VISIBILITY_RENDER
_VISIBILITY = (_EDITOR, _RENDER)


def _metadata(node):
    data = node.GetDataInstance()
    metadata = data.GetContainer(METADATA_ID)
    if metadata.GetIndexId(0) == c4d.NOTOK and METADATA_ID != OLD_ID:
        return data.GetContainer(OLD_ID)
    return metadata


def _store_metadata(node, metadata):
    data = node.GetDataInstance()
    data.SetContainer(METADATA_ID, metadata)
    if METADATA_ID != OLD_ID:
        data.RemoveData(OLD_ID)


def _parameter_id(track):
    desc_id = track.GetDescriptionID()
    return desc_id[0].id if desc_id.GetDepth() == 1 else None


def is_gate(track):
    """Whether this is one of FrameDeck's own hidden visibility tracks."""
    return _parameter_id(track) in _VISIBILITY and _metadata(track).GetBool(_GATE)


def _visibility_tracks(obj):
    return [track for track in obj.GetCTracks() if _parameter_id(track) in _VISIBILITY]


def _gate_tracks(obj):
    tracks = {}
    for track in _visibility_tracks(obj):
        parameter = _parameter_id(track)
        if parameter in tracks:
            raise ValueError(tr('The object has several visibility tracks of the same kind.'))
        if not track[c4d.ID_CTRACK_ANIMOFF] and not _metadata(track).GetBool(_PRE_MUTE_ENABLED):
            raise ValueError(tr('Turn on the visibility track in Cinema 4D first.'))
        if track.GetBefore()!=c4d.CLOOP_CONSTANT or track.GetAfter()!=c4d.CLOOP_CONSTANT:
            raise ValueError(tr('Edit looped visibility in the Cinema 4D Timeline.'))
        tracks[parameter] = track
    return tracks


def animated(obj):
    return any(t.GetCurve().GetKeyCount() for t in _visibility_tracks(obj))


def muted(obj):
    return _metadata(obj).GetBool(_MUTED)


def native(obj):
    return obj.GetEditorMode(), obj.GetRenderMode()


OFF = (c4d.MODE_OFF, c4d.MODE_OFF)
DEFAULT = (c4d.MODE_UNDEF, c4d.MODE_UNDEF)


def _read(track, fps):
    curve = track.GetCurve()
    data = track.GetTrackCategory() == c4d.CTRACK_CATEGORY_DATA
    result = []
    for i in range(curve.GetKeyCount()):
        key = curve.GetKey(i)
        value = int(key.GetGeData() if data else key.GetValue())
        result.append((key.GetTime().GetFrame(fps), value))
    return result


def _base(obj):
    data = _metadata(obj)
    if data.GetBool(_MUTED):
        return data.GetInt32(_PRE_MUTE_EDITOR), data.GetInt32(_PRE_MUTE_RENDER)
    return native(obj)


def _events(doc, obj):
    """Read stepped native editor/render tracks, including the keys behind Mute."""
    initial = list(_base(obj))
    events = {}
    for t in _visibility_tracks(obj):
        if not t[c4d.ID_CTRACK_ANIMOFF] and not _metadata(t).GetBool(_PRE_MUTE_ENABLED):
            continue
        axis = _VISIBILITY.index(_parameter_id(t))
        values = _read(t, doc.GetFps())
        if not values: continue
        initial[axis] = values[0][1]
        for f, mode in values:
            events.setdefault(f, {})[axis] = mode
    modes = list(initial)
    steps = []
    for f in sorted(events):
        for axis, mode in events[f].items():
            modes[axis] = mode
        if tuple(modes) != (steps[-1][1] if steps else tuple(initial)):
            steps.append((f, tuple(modes)))
    return tuple(initial), steps


def _at(doc, obj, frame):
    state, steps = _events(doc, obj)
    for f, modes in steps:
        if f > frame: break
        state = modes
    return state


def _windows(doc, obj):
    first, last = (t.GetFrame(doc.GetFps()) for t in (doc.GetMinTime(), doc.GetMaxTime()))
    state, steps = _events(doc, obj)
    if steps:
        first = min(first, steps[0][0])
        last = max(last, steps[-1][0])
    for f, modes in steps + [(last+1, OFF)]:
        if state != OFF and first < f:
            yield first, f-1, state
        first, state = f, modes


def segments(doc, obj):
    result = []
    for a,b,(editor,render) in _windows(doc, obj):
        state = editor != c4d.MODE_OFF, render != c4d.MODE_OFF
        if result and result[-1][1]+1 == a and result[-1][2:] == state:
            a = result.pop()[0]
        result.append((a,b,*state))
    return result


def span(doc, obj):
    shown = segments(doc, obj)
    if shown: return shown[0][0], shown[-1][1]
    data = _metadata(obj)
    fps = doc.GetFps()
    if data.GetBool(_HAS_RANGE):
        return data.GetTime(_START).GetFrame(fps), data.GetTime(_STOP).GetFrame(fps)-1
    return doc.GetMinTime().GetFrame(fps), doc.GetMaxTime().GetFrame(fps)


def inside_modes(obj):
    if muted(obj): return OFF
    if not animated(obj): return native(obj)
    doc = obj.GetDocument()
    state = _at(doc,obj,doc.GetTime().GetFrame(doc.GetFps()))
    if state != OFF: return state
    return next((modes for _,_,modes in _windows(doc,obj)), OFF)


def eye_state(obj):
    return tuple(mode != c4d.MODE_OFF for mode in inside_modes(obj))


def toggle_eye(doc, obj):
    if muted(obj):
        mute(doc, obj, False)
    elif any(eye_state(obj)):
        mute(doc, obj, True)
    else:
        set_inside(doc, obj, DEFAULT)


def _set_modes(obj, editor, render):
    obj.SetEditorMode(editor)
    obj.SetRenderMode(render)
    obj.Message(c4d.MSG_UPDATE)


def _evaluate(doc,obj):
    modes = OFF if muted(obj) else _at(doc,obj,doc.GetTime().GetFrame(doc.GetFps()))
    _set_modes(obj,*modes)


def snapshot(obj):
    data = _metadata(obj)
    if not data.GetBool(_HAS_RANGE) and not data.GetBool(_MUTED): return None
    fps = obj.GetDocument().GetFps()
    signature = (muted(obj), tuple(tuple(_read(t,fps)) for t in _visibility_tracks(obj)))
    return signature, native(obj)


def manual_change(doc,obj,previous,current):
    if not previous or not current or previous[0]!=current[0] or previous==current: return None
    if any(not is_gate(t) for t in _visibility_tracks(obj)): return None
    if muted(obj): return current[1] if current[1]!=OFF else None
    frame = doc.GetTime().GetFrame(doc.GetFps())
    if current[1] == _at(doc,obj,frame): return None
    return tuple(new if old!=new else original
                 for old,new,original in zip(previous[1],current[1],inside_modes(obj)))


def _put(track, time, mode):
    curve=track.GetCurve()
    found=curve.FindKey(time)
    key=(found or curve.AddKey(time))['key']
    if track.GetTrackCategory()==c4d.CTRACK_CATEGORY_DATA:
        key.SetGeData(curve,mode)
    else:
        key.SetValue(curve,float(mode))
    key.SetInterpolation(curve,c4d.CINTERPOLATION_STEP)
    curve.SetKeyDirty()


def _tracks_for_edit(doc,obj):
    tracks=_gate_tracks(obj)
    doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL,obj)
    for p in _VISIBILITY:
        if p in tracks:
            doc.AddUndo(c4d.UNDOTYPE_CHANGE,tracks[p])
            continue
        t=c4d.CTrack(obj,c4d.DescID(c4d.DescLevel(p,c4d.DTYPE_LONG,0)))
        data=_metadata(t)
        data.SetBool(_GATE,True)
        if muted(obj): data.SetBool(_PRE_MUTE_ENABLED,True)
        t[c4d.ID_CTRACK_ANIMOFF]=not muted(obj)
        _store_metadata(t,data)
        t.SetBefore(c4d.CLOOP_CONSTANT)
        t.SetAfter(c4d.CLOOP_CONSTANT)
        obj.InsertTrackSorted(t)
        doc.AddUndo(c4d.UNDOTYPE_NEWOBJ,t)
        tracks[p]=t
    return [tracks[p] for p in _VISIBILITY]


def _remember(doc,obj,start,end,modes):
    data=_metadata(obj)
    data.SetBool(_HAS_RANGE,True)
    data.SetTime(_START,c4d.BaseTime(start,doc.GetFps()))
    data.SetTime(_STOP,c4d.BaseTime(end+1,doc.GetFps()))
    data.SetInt32(_INSIDE_EDITOR,modes[0])
    data.SetInt32(_INSIDE_RENDER,modes[1])
    _store_metadata(obj,data)
    _evaluate(doc,obj)


def _write(doc,obj,start,end,steps,old_span):
    """Write only changed boundary keys. Keep native keys within retained intervals."""
    fps=doc.GetFps()
    events={start-1:OFF, **dict(steps), end+1:OFF}
    left,right=max(start,old_span[0]),min(end,old_span[1])
    for axis,t in enumerate(_tracks_for_edit(doc,obj)):
        curve=t.GetCurve()
        native_track=not is_gate(t)
        for i in reversed(range(curve.GetKeyCount())):
            f=curve.GetKey(i).GetTime().GetFrame(fps)
            # Repeated values are absent from _events but still belong to the user.
            if native_track and left<=f<=right: continue
            if f not in events: curve.DelKey(i)
        for f,values in sorted(events.items()):
            _put(t,c4d.BaseTime(f,fps),values[axis])
    _remember(doc,obj,start,end,steps[0][1])


def set_inside(doc,obj,modes):
    if muted(obj): mute(doc,obj,False)
    if not animated(obj):
        doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL,obj)
        _set_modes(obj,*modes)
        return
    windows=list(_windows(doc,obj))
    a,b=span(doc,obj)
    if not windows: windows=[(a,b,modes)]
    frame=doc.GetTime().GetFrame(doc.GetFps())
    index=next((i for i,(l,r,v) in enumerate(windows) if l<=frame<=r),None)
    # A dot edit applies only to the current appearance, never fills gaps.
    if index is None and len(windows)>1:
        _evaluate(doc,obj)
        return
    left,right,_=windows[index or 0]
    tracks=_tracks_for_edit(doc,obj)
    for axis,t in enumerate(tracks):
        _put(t,c4d.BaseTime(left,doc.GetFps()),modes[axis])
    _remember(doc,obj,a,b,modes)


def trim(doc,obj,start,end):
    if start>end: raise ValueError(tr('The layer cannot start after it ends.'))
    old_a,old_b=span(doc,obj)
    windows=list(_windows(doc,obj))
    if not windows:
        _write(doc,obj,start,end,[(start,OFF)],(old_a,old_b))
        return
    # A cut clips the existing pattern. An extension continues the nearest end.
    first=windows[0][2] if start<=old_a else windows[-1][2] if start>old_b else _at(doc,obj,start)
    events={start:first}
    for frame,modes in _events(doc,obj)[1]:
        if max(start,old_a)<frame<=min(end,old_b):
            events[frame]=modes
    _write(doc,obj,start,end,sorted(events.items()),(old_a,old_b))


def transition(doc,obj,frame,visible):
    """Set visibility from this frame until the next step without baking animation."""
    fps=doc.GetFps()
    if (_at(doc,obj,frame)!=OFF)==visible: return
    if not animated(obj):
        a,b=span(doc,obj)
        trim(doc,obj,min(a,frame),max(b,frame))
    a,b=span(doc,obj)
    windows=list(_windows(doc,obj))
    mode=next((v for l,r,v in reversed(windows) if l<=frame),windows[0][2] if windows else DEFAULT)
    if not visible: mode=OFF
    before=_at(doc,obj,frame-1)
    # When extending before the first start the previous leading guard must
    # not turn the object off for a single frame.
    if visible and frame<a and windows and all(is_gate(t) for t in _visibility_tracks(obj)):
        trim(doc,obj,frame,b)
        return
    tracks=_tracks_for_edit(doc,obj)
    for i,t in enumerate(tracks):
        if not t.GetCurve().GetKeyCount() or t.GetCurve().GetKey(0).GetTime()>=c4d.BaseTime(frame,fps):
            _put(t,c4d.BaseTime(frame-1,fps),before[i])
        _put(t,c4d.BaseTime(frame,fps),mode[i])
    _remember(doc,obj,min(a,frame),max(b,frame),mode)


def move_edge(doc,obj,frame,target):
    if target==frame: return
    fps=doc.GetFps()
    times=sorted({f for t in _visibility_tracks(obj) for f,_ in _read(t,fps)})
    if frame not in times or any(min(frame,target)<=f<=max(frame,target) for f in times if f!=frame):
        raise ValueError(tr('The edge cannot cross another visibility key.'))
    for t in _gate_tracks(obj).values():
        cv=t.GetCurve()
        found=cv.FindKey(c4d.BaseTime(frame,fps))
        if found:
            doc.AddUndo(c4d.UNDOTYPE_CHANGE,t)
            found['key'].SetTime(cv,c4d.BaseTime(target,fps))
            cv.SetKeyDirty()
    _evaluate(doc,obj)


def shift(doc, obj, delta):
    """Translate the layer span and all animation on the object and its tags."""
    if not delta:
        return
    start, end = span(doc, obj)
    _gate_tracks(obj)
    had_keys=animated(obj)
    if not had_keys:
        trim(doc,obj,start+delta,end+delta)
    offset = c4d.BaseTime(delta, doc.GetFps())
    for owner in [obj, *obj.GetTags()]:
        for track in owner.GetCTracks():
            # trim already positioned both new and previously empty visibility tracks.
            if not had_keys and owner==obj and _parameter_id(track) in _VISIBILITY:
                continue
            curve = track.GetCurve(c4d.CCURVE_CURVE, False)
            if curve is None or curve.GetKeyCount() == 0:
                continue
            doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
            # Traverse from the side closest to the destination. Existing keys
            # never collide and SetTime retains their values and tangent data.
            indices = range(curve.GetKeyCount())
            if delta > 0:
                indices = reversed(indices)
            for index in indices:
                key = curve.GetKey(index)
                key.SetTime(curve, key.GetTime() + offset)
            curve.SetKeyDirty()


    if had_keys:
        doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL,obj)
        _remember(doc,obj,start+delta,end+delta,inside_modes(obj))


def mute(doc, obj, state):
    """Temporarily hide in both modes, restoring native visibility on unmute."""
    metadata = _metadata(obj)
    if metadata.GetBool(_MUTED) == state:
        return

    doc.AddUndo(c4d.UNDOTYPE_CHANGE_SMALL, obj)
    if state:
        metadata.SetInt32(_PRE_MUTE_EDITOR, obj.GetEditorMode())
        metadata.SetInt32(_PRE_MUTE_RENDER, obj.GetRenderMode())
        for track in _visibility_tracks(obj):
            doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
            track_metadata = _metadata(track)
            track_metadata.SetBool(_PRE_MUTE_ENABLED, bool(track[c4d.ID_CTRACK_ANIMOFF]))
            _store_metadata(track, track_metadata)
            track[c4d.ID_CTRACK_ANIMOFF] = False
        modes = c4d.MODE_OFF, c4d.MODE_OFF
    else:
        # For animated visibility, evaluate at the current time. This also
        # works if the playhead moved, or the layer was trimmed, while muted.
        modes_by_id = {_EDITOR: metadata.GetInt32(_PRE_MUTE_EDITOR),
                       _RENDER: metadata.GetInt32(_PRE_MUTE_RENDER)}
        for track in _visibility_tracks(obj):
            track_metadata = _metadata(track)
            if track_metadata.GetData(_PRE_MUTE_ENABLED) is None:
                continue
            doc.AddUndo(c4d.UNDOTYPE_CHANGE, track)
            enabled = track_metadata.GetBool(_PRE_MUTE_ENABLED)
            track[c4d.ID_CTRACK_ANIMOFF] = enabled
            track_metadata.RemoveData(_PRE_MUTE_ENABLED)
            _store_metadata(track, track_metadata)
            if enabled and track.GetCurve().GetKeyCount():
                parameter = _parameter_id(track)
                modes_by_id[parameter] = _at(doc,obj,doc.GetTime().GetFrame(doc.GetFps()))[_VISIBILITY.index(parameter)]
        modes = modes_by_id[_EDITOR], modes_by_id[_RENDER]
        metadata.RemoveData(_PRE_MUTE_EDITOR)
        metadata.RemoveData(_PRE_MUTE_RENDER)

    metadata.SetBool(_MUTED, state)
    _store_metadata(obj, metadata)
    _set_modes(obj, *modes)
