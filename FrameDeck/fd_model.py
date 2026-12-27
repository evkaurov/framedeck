"""Document adapter. No scene data is written just by opening the panel."""
from contextlib import contextmanager
import math
import c4d as c
import fd_keys as keys
from fd_lang import tr
import fd_range as ranges
import fd_time

NAMES = dict(P='Position', S='Scale', R='Rotation', A='Frozen Position', FS='Frozen Scale',
             FR='Frozen Rotation', T='Opacity')
# Listed only while they have keys.
FROZEN = ('A', 'FS', 'FR')
# Measured in After Effects 2027. None stays neutral grey.
COLORS = [0xA0A0A0,0xB53838,0xE4D84C,0xA9CBC7,0xE5BCC9,0xA9A9CA,0xE7C19E,0xB3C7B3,
          0x677DE0,0x4AA44C,0x8E2C9A,0xE8920D,0x7F452A,0xF46DD6,0x3DA2A5,0xA89677,0x1E401E]
LABELS = 'None Red Yellow Aqua Pink Lavender Peach Seafoam Blue Green Purple Orange Brown Fuchsia Cyan Sandstone DarkGreen'.split()
LABEL, SHY, LOCK, SOLO, FORCED, WAS_MUTED = range(101,107)
def uid(o):
    if isinstance(o,c.BaseTag):
        # BaseTag has no GetGUID. Never write an ID to a scene just to list it.
        data=o.FindUniqueID(c.MAXON_CREATOR_ID)
        return bytes(data).hex() if data else hash(o)
    return o.GetGUID()
def meta(o):
    return ranges._metadata(o)
def flag(o,n):
    return meta(o).GetBool(n)
# Third-party and newer types are looked up by name: older builds may lack them.
_TYPES={getattr(c,name):n for name,n in dict(
    Ocamera=4,Orscamera=4,Olight=2,Orslight=2,Orssky=2,Onull=1,Osplinetext=6,Omotext=6,
    Osky=14,Oenvironment=14,Ofloor=14,Obackground=14,Oforeground=14,Oskyshader=14,Ostage=14,
    Ojoint=11,Oskin=11,Oweighteffector=11,Oparticle=10,Opolygon=3).items() if hasattr(c,name)}
def default_label(o):
    """AE label of an object type. The nearest AE layer kind sets the colour.

    Null, Camera, Light and Text match the AE layers. A primitive is a Shape,
    an editable mesh is footage, a deformer or effector is an Adjustment Layer
    and a generator that consumes children is a composition.
    """
    n=_TYPES.get(o.GetType())
    if n is not None: return n
    info=o.GetInfo()
    if info&c.OBJECT_MODIFIER or o.IsInstanceOf(c.Obaseeffector): return 5
    if info&c.OBJECT_PARTICLEMODIFIER: return 10
    if info&c.OBJECT_ISSPLINE: return 9
    if info&c.OBJECT_GENERATOR and info&c.OBJECT_INPUT: return 15
    return 8
def label(o):
    m=meta(o)
    return m.GetInt32(LABEL) if m.GetData(LABEL) is not None else default_label(o)
def layers(d):
    """Yield (layer, depth) from the Layer Manager in its own order."""
    def walk(node,depth):
        while node:
            yield node,depth
            yield from walk(node.GetDown(),depth+1)
            node=node.GetNext()
    root=d.GetLayerObjectRoot()
    if root: yield from walk(root.GetFirst(),0)
def rgb(v):
    return sum(round(max(0,min(1,part))*255)<<shift for part,shift in ((v.x,16),(v.y,8),(v.z,0)))
def layer_color(d,layer):
    """The colour that Cinema itself shows for the layer.

    OCIO scenes store it in render space, Basic scenes store it as displayed."""
    v=layer[c.ID_LAYER_COLOR]
    if d[c.DOCUMENT_COLOR_MANAGEMENT]!=c.DOCUMENT_COLOR_MANAGEMENT_BASIC:
        converter=d.GetColorConverter()
        if converter: v=converter.TransformColor(v,c.COLORSPACETRANSFORMATION_OCIO_RENDERING_TO_DISPLAY)
    return rgb(v)
