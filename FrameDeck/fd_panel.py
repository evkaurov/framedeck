"""Cinema 4D dialog and scoped mouse / keyboard routing."""
import time, traceback
import c4d as c
import fd_draw
import fd_lang
import fd_shortcuts
from fd_inline import NumberEdit, TimeEdit
from fd_id import PLUGIN_ID
from fd_lang import tr
from fd_prefs import Prefs
from fd_model import *

KEYS={getattr(c,'KEY_'+s):s for s in 'BACKSPACE DELETE ESC HOME END PGUP PGDOWN SPACE ENTER LEFT RIGHT UP DOWN F1 F2 F3 F9 TAB'.split()}
STYLES=('ease','in','out','auto','hold','linear')
MENU=[('graph','Graph Editor     Shift+F3'),('speed','Value / Speed Graph'),('snap','Snapping'),('fit','Fit Timeline'),
      ('hide','Hide Shy Layers'),('reset_solo','Clear All Solo'),('unlock','Unlock All Layers'),
      ('colors_c4d','Colors: Cinema 4D Layers'),('colors_ae','Colors: After Effects Labels'),
      ('marker_dialog','Add Marker…'),('new_null','New Null Object'),('help','Keyboard Shortcuts'),
      ('language','Русские подсказки')]
HELP=[('P / S / R / A / T','properties, Shift adds'),('U / UU','with keys / changed'),('Alt+Shift+P / S / R / A / T','key'),
      ('[  ]','move the layer, Alt trims'),('I / O','layer start and end'),('J / K','previous / next key or marker'),
      ('B / N','work area'),('F9','Easy Ease'),('Shift+F3','Graph Editor'),('Ctrl+Shift+D','split the layer'),
      ('Ctrl + click on the time','frames or timecode'),('Alt + wheel','zoom'),('Shift + wheel','scroll'),
      ('Right click','layer or key menu')]
KEY_MENU=[('ease','Easy Ease     F9'),('in','Easy Ease In     Shift+F9'),('out','Easy Ease Out     Ctrl+Shift+F9'),
          ('linear','Linear'),('hold','Hold'),('auto','Auto Bezier'),('reverse','Time-Reverse Keyframes'),('stretch','Time Stretch…'),('copy','Copy'),('paste','Paste'),('delete','Delete Keyframes')]
OBJ_MENU=[('vis_hide','Visibility · Hide from Current Frame'),('vis_show','Visibility · Show from Current Frame'),
          ('rename','Rename…'),('dup','Duplicate     Ctrl+D'),('split_layer','Split Layer     Ctrl+Shift+D'),
          ('parent','Parent & Link…'),('label','Label Color…'),('inpoint','Trim In Point'),('outpoint','Trim Out Point'),
          ('property','Add Animated Property…'),('all','Show All Properties'),('anim','Show Animated Properties'),('delete_objects','Delete…')]

# Swatches live in a private range far above registered plugin IDs.
SWATCH=PLUGIN_ID*1000

def swatch(slot,color):
    """Register a square colour icon and return its ID for a popup entry."""
    size=32
    bmp=c.bitmaps.BaseBitmap()
    bmp.Init(size,size,32)
    alpha=bmp.AddChannel(True,False)
    r,g,b=(color>>16)&255,(color>>8)&255,color&255
    for y in range(size):
        for x in range(size):
            inside=4<=x<28 and 4<=y<28
            bmp.SetPixel(x,y,r,g,b)
            bmp.SetAlphaPixel(alpha,x,y,255 if inside else 0)
    icon=SWATCH+slot
    c.gui.UnregisterIcon(icon)
    c.gui.RegisterIcon(icon,bmp)
    return icon

def menu(items,checked=(),colors=None):
    bc=c.BaseContainer()
    for n,(value,title) in enumerate(items):
        if colors and colors.get(value) is not None: title+=f'&i{swatch(n,colors[value])}&'
        if value in checked: title+='&c&'
        bc.SetString(1001+n,title)
    index=c.gui.ShowPopupDialog(None,bc,c.MOUSEPOS,c.MOUSEPOS,c.POPUP_RIGHT)-1001
    return items[index][0] if 0<=index<len(items) else None

def input_text(title,preset=''):
    return c.gui.InputDialog(title,str(preset))

def keyname(msg):
    channel=msg.GetInt32(c.BFM_INPUT_CHANNEL)
    if channel in KEYS: return KEYS[channel]
    if 65<=channel<=90 or 48<=channel<=57: return chr(channel)
    s=msg.GetString(c.BFM_INPUT_ASC).upper()
    if s and s.isprintable():
        return {'{':'[','}':']',':':';','~':'`','_':'-'}.get(s,s)
    if 32<=channel<127: return chr(channel).upper()
    return ''