def object_color(d,o,ae_labels):
    if ae_labels: return COLORS[label(o)]
    layer=o.GetLayerObject(d)
    return layer_color(d,layer) if layer else COLORS[0]
def assign_layer(d,obs,layer):
    """Assign an existing Cinema layer, or clear the assignment with None."""
    with edit(d):
        for o in obs:
            d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,o)
            o.SetLayerObject(layer)
def setflag(d,o,n,v):
    d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,o)
    m=meta(o)
    if n==LABEL:
        # None returns the object to the colour of its type.
        if v is None: m.RemoveData(n)
        else: m.SetInt32(n,v)
    else:
        m.SetBool(n,bool(v))
    ranges._store_metadata(o,m)
    o.SetDirty(c.DIRTYFLAGS_DATA)
def objects(doc):
    stack=list(reversed(doc.GetObjects()))
    while stack:
        o=stack.pop()
        yield o
        stack.extend(reversed(o.GetChildren()))
def ancestors(o):
    p=o.GetUp()
    while p:
        yield p
        p=p.GetUp()
def did_id(did):
    return tuple(did[i].id for i in range(did.GetDepth()))
def at(t,fps):
    return round(t.Get()*fps,6)
def track_frames(tr,fps):
    if tr is None:
        return {}
    curve=tr.GetCurve(c.CCURVE_CURVE,False)
    if curve is None:
        return {}
    return {at(k.GetTime(),fps):k for k in (curve.GetKey(i) for i in range(curve.GetKeyCount()))}

class Channel:
    def __init__(self,o,group,owner,dids,title=None):
        self.o=o
        self.group=group
        self.id=(uid(o),group)
        self.owner=owner
        self.dids=dids
        self.title=title or NAMES.get(group,group)
        self.factor=100 if group in ('S','T','FS') else 180/math.pi if group in ('R','FR') else 1
        self.suffix={'S':'%','R':'°','T':'%','FS':'%','FR':'°'}.get(group,'')
    def tracks(self):
        return [self.owner.FindCTrack(did) if self.owner else None for did in self.dids]
    def values(self):
        return [float(self.owner[did])*self.factor if self.owner else 100 for did in self.dids]
    def frames(self,fps):
        out={}
        for i,t in enumerate(self.tracks()):
            for f,k in track_frames(t,fps).items():
                out.setdefault(f,[]).append((i,k))
        return out
    def visible(self):
        return self.group not in FROZEN or any(track_frames(t,1) for t in self.tracks())
    def enable(self,d):
        if self.group=='T':
            if self.owner is None:
                self.owner=self.o.MakeTag(c.Tdisplay)
                d.AddUndo(c.UNDOTYPE_NEWOBJ,self.owner)
            if not self.owner[c.DISPLAYTAG_AFFECT_VISIBILITY]:
                d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,self.owner)
                self.owner[c.DISPLAYTAG_AFFECT_VISIBILITY]=True
        return self.owner

def channels(o):
    result={g:Channel(o,g,o,[keys.transform(g,i) for i in range(3)]) for g in ('A','P','S','R','FS','FR')}
    result['T']=Channel(o,'T',o.GetTag(c.Tdisplay),[c.DescID(c.DescLevel(c.DISPLAYTAG_VISIBILITY,c.DTYPE_REAL,0))])
    normal={did_id(did) for ch in result.values() for did in ch.dids if ch.owner==o}
    for target in [o,*o.GetTags()]:
        for t in target.GetCTracks():
            if ranges.is_gate(t) or t.GetTrackCategory()!=c.CTRACK_CATEGORY_VALUE:
                continue
            did=t.GetDescriptionID()
            code=did_id(did)
            if target==o and code in normal or target==result['T'].owner and code==(c.DISPLAYTAG_VISIBILITY,):
                continue
            try:
                if not isinstance(target[did],(int,float)):
                    continue
            except (AttributeError,TypeError,IndexError):
                continue
            g=str(uid(target))+str(code)
            name=('' if target==o else target.GetName()+' · ')+t.GetName()
            result[g]=Channel(o,g,target,[did],name)
    return result

@contextmanager
def edit(d):
    c.StopAllThreads()
    d.StartUndo()
    try:
        yield
    finally:
        d.EndUndo()
        c.EventAdd()