class Area(c.gui.GeUserArea):
    def __init__(self):
        super().__init__()
        self.m=None
        self.p=None
        self.font_h=15
        self.divider=417
        self.snap=False
        self.preview=self.marquee=self.drop=self.graph_range=None;self.curves={}
        self.note=''
        self.err=''
        self.searching=False
        self.busy=False
        self.record=None
        self.notice_until=0
        self.entry=None
        self.hover=None
        self.visibility={}
        self.vis_time=None
        self.prefs=Prefs()
    def editing_time(self):
        return isinstance(self.entry,TimeEdit)
    def GetMinSize(self):
        return 440,155
    def sync(self,native_change=False):
        if self.busy: return
        d=c.documents.GetActiveDocument()
        if not d: return
        if self.m is None or not self.m.d.IsAlive() or self.m.d!=d:
            self.m=Model(d)
            self.searching=False
            self.entry=self.hover=None
            self.visibility={}
        else:
            self.m.refresh()
            if self.m.lo>=self.m.end+1 or self.m.hi<=self.m.first: self.m.full()
        frame=d.GetTime().Get()
        if self.entry and self.entry.ch and (self.entry.ch.id[0] not in self.m.by or self.vis_time!=frame):
            self.entry=None
        changes=[]
        current={}
        for obj in self.m.obs:
            state=ranges.snapshot(obj)
            if not state: continue
            k=uid(obj)
            current[k]=state
            if native_change and frame==self.vis_time and not flag(obj,FORCED):
                modes=ranges.manual_change(d,obj,self.visibility.get(k),state)
                if modes is not None: changes.append((obj,modes))
        self.visibility=current
        self.vis_time=frame
        if changes:
            self.busy=True
            try:
                with edit(d):
                    for obj,modes in changes:
                        ranges.set_inside(d,obj,modes)
                        self.visibility[uid(obj)]=ranges.snapshot(obj)
            finally: self.busy=False
        self.Redraw()
    def fault(self):
        self.err=traceback.format_exc()
        print(self.err)
        self.note=self.err.splitlines()[-1][:110]
        self.notice_until=time.monotonic()+6
    def DrawMsg(self,x1,y1,x2,y2,msg):
        self.OffScreenOn()
        try:
            if not self.m: return
            self.DrawSetFont(c.FONT_STANDARD)
            self.font_h=self.DrawGetFontHeight()
            if self.record is not None: self.record.clear()
            self.p=fd_draw.Painter(self,self.GetWidth(),self.GetHeight(),self.record)
            self.p.draw()
        except Exception:
            self.fault()
            self.ClearClippingRegion()
            self.DrawSetTextCol(c.Vector(1,.6,.3),c.COLOR_TRANS)
            self.DrawText(self.note,8,3)
    def hit(self,x,y):
        if self.p:
            for a,b,q,r,op,args in reversed(self.p.hit):
                if a<=x<q and b<=y<r: return op,args
        return 'canvas',()
    def point(self,msg):
        off=self.Global2Local()
        return msg.GetInt32(c.BFM_INPUT_X)+off['x'],msg.GetInt32(c.BFM_INPUT_Y)+off['y']
    def Message(self,msg,result):
        if msg.GetId()==c.BFM_GETCURSORINFO and self.p:
            # Cursor queries are not button events and need not carry INPUT_X/Y.
            mouse=c.BaseContainer()
            if not self.GetInputState(c.BFM_INPUT_MOUSE,c.BFM_INPUT_MOUSELEFT,mouse):
                return super().Message(msg,result)
            x,y=self.point(mouse)
            op,args=self.hit(x,y)
            target=next(((a,b,q,r,kind) for a,b,q,r,kind,_ in reversed(self.p.hit)
                         if a<=x<q and b<=y<r),None)
            if self.hover!=target and not self.busy:
                self.hover=target
                self.Redraw()
            tip=tr(fd_draw.TIPS.get(args[0] if op=='heading' else op))
            if op=='label' and not self.prefs.ae_labels:
                layer=args[0].GetLayerObject(self.m.d)
                tip='Layer · '+(layer.GetName() if layer else tr('not assigned'))
            if op=='eye':
                ed,rn=ranges.eye_state(args[0])
                tip=' · '.join(tr(name)+' '+tr('on' if state else 'off') for name,state in (('Viewport',ed),('Render',rn)))
            cursor=c.MOUSE_NORMAL
            if op=='edge': tip=tr('Visibility edge · drag to move in time')
            if op in ('wa','wb','left','right','edge','value','split','nav_left','nav_right','zoom_slider'):
                cursor=c.MOUSE_ARROW_H
            elif op=='label':
                cursor=c.MOUSE_POINT_HAND
            elif op in ('work','nav','goto'):
                cursor=c.MOUSE_ARROW_H
            elif op=='scroll':
                cursor=c.MOUSE_ARROW_V
            if tip or cursor is not None:
                result.SetId(c.BFM_GETCURSORINFO)
                if cursor is not None: result.SetInt32(c.RESULT_CURSOR,cursor)
                if tip: result.SetString(c.RESULT_BUBBLEHELP,tip)
                return True
        return super().Message(msg,result)
    def action(self,op,*args):
        m=self.m
        d=m.d
        obs=m.active()
        o=args[0] if args else (obs[0] if obs else None)
        if op=='menu':
            return self.action(menu(MENU,('colors_ae' if self.prefs.ae_labels else 'colors_c4d','language' if self.prefs.russian else None)))
        if op=='search':
            self.searching=True
            m.scroll=0
        elif op=='clear_search': m.query='';m.scroll=0
        elif op=='goto':
            self.entry=TimeEdit(fd_time.display(m.now,m.fps,self.prefs.frames))
        elif op=='time_format':
            self.prefs.frames=not self.prefs.frames
            self.prefs.save()
        elif op in ('colors_c4d','colors_ae'):
            self.prefs.ae_labels=op=='colors_ae'
            self.prefs.save()
        elif op=='language':
            self.prefs.russian=fd_lang.russian=not self.prefs.russian
            self.prefs.save()
        elif op=='play': c.CallCommand(12412)
        elif op=='graph':
            m.graph=not m.graph
            m.graph_channels.clear()
            if m.graph and not any(ch for obj,ch in m.rows): m.reveal('U',force=True)
        elif op=='speed': m.graph=True;m.speed=not m.speed
        elif op=='hide': m.hide=not m.hide
        elif op=='snap': self.snap=not self.snap
        elif op=='zoom_in': m.zoom(2)
        elif op=='zoom_out': m.zoom(.5)
        elif op=='fit': m.full()
        elif op in ('undo','redo'):
            if op=='undo': d.DoUndo()
            else: d.DoRedo()
            m.selected.clear()
            m.evaluate()
        elif op=='clear': m.select(None);m.query=''
        elif op=='select_all':
            if m.selected or m.focus:
                m.selected={k for obj,ch in m.rows if ch and not flag(obj,LOCK) for k in m.all_keys(ch)}
            else:
                for a,ch in m.rows:
                    if ch is None and not flag(a,LOCK): d.SetActiveObject(a,c.SELECTION_ADD)
                c.EventAdd()
        elif op=='new_null':
            with edit(d):
                a=c.BaseObject(c.Onull)
                d.InsertObject(a)
                d.AddUndo(c.UNDOTYPE_NEWOBJ,a)
                m.select(a)
        elif op=='delete_objects' and obs:
            if c.gui.QuestionDialog(tr('Delete the selected objects and their children from the scene?')):
                with edit(d):
                    roots=[a for a in obs if not any(p in obs for p in ancestors(a))]
                    for a in roots:
                        d.AddUndo(c.UNDOTYPE_DELETEOBJ,a)
                        a.Remove()
                    m.obs=list(objects(d))
                    m.apply_solo()
                m.selected.clear()
        elif op=='rename' and o and not flag(o,LOCK):
            s=input_text('Layer Name',o.GetName())
            if s:
                with edit(d):
                    d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,o)
                    o.SetName(s)
        elif op=='marker_dialog':
            s=input_text('Marker',str(len(m.markers)+1))
            if s: m.marker(s)
        elif op=='marker':
            m.seek(o[c.TLMARKER_TIME].GetFrame(m.fps))
        elif op=='reset_solo':
            with edit(d):
                for a in m.obs:
                    if flag(a,SOLO): setflag(d,a,SOLO,False)
                m.apply_solo()
        elif op=='unlock':
            with edit(d):
                for a in m.obs:
                    if flag(a,LOCK): setflag(d,a,LOCK,False)
        elif op=='label' and o:
            targets=obs if o in obs else [o]
            if self.prefs.ae_labels:
                self.pick_label(targets,o)
            else: self.pick_layer(targets,o)
        elif op=='parent' and o:
            choices=[(-1,'None')]+[(i,str(i+1)+'. '+a.GetName()) for i,a in enumerate(m.obs) if a!=o and o not in ancestors(a)]
            v=menu(choices)
            if v is not None: m.parent(o,m.obs[v] if v>=0 else None)
        elif op=='dup': m.duplicate()
        elif op=='split_layer': m.duplicate(True)
        elif op in ('vis_hide','vis_show') and o and not flag(o,LOCK):
            with edit(d): ranges.transition(d,o,m.now,op=='vis_show')
        elif op=='inpoint': m.bars('in',m.now)
        elif op=='outpoint': m.bars('out',m.now)
        elif op=='all': m.reveal('ALL')
        elif op=='anim': m.reveal('U')
        elif op in ('eye','lock','fx','shy','solo','collapse') and o: m.toggle(o,op)
        elif op=='expand':
            if m.expanded.get(uid(o)): m.expanded[uid(o)]=set()
            else: m.reveal('ALL',only=o)
        elif op in ('watch','diamond'): m.toggle_keys(o,op=='watch')
        elif op in ('prev','next'): m.jump(1 if op=='next' else -1,o)
        elif op=='paste': m.paste()
        elif op in ('reverse','stretch'):
            import fd_retime
            if op=='reverse': fd_retime.retime(m,-1)
            else:
                s=input_text('Time Stretch (%)',100)
                if s: fd_retime.retime(m,float(s.replace(',','.').rstrip('%'))/100)
        elif op=='property' and o:
            import fd_props
            fields=fd_props.available(o)
            if fields:
                choice=menu([(i,n) for i,(n,did) in enumerate(fields)])
                if choice is not None: fd_props.create(m,o,fields[choice][1])
            else: raise ValueError(tr('This object has no numeric properties to animate.'))
        elif op in fd_draw.PRESETS:
            if not m.selection():
                self.note=tr('Select keys first')
                self.notice_until=time.monotonic()+2
                return
            mode={'kb_linear':'linear','kb_hold':'hold'}.get(op,op)
            m.change_keys(mode)
            m.evaluate()
            self.note=fd_draw.PRESETS[op]
            self.notice_until=time.monotonic()+1.5
        elif op in STYLES+('ease_in','ease_out','copy','delete'):
            m.change_keys({'ease_in':'in','ease_out':'out'}.get(op,op))
        elif op=='maximize':
            self.divider=288 if self.divider>300 else 417
        elif op=='help':
            c.gui.MessageDialog('\n'.join(f'{tr(keys)}   ·   {tr(what)}' for keys,what in HELP))
    def pick_label(self,targets,o):
        items=[('type','Default for Object Type')]+list(enumerate(LABELS))
        colors=dict(enumerate(COLORS))
        colors['type']=COLORS[default_label(o)]
        own=meta(o).GetData(LABEL) is not None
        v=menu(items,(label(o) if own else 'type',),colors)
        if v is not None:
            with edit(self.m.d):
                for a in targets: setflag(self.m.d,a,LABEL,None if v=='type' else v)
    def pick_layer(self,targets,o):
        found=list(layers(self.m.d))
        items=[(-1,'None')]+[(i,'    '*depth+layer.GetName()) for i,(layer,depth) in enumerate(found)]
        colors={i:layer_color(self.m.d,layer) for i,(layer,_) in enumerate(found)}
        colors[-1]=COLORS[0]
        current=o.GetLayerObject(self.m.d)
        now=next((i for i,(layer,_) in enumerate(found) if layer==current),-1)
        v=menu(items,(now,),colors)
        if v is not None and (v!=now or len(targets)>1):
            assign_layer(self.m.d,targets,found[v][0] if v>=0 else None)
    def context(self,op,args):
        m=self.m
        if op=='key':
            ch,refs=args
            if flag(ch.o,LOCK): return
            if not refs&m.selected: m.selected=refs.copy()
            m.focus=ch.id
            self.action(menu(KEY_MENU))
        elif op in ('object','span','left','right','edge'):
            o=args[0]
            if flag(o,LOCK): return
            if not o.GetBit(c.BIT_ACTIVE): m.select(o)
            name='Label Color…' if self.prefs.ae_labels else 'Layer…'
            self.action(menu([(k,name if k=='label' else title) for k,title in OBJ_MENU]),o)
        elif op=='marker':
            marker=args[0]
            choice=menu([('rename','Marker Name…'),('delete','Delete Marker')])
            if choice=='rename':
                s=input_text('Marker',marker.GetName())
                if s:
                    with edit(m.d):
                        m.d.AddUndo(c.UNDOTYPE_CHANGE_SMALL,marker)
                        marker.SetName(s)
            if choice=='delete':
                with edit(m.d):
                    m.d.AddUndo(c.UNDOTYPE_DELETEOBJ,marker)
                    marker.Remove()
        else: self.action('menu')
    def nearest(self,f,shift):
        if not (shift or self.snap): return round(f)
        m=self.m
        points=[m.now,*m.work,m.first,m.end]+[k for k,_ in m.markers]
        for obj,ch in m.rows:
            if ch: points.extend(ch.frames(m.fps))
            else: points.extend(ranges.span(m.d,obj))
        best=min(points,key=lambda t:abs(t-f))
        return round(best if abs(f-best)*self.p.scale<=8 else f)
    def drag(self,msg,update,repeat=False):
        # The button event is window-relative. MouseDragStart belongs to the
        # area, whose origin moves when the dialog is docked or rearranged.
        button=msg.GetInt32(c.BFM_INPUT_CHANNEL)
        sx,sy=self.point(msg)
        state=c.BaseContainer()
        flags=c.MOUSEDRAGFLAGS_DONTHIDEMOUSE
        if repeat: flags|=c.MOUSEDRAGFLAGS_NOMOVE
        self.MouseDragStart(button,sx,sy,flags)
        dx=dy=0
        moved=False
        try:
            while True:
                result,_,_,_=self.MouseDrag()
                if result==c.MOUSEDRAGRESULT_ESCAPE:
                    return None
                # Measure displacement from the original click. Do not
                # accumulate drag packets or include the panel offset.
                if self.GetInputState(c.BFM_INPUT_MOUSE,button,state):
                    px,py=self.point(state)
                    nx,ny=px-sx,py-sy
                    if (nx,ny)!=(dx,dy) and (moved or max(abs(nx),abs(ny))>=2):
                        moved=True
                        dx,dy=nx,ny
                        update(dx,dy)
                        self.Redraw()
                    elif moved and repeat and result==c.MOUSEDRAGRESULT_CONTINUE:
                        if update(dx,dy,True): self.Redraw()
                        else: time.sleep(.005)
                if result!=c.MOUSEDRAGRESULT_CONTINUE:
                    break
        finally:
            end=self.MouseDragEnd()
        return None if end==c.MOUSEDRAGRESULT_ESCAPE else (dx,dy)
    def mouse(self,msg,op,args,x,y,shift,ctrl,alt):
        m,p=self.m,self.p
        button=msg.GetInt32(c.BFM_INPUT_CHANNEL)
        if button==c.BFM_INPUT_MOUSERIGHT: return self.context(op,args)
        if button==c.BFM_INPUT_MOUSEMIDDLE: op='pan'
        if op=='scale_link':
            m.toggle_scale(args[0])
            return
        if op=='goto':
            now=m.now
            movement=self.drag(msg,lambda dx,dy:m.seek(now+dx,True))
            if movement is None: m.seek(now)
            elif movement==(0,0): self.action('time_format' if ctrl else 'goto')
            else: m.seek(m.now)
            return
        if op=='object':
            o=args[0]
            if flag(o,LOCK): return
            if msg.GetInt32(c.BFM_INPUT_DOUBLECLICK): return self.action('rename',o)
            if shift:
                m.select(o,True,ctrl)
                return
            selected=o.GetBit(c.BIT_ACTIVE)
            if not selected and not ctrl: m.select(o)
            roots=m.drag_roots(m.active() if selected else [o])
            last_scroll=0
            def reorder(dx,dy,idle=False):
                nonlocal last_scroll
                xx,yy=x+dx,y+dy
                now=time.monotonic()
                old_scroll=m.scroll
                end=p.top+p.capacity*p.rh
                if 0<=xx<p.x and p.top<=yy<p.bottom and now-last_scroll>.12:
                    direction=-1 if yy<p.top+6 else 1 if yy>=end-6 else 0
                    if direction:
                        m.scroll=max(0,min(len(m.rows)-p.capacity,m.scroll+direction))
                        last_scroll=now
                if idle and old_scroll==m.scroll: return False
                if end<=yy<p.bottom and m.scroll+p.capacity<len(m.rows): yy=end-1
                self.drop=p.drop_at(xx,yy,roots,dx)
                self.note=''
                if self.drop:
                    mode,target,_,_=self.drop
                    verb=tr({'before':'Above','after':'Below','child':'Into','root':'To the end of the list'}[mode])
                    self.note=(tr('Copy')+' · ' if ctrl else '')+verb+('  '+target.GetName() if target else '')
                return True
            result=self.drag(msg,reorder,repeat=True)
            if result is None: return
            if max(map(abs,result))<3:
                if selected or ctrl: m.select(o,False,ctrl)
            elif self.drop:
                mode,target,_,_=self.drop
                m.move_objects(roots,target,mode,copy=ctrl)
            return
        if op=='channel':
            ch=args[0]
            if flag(ch.o,LOCK): return
            if not ch.o.GetBit(c.BIT_ACTIVE): m.select(ch.o)
            m.focus=ch.id
            m.selected=(m.selected if shift else set())|m.all_keys(ch)
            return
        if op=='heading': return
        if op not in ('span','left','right','edge','value','canvas','key','handle','time','pan','split','scroll','nav','wa','wb','work','nav_left','nav_right','marker','zoom_slider'):
            return self.action(op,*args)
        if op in ('span','left','right','edge'):
            o=args[0]
            if flag(o,LOCK): return
            if not o.GetBit(c.BIT_ACTIVE) or shift or ctrl: m.select(o,shift,ctrl)
            m.selected.clear()
            a,b=ranges.span(m.d,o)
            anchor=b if op=='right' else a
            if op=='edge':
                anchor=args[1]
                boundaries={t for l,r,_,_ in ranges.segments(m.d,o) for t in (l,r+1)}
                lower=max((f for f in boundaries if f<anchor),default=a)+1
                upper=min((f for f in boundaries if f>anchor),default=b+1)-1
        if op=='key':
            ch,refs=args
            if flag(ch.o,LOCK): return
            if not ch.o.GetBit(c.BIT_ACTIVE): m.select(ch.o,ctrl=shift)
            m.focus=ch.id
            if shift and refs<=m.selected: m.selected-=refs;return
            if not refs&m.selected: m.selected=(m.selected if shift else set())|refs
            if ctrl and alt: m.change_keys('hold');return
            if ctrl: m.change_keys('linear');return
            anchor=next(iter(refs))[-1]
        if op=='value':
            ch,i=args
            if flag(ch.o,LOCK): return
            start=ch.values()[i]
            factor=.1 if ctrl else 10 if shift else 1
        if op=='marker':
            marker=args[0]
            initial=marker[c.TLMARKER_TIME].GetFrame(m.fps)
        scale=p.scale
        lo,hi=m.lo,m.hi
        if op=='zoom_slider':
            left,right,knob=args
            origin=knob if abs(x-knob)<=5 else x
        wa,wb=m.work
        now=m.now
        div=self.divider
        initial_divider=p.x
        old=m.selected.copy()
        oldscroll=m.scroll
        live=PositionPreview(m) if op=='key' else None
        if op=='value' and ch.group=='P':
            live=PositionPreview(m,(ch,i))
        if m.graph and op in ('key','handle'): self.graph_range=p.graph_range
        if op=='handle':
            ch,i,f,side,offset_x,offset_y,xx,yy=args
            if flag(ch.o,LOCK): return
            sign=-1 if side=='Left' else 1
            limit=min(((other-f)*sign for other in track_frames(ch.tracks()[i],m.fps) if (other-f)*sign>0),default=None)
            def handle(dx,dy):
                """Distance in frames and value of the handle under the pointer."""
                dist=max(.01,(offset_x+dx)*sign/scale)
                if limit: dist=min(dist,limit*.999)
                return sign*dist,-(offset_y+dy)/p.graph_scale/ch.factor
        def update(dx,dy):
            xx,yy=x+dx,y+dy
            t=round(p.frame(xx))
            delta=round(dx/scale)
            if op=='time':
                if args==('head',): t=now+delta
                m.seek(self.nearest(t,shift),True)
            elif op=='zoom_slider':
                fraction=max(0,min(1,(origin+dx-left)/(right-left)))
                total=m.end+1-m.first
                span=total/max(1,total/4)**fraction
                m.lo,m.hi=lo,hi
                m.zoom((hi-lo)/span)
            elif op in ('pan','nav','nav_left','nav_right'):
                n=dx/p.nav_scale
                m.lo,m.hi=lo,hi
                if op=='nav_left': m.lo=max(m.first,min(hi-3,lo+n))
                elif op=='nav_right': m.hi=min(m.end+1,max(lo+3,hi+n))
                else: m.pan(-dx/scale if op=='pan' else n)
            elif op=='scroll': m.scroll=round(oldscroll+dy*len(m.rows)/max(1,p.bottom-p.top))
            elif op=='split': self.divider=int(max(288,min(p.w-155,initial_divider+dx)))
            elif op=='wa': m.workarea(min(wb,wa+delta),wb)
            elif op=='wb': m.workarea(wa,max(wa,wb+delta))
            elif op=='work':
                diff=max(m.first-wa,min(m.end-wb,delta))
                m.workarea(wa+diff,wb+diff)
            elif op=='edge':
                delta=min(upper,max(lower,self.nearest(anchor+dx/scale,shift)))-anchor
                self.preview=('edge',delta,uid(o),anchor)
                self.note=f'{anchor+delta}f'
            elif op in ('span','left','right','key'):
                delta=round(self.nearest(anchor+dx/scale,shift)-anchor)
                self.preview=({'span':'shift','key':'keys'}.get(op,op),delta)
                offset=-dy/p.graph_scale if m.graph and not m.speed and abs(dy)>2 else 0
                if live: live.update(delta,offset)
                if op=='key' and m.graph: self.curves=m.moved_curves(delta,offset)
                self.note=f'{delta:+d}f'
            elif op=='handle':
                copy=ch.tracks()[i].GetClone()
                keys.set_handle(copy,f,side,*handle(dx,dy),m.fps)
                self.curves={(ch.id,i):(copy,0)}
            elif op=='value':
                v=start+dx*factor
                self.preview=('value',ch.id,i,max(0,min(100,v)) if ch.group=='T' else v)
                if live: live.show((v,))
            elif op=='marker':
                frame=max(m.first,min(m.end,self.nearest(initial+dx/scale,shift)))
                self.preview=('marker',frame,marker)
                self.note=fd_time.display(frame,m.fps,self.prefs.frames)
            elif op=='canvas':
                self.marquee=(x,y,xx,yy)
                m.selected=(old if shift else set())|{r for a,b,refs in p.dots if min(x,xx)<=a<=max(x,xx) and min(y,yy)<=b<=max(y,yy) for r in refs if not flag(m.by[r[0]],LOCK)}
        if op=='time' and not args: update(0,0)
        if op=='zoom_slider' and abs(x-knob)>5: update(0,0)
        result=None
        try:
            result=self.drag(msg,update)
        finally:
            if live: live.restore(redraw=result is None or sum(map(abs,result))<3)
        if result is None:
            m.selected=old
            if op=='time': m.seek(now)
            if op in ('wa','wb','work'): m.workarea(wa,wb)
            m.lo,m.hi=lo,hi
            self.divider=div
            return
        dx,dy=result
        click=abs(dx)+abs(dy)<3
        if op=='time': m.seek(m.now)
        elif op=='key':
            try:
                if click and not shift: m.selected=refs.copy()
                elif self.preview and self.preview[1]: m.change_keys('move',self.preview[1])
                if m.graph and not m.speed and abs(dy)>2:
                    with edit(m.d):
                        for (group,i),frames in m.selection().items():
                            track=group.tracks()[i]
                            curve=track.GetCurve()
                            m.d.AddUndo(c.UNDOTYPE_CHANGE,track)
                            for f,k in track_frames(track,m.fps).items():
                                if f in frames: k.SetValue(curve,k.GetValue()-dy/p.graph_scale/group.factor)
                            curve.SetKeyDirty()
            finally:
                if self.preview: m.evaluate()
        elif op=='handle' and not click:
            track=ch.tracks()[i]
            with edit(m.d):
                m.d.AddUndo(c.UNDOTYPE_CHANGE,track)
                keys.set_handle(track,f,side,*handle(dx,dy),m.fps)
        elif op=='marker':
            if click: m.seek(initial)
            elif self.preview and self.preview[1]!=initial: m.move_marker(marker,self.preview[1])
        elif op=='canvas' and click:
            if not shift:
                if m.graph:
                    # Deselect points, not the channels shown or Cinema objects.
                    m.graph_channels=p.graph_channels.copy()
                    m.selected.clear()
                else:
                    m.select(None)
        elif op=='edge' and self.preview and self.preview[1]:
            with edit(m.d): ranges.move_edge(m.d,o,anchor,anchor+self.preview[1])
        elif op in ('span','left','right') and self.preview and self.preview[1]: m.bars(*self.preview)
        elif op=='value':
            if click:
                self.entry=NumberEdit(ch,i,round(start,6))
                return
            m.set_value(ch,i,start+dx*factor)
            if live: live.redraw()
    def commit_number(self):
        e=self.entry
        if not e: return
        if self.editing_time():
            frame=e.frame(self.m.fps,self.m.now)
            self.entry=None
            if frame is not None: self.m.seek(frame)
            return
        o=self.m.by.get(e.ch.id[0])
        ch=self.m.chans(o).get(e.ch.group) if o else None
        if ch and e.text!=str(round(ch.values()[e.index],6)):
            self.m.set_value(ch,e.index,e.value())
        self.entry=None
    def InputEvent(self,msg):
        if not self.m or not self.p or self.busy: return False
        if not self.m.d.IsAlive() or self.m.d!=c.documents.GetActiveDocument():
            self.sync()
            return False
        device=msg.GetInt32(c.BFM_INPUT_DEVICE)
        button=msg.GetInt32(c.BFM_INPUT_CHANNEL)
        mods=msg.GetInt32(c.BFM_INPUT_QUALIFIER)
        shift,ctrl,alt=(bool(mods&q) for q in (c.QSHIFT,c.QCTRL,c.QALT))
        if device==c.BFM_INPUT_MOUSE and button not in (c.BFM_INPUT_MOUSEWHEEL,c.BFM_INPUT_MOUSELEFT,c.BFM_INPUT_MOUSERIGHT,c.BFM_INPUT_MOUSEMIDDLE): return False
        if not msg.GetInt32(c.BFM_INPUT_VALUE): return False
        self.busy=True
        self.note=''
        try:
            if device==c.BFM_INPUT_KEYBOARD:
                key=keyname(msg)
                if self.entry:
                    action=self.entry.key(key,msg.GetString(c.BFM_INPUT_ASC),ctrl,shift)
                    if action=='cancel': self.entry=None
                    elif action=='commit' or key=='TAB': self.commit_number()
                    return True
                if self.searching:
                    s=msg.GetString(c.BFM_INPUT_ASC)
                    if key in ('ENTER','ESC','TAB'):
                        self.searching=False
                        if key=='ESC': self.m.query=''
                    elif key=='BACKSPACE': self.m.query=self.m.query[:-1]
                    elif key=='DELETE' or (ctrl and key=='A'): self.m.query=''
                    elif s and s.isprintable() and not ctrl and not alt: self.m.query+=s
                    self.m.scroll=0
                    return True
                return bool(fd_shortcuts.handle(self,key,shift,ctrl,alt))
            if device!=c.BFM_INPUT_MOUSE: return False
            x,y=self.point(msg)
            if self.entry:
                if self.hit(x,y)[0]=='number': return True
                self.commit_number()
            if button==c.BFM_INPUT_MOUSEWHEEL:
                direction=1 if msg.GetInt32(c.BFM_INPUT_VALUE)>0 else -1
                if alt or ctrl: self.m.zoom(1.4**direction,self.p.frame(x))
                elif shift: self.m.pan(-direction*(self.m.hi-self.m.lo)*.12)
                else: self.m.scroll-=3*direction
            else:
                self.searching=False
                self.mouse(msg,*self.hit(x,y),x,y,shift,ctrl,alt)
            return True
        except ValueError as exc:
            self.note=str(exc)
            self.notice_until=time.monotonic()+5
            return True
        except Exception:
            self.fault()
            return True
        finally:
            self.preview=self.marquee=self.drop=self.graph_range=None;self.curves={}
            if time.monotonic()>self.notice_until: self.note=''
            self.busy=False
            self.sync()