class PositionPreview:
    """Show a proposed key edit at the current time, outside the undo stack."""
    def __init__(self,model,axis=None):
        self.fps=model.fps
        self.time=model.d.GetTime()
        self.axes=[]
        self.last=(0,0)
        self.changed=False
        if axis is not None:
            ch,i=axis
            did=ch.dids[i]
            self.axes.append((ch.o,did,None,None,ch.o[did]))
            return
        for (ch,i),frames in model.selection().items():
            if ch.group!='P': continue
            did=ch.dids[i]
            self.axes.append((ch.o,did,ch.tracks()[i],frames,ch.o[did]))
    def update(self,delta,offset):
        if not self.axes or self.last==(delta,offset): return
        self.last=(delta,offset)
        if self.last==(0,0):
            self.restore()
            return
        try:
            values=[keys.preview_value(t,fs,delta,self.fps,self.time,offset)
                    for o,did,t,fs,original in self.axes]
        except ValueError:
            # Crossing an occupied frame is allowed. Dropping there is not.
            self.restore()
            return
        self.show(values)
    def show(self,values):
        if not self.changed: c.StopAllThreads()
        self.changed=True
        for (o,did,t,fs,original),v in zip(self.axes,values):
            o[did]=v
        self.redraw()
    def redraw(self):
        c.DrawViews(c.DRAWFLAGS_ONLY_ACTIVE_VIEW|c.DRAWFLAGS_NO_THREAD|c.DRAWFLAGS_NO_ANIMATION)
    def restore(self,redraw=True):
        if not self.changed: return
        for o,did,t,fs,original in self.axes:
            o[did]=original
        self.changed=False
        if redraw: self.redraw()