class Timeline(c.gui.GeDialog):
    def __init__(self):
        super().__init__()
        self.area=Area()
    def CreateLayout(self):
        self.SetTitle('FrameDeck  |  Timeline')
        self.GroupBorderSpace(0,0,0,0)
        self.AddUserArea(1001,c.BFH_SCALEFIT|c.BFV_SCALEFIT)
        self.AttachUserArea(self.area,1001)
        return True
    def InitValues(self):
        self.area.sync()
        self.SetTimer(100)
        return True
    def CoreMessage(self,mid,msg):
        if mid in (c.EVMSG_CHANGE,c.EVMSG_TIMECHANGED) and self.IsOpen():
            try: self.area.sync(mid==c.EVMSG_CHANGE)
            except Exception: self.area.fault()
        return super().CoreMessage(mid,msg)
    def Timer(self,msg):
        a=self.area
        if a.busy or not self.IsVisible(): return
        d=c.documents.GetActiveDocument()
        if not d: return
        if not a.m or not a.m.d.IsAlive() or a.m.d!=d: a.sync()
        elif a.m.now!=d.GetTime().GetFrame(d.GetFps()):
            if not a.editing_time(): a.entry=None
            a.m.now=d.GetTime().GetFrame(d.GetFps())
            a.Redraw()
        if a.hover and not a.busy:
            state=c.BaseContainer()
            if a.GetInputState(c.BFM_INPUT_MOUSE,c.BFM_INPUT_MOUSELEFT,state):
                x,y=a.point(state)
                if not (0<=x<a.GetWidth() and 0<=y<a.GetHeight()):
                    a.hover=None
                    a.Redraw()
        if a.note and time.monotonic()>a.notice_until:
            a.note=''
            a.Redraw()