class Model:
    def __init__(self,doc):
        self.d=doc
        self.expanded={}
        self.folded=set()
        self.scale_links={}
        self.selected=set() # (object GUID, channel group, axis, frame)
        self.graph_channels=set()
        self.focus=None
        self.last=None
        self._active_ids=None
        self.query=''
        self.hide=False
        self.graph=False
        self.speed=False
        self.clip=[]
        self.scroll=0
        self.refresh()
        self.full()
    def refresh(self):
        d=self.d
        self.fps=d.GetFps()
        self.now=d.GetTime().GetFrame(self.fps)
        self.first=d.GetMinTime().GetFrame(self.fps)
        self.end=d.GetMaxTime().GetFrame(self.fps)
        self.work=(d.GetLoopMinTime().GetFrame(self.fps),d.GetLoopMaxTime().GetFrame(self.fps))
        self.obs=list(objects(d))
        self.by={uid(o):o for o in self.obs}
        # A new selection in the Object Manager supersedes the panel's key
        # selection. A redraw alone must not clear a cross-layer marquee.
        active=self._object_selection()
        if active!=self._active_ids:
            self.selected.clear()
            self.focus=None
            self.last=next(iter(active)) if len(active)==1 else None
            self._active_ids=active
        self.rows=[]
        self.cs={}
        self.markers=[]
        marker=c.documents.GetFirstMarker(d)
        while marker:
            self.markers.append((marker[c.TLMARKER_TIME].GetFrame(self.fps),marker))
            marker=marker.GetNext()
        for o in self.obs:
            if self.folded and not self.query and any(uid(p) in self.folded for p in ancestors(o)): continue
            if self.hide and flag(o,SHY):
                continue
            query=self.query.casefold().strip()
            if query and query not in o.GetName().casefold() and query not in o.GetTypeName().casefold():
                matches=[g for g,ch in self.chans(o).items() if query in ch.title.casefold() and ch.visible()]
                if not matches:
                    continue
                groups=matches
            else:
                groups=self.expanded.get(uid(o),())
            self.rows.append((o,None))
            if groups:
                for g,ch in self.chans(o).items():
                    if g in groups and ch.visible():
                        self.rows.append((o,ch))
        self.selected={k for k in self.selected if k[0] in self.by and not flag(self.by[k[0]],LOCK)}
    def chans(self,o):
        if uid(o) not in self.cs:
            self.cs[uid(o)]=channels(o)
        return self.cs[uid(o)]
    def opened(self,o):
        """Expanded property groups that currently have a row."""
        groups=self.expanded.get(uid(o))
        return {g for g,ch in self.chans(o).items() if g in groups and ch.visible()} if groups else set()
    def _object_selection(self):
        return {uid(o) for o in self.d.GetActiveObjects(c.GETACTIVEOBJECTFLAGS_CHILDREN)}
    def active(self,all_if_none=False):
        chosen=[o for o in self.obs if o.GetBit(c.BIT_ACTIVE)]
        return [o for o in (chosen or (self.obs if all_if_none else [])) if not flag(o,LOCK)]
    @property
    def focus(self):
        return self._focus
    @focus.setter
    def focus(self,channel):
        self._focus=channel
        self.graph_channels.clear()
    def select(self,o,shift=False,ctrl=False,keep_keys=False):
        if o is not None and flag(o,LOCK): return
        d=self.d
        if shift and self.last in self.by and o:
            visible=[obj for obj,ch in self.rows if not ch and not flag(obj,LOCK)]
            if self.by[self.last] in visible and o in visible:
                i,j=sorted((visible.index(self.by[self.last]),visible.index(o)))
                for n,a in enumerate(visible[i:j+1]):
                    d.SetActiveObject(a,c.SELECTION_ADD if n else c.SELECTION_NEW)
            elif o in visible:
                # Search or a collapsed parent may have hidden the anchor.
                d.SetActiveObject(o,c.SELECTION_NEW)
        elif ctrl and o:
            d.SetActiveObject(o,c.SELECTION_SUB if o.GetBit(c.BIT_ACTIVE) else c.SELECTION_ADD)
        else:
            d.SetActiveObject(o,c.SELECTION_NEW)
        self.last=uid(o) if o else None
        self._active_ids=self._object_selection()
        if not keep_keys: self.selected.clear()
        self.focus=None
        c.EventAdd()
    def reveal(self,g,add=False,only=None,force=False):
        obs=[only] if only else self.active(True)
        groups={}
        for o in obs:
            cs={a:ch for a,ch in self.chans(o).items() if ch.visible()}
            if g=='U':
                wanted={a for a,ch in cs.items() if any(ch.tracks())}
            elif g=='ALL':
                wanted=set(cs)
            elif g=='UU':
                wanted={a for a,ch in cs.items() if any(ch.tracks()) or any(abs(v-(100 if a in ('S','T') else 0))>1e-5 for v in ch.values())}
            else:
                wanted={g}&set(cs)
            groups[uid(o)]=wanted
        # Objects without matching properties do not participate in the toggle.
        matching=[(k,w) for k,w in groups.items() if w]
        # A key for a property that nobody has must not fold the open ones.
        if g in FROZEN and not matching: return False
        shown={uid(o):self.opened(o) for o in obs}
        close=not force and bool(matching) and all(
            w<=shown[k] if add else shown[k]==w
            for k,w in matching)
        for k,w in groups.items():
            old=self.expanded.get(k,set()) if add else set()
            self.expanded[k]=old-w if close else old|w
        if g in NAMES and matching:
            self.focus=(matching[0][0],g)
        self.refresh()
        return True
    def full(self):
        self.lo,self.hi=self.first,self.end+1
    def zoom(self,amount,anchor=None):
        # fd_time.zoom uses an exclusive end. The ruler places its last
        # tick at hi-1, so convert the pointer fraction before zooming.
        span=self.hi-self.lo
        frame=self.now if anchor is None else anchor
        pivot=self.lo+(frame-self.lo)*span/max(1,span-1)
        self.lo,self.hi=fd_time.zoom(self.lo,self.hi,pivot,amount,self.first,self.end+1)
    def pan(self,delta):
        delta=max(self.first-self.lo,min(self.end+1-self.hi,delta))
        self.lo+=delta
        self.hi+=delta
    def seek(self,f,live=False):
        self.now=max(self.first,min(self.end,round(f)))
        self.d.SetTime(c.BaseTime(self.now,self.fps))
        if live:
            self.evaluate()
        else:
            c.GeSyncMessage(c.EVMSG_TIMECHANGED)
            c.EventAdd()
    def moved_curves(self,delta,offset):
        """Copies of the selected tracks for the graph: {(channel, axis): (track, frames moved)}."""
        try:
            return {(ch.id,i):(keys.shifted_copy(ch.tracks()[i],frames,delta,self.fps,offset/ch.factor),delta)
                    for (ch,i),frames in self.selection().items()}
        except ValueError:
            return {} # Crossing an occupied frame. Dropping there is not allowed.
    def evaluate(self):
        self.d.ExecutePasses(None,True,True,True,c.BUILDFLAGS_NONE)
        c.DrawViews(c.DRAWFLAGS_ONLY_ACTIVE_VIEW|c.DRAWFLAGS_NO_THREAD|c.DRAWFLAGS_NO_ANIMATION)
    def workarea(self,a,b):
        a,b=max(self.first,min(self.end,a)),max(self.first,min(self.end,b))
        self.work=(min(a,b),max(a,b))
        self.d.SetLoopMinTime(c.BaseTime(self.work[0],self.fps))
        self.d.SetLoopMaxTime(c.BaseTime(self.work[1],self.fps))
        c.EventAdd()
    def jump(self,direction,ch=None):
        frames=set()
        if ch:
            frames.update(ch.frames(self.fps))
        else:
            frames.update(f for f,_ in self.markers)
            for o in self.active(True):
                for group in self.chans(o).values():
                    frames.update(group.frames(self.fps))
        possible=[f for f in frames if (f-self.now)*direction>0]
        if possible: self.seek(min(possible) if direction>0 else max(possible))
    def toggle_keys(self,ch,watch=False,put_only=False):
        d=self.d
        if flag(ch.o,LOCK): return
        ts=ch.tracks()
        remove=watch and any(ts)
        if remove and not c.gui.QuestionDialog(tr('Turn off the stopwatch and remove all keys of “{}”?').format(ch.title)):
            return
        with edit(d):
            owner=ch.enable(d)
            exists=self.now in ch.frames(self.fps)
            for t,did in zip(ts,ch.dids):
                if remove:
                    if t:
                        d.AddUndo(c.UNDOTYPE_DELETEOBJ,t)
                        t.Remove()
                elif exists and not put_only:
                    if t: keys.erase(d,t,[self.now])
                else:
                    keys.put(d,owner,did,self.now)
        self.focus=ch.id
        self.selected.clear()
    def scale_linked(self,ch):
        if ch.group!='S': return False
        if uid(ch.o) in self.scale_links: return self.scale_links[uid(ch.o)]
        values=ch.values()
        return all(math.isclose(value,values[0],rel_tol=1e-6,abs_tol=1e-6) for value in values[1:])
    def toggle_scale(self,ch):
        if ch.group!='S' or flag(ch.o,LOCK): return self.scale_linked(ch)
        state=not self.scale_linked(ch)
        self.scale_links[uid(ch.o)]=state
        return state
    def scaled_values(self,ch,i,v):
        values=ch.values()
        if ch.group=='T': v=max(0,min(100,v))
        if not self.scale_linked(ch):
            values[i]=v
            return values
        old=values[i]
        if math.isclose(old,0.0,abs_tol=1e-9):
            # A zero uniform scale can be restored. With a nonuniform zero
            # axis no ratio exists, so leave the other axes as they are.
            if all(math.isclose(value,0.0,abs_tol=1e-9) for value in values):
                return [v]*len(values)
        else:
            scaled=[value*(v/old) for value in values]
            if all(math.isfinite(value) for value in scaled): values=scaled
        values[i]=v
        return values
    def set_value(self,ch,i,v):
        if flag(ch.o,LOCK) or not math.isfinite(v): return
        values=self.scaled_values(ch,i,v)
        axes=range(len(values)) if self.scale_linked(ch) else (i,)
        d=self.d
        with edit(d):
            owner=ch.enable(d)
            d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,owner)
            for axis in axes:
                val=values[axis]/ch.factor
                did=ch.dids[axis]
                owner[did]=val
                if owner.FindCTrack(did):
                    keys.put(d,owner,did,self.now,val)
            owner.Message(c.MSG_UPDATE)
        self.focus=ch.id
    def selection(self):
        result={}
        for k,g,i,f in self.selected:
            if k not in self.by or flag(self.by[k],LOCK): continue
            ch=self.chans(self.by[k]).get(g)
            if ch and i<len(ch.dids):
                result.setdefault((ch,i),[]).append(f)
        for pair,fs in list(result.items()):
            ch,i=pair
            valid=track_frames(ch.tracks()[i],self.fps)
            result[pair]=[f for f in fs if f in valid]
            if not result[pair]: del result[pair]
        return result
    def all_keys(self,ch):
        return {(*ch.id,i,f) for f,items in ch.frames(self.fps).items() for i,k in items}
    def change_keys(self,op,delta=0,offset=0):
        sel=self.selection()
        d=self.d
        if not sel: return
        if op=='move':
            for (ch,i),frames in sel.items():
                other=set(track_frames(ch.tracks()[i],self.fps))-set(frames)
                if any(f+delta in other for f in frames):
                    raise ValueError(tr('There is already a key at this frame.'))
        if op in ('copy','cut'):
            self.clip=[(ch.id,i,keys.copy_keys(ch.tracks()[i],fs,self.fps)) for (ch,i),fs in sel.items()]
            if op=='copy': return
        with edit(d):
            for (ch,i),frames in sel.items():
                t=ch.tracks()[i]
                if op in ('delete','cut'): keys.erase(d,t,frames)
                elif op=='move': keys.move(d,t,frames,delta,offset/ch.factor)
                else: keys.style(d,t,frames,op)
        if op in ('delete','cut'): self.selected.clear()
        if op=='move': self.selected={(k,g,i,f+delta) for k,g,i,f in self.selected}
        self.evaluate()
    def paste(self):
        if not self.clip: return
        first=min(f for _,_,p in self.clip for f,_ in p['keys'])
        delta=self.now-first
        ids={k for (k,g),i,p in self.clip}
        chosen=self.active()
        self.selected.clear()
        with edit(self.d):
            for (k,g),i,p in self.clip:
                for o in (chosen if len(ids)==1 and chosen else [self.by.get(k)]):
                    if not o or flag(o,LOCK): continue
                    ch=self.chans(o).get(g)
                    if not ch: continue
                    owner=ch.enable(self.d)
                    keys.paste_keys(self.d,owner,ch.dids[i],p,delta)
                    self.selected.update((*ch.id,i,f+delta) for f,_ in p['keys'])
                    self.expanded.setdefault(uid(o),set()).add(g)
        self.evaluate()
    def bars(self,op,amount,obs=None):
        obs=self.active() if obs is None else obs
        for o in obs: ranges._gate_tracks(o)
        with edit(self.d):
            for o in obs:
                a,b=ranges.span(self.d,o)
                if op=='shift': ranges.shift(self.d,o,int(amount))
                elif op=='left': ranges.trim(self.d,o,min(b,a+int(amount)),b)
                elif op=='right': ranges.trim(self.d,o,a,max(a,b+int(amount)))
                elif op=='in': ranges.trim(self.d,o,min(amount,b),b)
                elif op=='out': ranges.trim(self.d,o,a,max(amount,a))
                elif op=='start': ranges.shift(self.d,o,amount-a)
                elif op=='end': ranges.shift(self.d,o,amount-b)
        self.selected.clear()
        self.evaluate() # Cinema refreshes moved keys only when the time changes.
    def toggle(self,o,kind):
        if kind=='collapse':
            self.folded.symmetric_difference_update({uid(o)})
            return
        if kind not in ('lock','solo','shy','eye') and flag(o,LOCK): return
        d=self.d
        with edit(d):
            if kind=='eye':
                if not flag(o,FORCED): ranges.toggle_eye(d,o)
            elif kind=='solo':
                setflag(d,o,SOLO,not flag(o,SOLO))
                self.apply_solo()
            elif kind=='lock':
                setflag(d,o,LOCK,not flag(o,LOCK))
                if flag(o,LOCK): d.SetActiveObject(o,c.SELECTION_SUB)
            elif kind=='shy': setflag(d,o,SHY,not flag(o,SHY))
            elif kind=='fx':
                prop=c.ID_BASEOBJECT_GENERATOR_FLAG
                d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,o)
                o[prop]=not o[prop]
                o.Message(c.MSG_UPDATE)
    def apply_solo(self):
        d=self.d
        solos={uid(o) for o in self.obs if flag(o,SOLO)}
        keep={uid(p) for o in self.obs if uid(o) in solos for p in ancestors(o)}
        for a in self.obs:
            force=bool(solos and uid(a) not in solos|keep and not any(uid(p) in solos for p in ancestors(a)))
            if force==flag(a,FORCED): continue
            if force: setflag(d,a,WAS_MUTED,ranges.muted(a))
            setflag(d,a,FORCED,force)
            ranges.mute(d,a,True if force else flag(a,WAS_MUTED))
    def drag_roots(self,items):
        chosen={uid(o) for o in items}
        return [o for o in items if not any(uid(a) in chosen for a in ancestors(o))]
    def can_drop(self,roots,target,mode):
        if not roots or mode not in ('before','after','child','root'): return False
        if any(o.GetDocument()!=self.d or flag(o,LOCK) for o in roots): return False
        if mode=='root': return target is None
        if target is None or target.GetDocument()!=self.d: return False
        if mode=='child' and flag(target,LOCK): return False
        return target not in roots and not any(a in roots for a in ancestors(target))
    def move_objects(self,items,target,mode,copy=False):
        roots=self.drag_roots(items)
        if not self.can_drop(roots,target,mode): return False
        parent=target if mode=='child' else target.GetUp() if target else None
        # Capture all matrices before detaching anything. Moving a generator's
        # input can otherwise change the next object's evaluated transform.
        moves=[(o.GetClone() if copy else o,o.GetMg(),o.GetUp()!=parent) for o in roots]
        if any(o is None for o,_,_ in moves): return False
        with edit(self.d):
            previous=None
            for obj,mg,reparent in moves:
                if not copy:
                    self.d.AddUndo(c.UNDOTYPE_HIERARCHY_PSR,obj)
                    obj.Remove()
                if previous is not None: obj.InsertAfter(previous)
                elif mode=='child': obj.InsertUnder(target)
                elif mode=='before': obj.InsertBefore(target)
                elif mode=='after': obj.InsertAfter(target)
                else:
                    top=self.d.GetObjects()
                    self.d.InsertObject(obj,pred=top[-1] if top else None)
                if reparent: obj.SetMg(mg)
                if copy: self.d.AddUndo(c.UNDOTYPE_NEWOBJ,obj)
                previous=obj
            if parent is not None:
                self.folded.discard(uid(parent))
                parent.ChangeNBit(c.NBIT_OM1_FOLD,c.NBITCONTROL_SET)
            if copy:
                for i,(obj,_,_) in enumerate(moves):
                    self.d.SetActiveObject(obj,c.SELECTION_ADD if i else c.SELECTION_NEW)
        return True
    def parent(self,o,p):
        if flag(o,LOCK) or o==p or p and o in ancestors(p) or o.GetUp()==p: return
        with edit(self.d):
            mg=o.GetMg()
            self.d.AddUndo(c.UNDOTYPE_HIERARCHY_PSR,o)
            o.Remove()
            if p: o.InsertUnderLast(p)
            else: self.d.InsertObject(o)
            o.SetMg(mg)
    def duplicate(self,split=False):
        d=self.d
        obs=self.active()
        if split:
            obs=[o for o in obs if ranges.span(d,o)[0]<self.now<=ranges.span(d,o)[1]]
            for o in obs: ranges._gate_tracks(o)
        with edit(d):
            for o in obs:
                clone=o.GetClone()
                clone.InsertBefore(o)
                d.AddUndo(c.UNDOTYPE_NEWOBJ,clone)
                if split:
                    a,b=ranges.span(d,o)
                    ranges.trim(d,clone,self.now,b)
                    ranges.trim(d,o,a,self.now-1)
                d.SetActiveObject(o,c.SELECTION_SUB)
                d.SetActiveObject(clone,c.SELECTION_ADD)
        self.selected.clear()
    def marker(self,name):
        with edit(self.d):
            m=c.documents.AddMarker(self.d,None,c.BaseTime(self.now,self.fps),name)
            if m: self.d.AddUndo(c.UNDOTYPE_NEWOBJ,m)
    def move_marker(self,marker,frame):
        with edit(self.d):
            self.d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,marker)
            marker[c.TLMARKER_TIME]=c.BaseTime(frame,self.fps)
            marker.Message(c.MSG_UPDATE)
