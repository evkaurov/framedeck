"""Native drawing and hit regions share the same geometry."""
import math
from functools import lru_cache
import c4d as c
from fd_model import *
from fd_icons import icon, object_icon
from fd_lang import tr
from fd_presets import LABELS as PRESETS, INFLUENCE

BG=0x1D1D1D
ROW=0x333333
PROP=0x292929
HEAD=0x252525
EDGE=0x141414
INK=0xD2D2D2
MUTED=0xA4A4A4
BLUE=0x54A7FF
ACCENT=0x3694ED
GOLD=0xF4C854
AXES=(0xF37772,0x89D875,0x639FFD)
SWITCHES=('shy','collapse','fx')
SYMBOLS={'collapse':'hierarchy','fx':'power'}
SWITCH_WIDTH=17*len(SWITCHES)+10
TIME_WIDTH=104
# English source text. fd_lang.tr() translates it when it is shown.
TIPS=dict(eye='Video · visible in viewport and render',solo='Solo',lock='Lock · protect from edits in FrameDeck',
          shy='Shy · hide from the list',collapse='Collapse or expand child objects',
          fx='Turn the generator or deformer on or off',scale_link='Link or unlink the Scale axes',
          graph='Graph Editor   Shift+F3',speed='Switch between value graph and speed graph',
          snap='Snap to keys and edges',play='Play   Space',search='Search   Ctrl+F',
          goto='Current time · drag, or click to type   Alt+Shift+J · Ctrl+click switches the format',
          marker_dialog='Add marker',hide='Hide shy layers',fit='Show the whole range',menu='Panel menu',
          help='Keyboard shortcuts',zoom_in='Zoom in   =',zoom_out='Zoom out   −',zoom_slider='Time zoom',
          ease='Easy Ease   F9',ease_in='Easy Ease In   Shift+F9',ease_out='Easy Ease Out   Ctrl+Shift+F9',
          hold='Hold',linear='Linear',split='Drag to resize the columns',time='Current time',
          key='Key · drag to move in time',span='Move the layer with its keys',left='In',right='Out',
          value='Drag to change · Ctrl slower · Shift faster · Click to type',
          watch='Turn animation on or off',diamond='Add or remove a key',label='Label Color',
          expand='Show properties',work='Work Area · B / N',wa='Work area start · B',wb='Work area end · N',
          nav='Scroll the ruler',nav_left='Start of the visible range',nav_right='End of the visible range')
TIPS.update(PRESETS)
@lru_cache(maxsize=256)
def col(n):
    return c.Vector((n>>16)/255,((n>>8)&255)/255,(n&255)/255)
def shade(n,t):
    return sum(min(255,int(((n>>b)&255)*t))<<b for b in (16,8,0))

def tone(n,scale,lift):
    return sum(max(0,min(255,round(((n>>b)&255)*scale+lift)))<<b for b in (16,8,0))
def mix(a,b,t):
    """Blend two colours, t is the share of the first one."""
    return sum(round(((a>>s)&255)*t+((b>>s)&255)*(1-t))<<s for s in (16,8,0))

def bar_fill(color,selected,at=.5):
    """Bar colour measured in After Effects 2027. at runs from top to bottom.

    An unselected bar is flat and half blended with the row. A selected one is
    brighter and darkens slightly towards the bottom.
    """
    return tone(color,.79-.12*at,29) if selected else tone(color,.51,23)

def luminance(n):
    return (.299*(n>>16)+.587*((n>>8)&255)+.114*(n&255))/255

def hierarchy_indent(depth, names_end):
    # Leave room for the object symbol and a readable part of the name.
    return min(max(0, depth)*16, max(0, names_end-206))

class Painter:
    def __init__(self,area,w,h,record=None):
        self.u=area
        self.w=w
        self.h=h
        self.rec=record
        self.m=area.m
        self.hit=[]
        self.dots=[]
        self.graph_channels=set()
        self.rh=max(20,area.font_h+4)
        self.top=68
        self.bottom=h-25
        self.x=min(max(288,area.divider),max(238,w-155))
        self.tw=max(1,w-self.x-13)
        # Reserve a grip plus a pixel on both sides. hi is exclusive.
        self.origin=self.x+7
        self.axis=max(1,self.tw-14)
        self.scale=self.axis/max(1,self.m.hi-self.m.lo-1)
        self.nav_scale=self.axis/max(1,self.m.end-self.m.first)
        self.capacity=max(0,int((self.bottom-self.top)/self.rh))
        self.coords={}
        # Interface units in one screen pixel: 1 at 100% scale, 2/3 at 150%.
        self.pixel=1/(area.GetPixelRatio() or 1)
    def rect(self,x,y,w,h,color):
        if w<=0 or h<=0: return
        self.u.DrawSetPen(col(color))
        self.u.DrawRectangle(round(x),round(y),round(x+w)-1,round(y+h)-1)
        if self.rec is not None: self.rec.append(('rect',x,y,w,h,color))
    def line(self,x,y,xx,yy,color):
        self.u.DrawSetPen(col(color))
        self.u.DrawLine(round(x),round(y),round(xx),round(yy))
        if self.rec is not None: self.rec.append(('line',x,y,xx,yy,color))
    def poly(self,pts,color):
        self.u.DrawSetPen(col(color))
        self.u.DrawPolyFill([float(v) for pt in pts for v in pt],True)
        if self.rec is not None: self.rec.append(('poly',pts,color))
    def snap(self,v):
        """Nearest whole screen pixel, rounded the way Cinema rounds rectangles."""
        return math.floor(v/self.pixel+.5+1e-6)*self.pixel
    def hair(self,x,y,w,h,color):
        """Fill an edge line on whole screen pixels, at least one pixel thick."""
        if w<=0 or h<=0: return
        px=self.pixel
        left,top=self.snap(x),self.snap(y)
        right,low=max(left+px,self.snap(x+w)),max(top+px,self.snap(y+h))
        if px==1: self.rect(left,top,right-left,low-top,color)
        else:
            # Cinema puts polygon coordinates half a unit off the rectangles.
            left,top,right,low=(v-.5 for v in (left,top,right,low))
            self.poly([(left,top),(right,top),(right,low),(left,low)],color)
    def bar(self,left,right,y,color,selected,muted,start,end):
        """Draw one visible section and return its middle colour.

        After Effects lights the top and left edges and shades the bottom and right
        ones. Each line is one unit thick. At 150% that takes two screen pixels of
        slightly different brightness, measured on AE 2027.
        """
        r=self.rh-1
        left,right=round(left),round(right)
        w=right-left
        if muted: color=shade(color,.55)
        fill=bar_fill(color,selected)
        if selected:
            for i in range(r): self.rect(left,y+i,w,1,bar_fill(color,True,i/max(1,r-1)))
        else: self.rect(left,y,w,r,fill)
        px=self.pixel
        line=max(1,math.floor(1/px+1e-6))*px
        soft=px if line<1-1e-6 else 0
        light=tone(bar_fill(color,selected,0),.64,92) if selected else tone(fill,.955,12)
        dark=shade(bar_fill(color,selected,1),.9 if selected else .82)
        a,b=self.snap(left),self.snap(right)
        top,low=self.snap(y),self.snap(y+r)
        wide=w>6
        if start and wide:
            self.hair(a,top,line,low-top,light)
            if soft: self.hair(a+line,top,soft,low-top,mix(light,fill,.5))
        if end and wide:
            self.hair(b-line,top,line,low-top,dark)
            if soft: self.hair(b-line-soft,top,soft,low-top,mix(dark,fill,.3))
        self.hair(a,top,b-a,line,light)
        self.hair(a,low-line,b-a,line,dark)
        if soft:
            self.hair(a,top+line,b-a,soft,mix(light,fill,.2) if selected else tone(fill,.81,9))
            self.hair(a,low-line-soft,b-a,soft,shade(bar_fill(color,selected,1),.84 if selected else .77))
        return fill
    def clip(self,x,y,w,h):
        self.u.SetClippingRegion(round(x),round(y),max(1,round(w)),max(1,round(h)))
        if self.rec is not None: self.rec.append(('clip',x,y,w,h))
    def reset(self):
        self.u.ClearClippingRegion()
        if self.rec is not None: self.rec.append(('reset',))
    def text(self,s,x,y,color=INK,width=None,align='l',big=False):
        s=str(s)
        if not s or width is not None and width<6: return
        u=self.u
        u.DrawSetFont(c.FONT_BOLD if big else c.FONT_STANDARD)
        measure=u.DrawGetTextWidth
        if width and measure(s)>width:
            lo,hi=0,len(s)
            while hi-lo>1:
                n=(lo+hi)//2
                if measure(s[:n]+'…')<=width: lo=n
                else: hi=n
            s=s[:lo]+'…'
        if align=='r': x-=measure(s)
        elif align=='c': x-=measure(s)/2
        u.DrawSetTextCol(col(color),c.COLOR_TRANS)
        u.DrawText(s,round(x),round(y-u.DrawGetFontHeight()/2))
        if self.rec is not None: self.rec.append(('text',s,x,y,color,13 if big else 12))
    def region(self,x,y,w,h,op,*args):
        if w>0 and h>0: self.hit.append((x,y,x+w,y+h,op,args))
    def hot(self,x,y):
        hit=getattr(self.u,'hover',None)
        if not hit: return False
        a,b,q,r,op=hit
        return op not in ('object','channel','canvas','time','span','work','nav') and a<=x<q and b<=y<r
    def button(self,x,y,name,op=None,on=False,size=16):
        if on or self.hot(x,y): self.rect(x-10,y-10,21,20,0x314860 if on else 0x444444)
        else: self.u.DrawSetPen(col(HEAD))
        icon(self,name,x,y,BLUE if on else INK,size)
        self.region(x-11,y-11,22,22,op or name)
    def px(self,f):
        return round(self.origin+(f-self.m.lo)*self.scale)
    def frame(self,x):
        return self.m.lo+(x-self.origin)/self.scale
    def draw(self):
        m,u,w,h,x=self.m,self.u,self.w,self.h,self.x
        self.rect(0,0,w,h,BG)
        self.rect(0,0,x,44,HEAD)
        ink=0xA9DBFF if self.hot(10,13) else BLUE
        frames=u.prefs.frames
        self.region(0,0,129,44,'goto')
        if u.editing_time(): self.field(9,1,TIME_WIDTH,23,u.entry,True)
        else: self.text(fd_time.display(m.now,m.fps,frames),10,13,ink,TIME_WIDTH,big=True)
        self.text(f'{fd_time.display(m.now,m.fps,not frames)}  ({m.fps:.2f} fps)',10,32,ink,120)
        buttons=[('shy','hide',m.hide),('snap','snap',u.snap),('graph','graph',m.graph),('menu','menu',False)]
        sw=x-137-25*len(buttons)
        if sw>33:
            self.rect(133,11,sw,23,0x151515)
            icon(self,'search',146,22,MUTED)
            self.text(m.query+('│' if u.searching else ''),160,22,INK,sw-32)
            if u.searching: self.rect(133,33,sw,1,BLUE)
            if m.query:
                self.text('×',133+sw-12,22,MUTED,12,'c')
                self.region(133+sw-19,10,19,25,'clear_search')
            self.region(133,9,sw-(19 if m.query else 0),27,'search')
        for i,(name,op,on) in enumerate(buttons):
            self.button(x-13-(len(buttons)-1-i)*25,22,name,op,on)
        self.rect(0,44,x,24,ROW)
        for i,name in enumerate(('eye','solo','lock')):
            icon(self,name,10+i*17,56,MUTED,13)
        icon(self,'label',95,56,MUTED,13)
        self.text('#',117,56,MUTED,18,'c')
        show_switches=x>=284+SWITCH_WIDTH
        self.names_end=x-SWITCH_WIDTH if show_switches else x
        self.text('Layer Name',138,56,INK,self.names_end-140)
        if show_switches:
            for j,n in enumerate(SWITCHES):
                cx=self.names_end+10+j*17
                icon(self,SYMBOLS.get(n,n),cx,56,MUTED,13)
                self.region(cx-8,44,16,23,'heading',n)
        self.ruler()
        self.rect(0,67,w,1,EDGE)
        m.scroll=max(0,min(max(0,len(m.rows)-self.capacity),m.scroll))
        self.indices={uid(o):i+1 for i,o in enumerate(m.obs)}
        for i,(o,ch) in enumerate(m.rows[m.scroll:m.scroll+self.capacity]):
            self.row(o,ch,self.top+i*self.rh)
        if not m.rows:
            self.text(tr('No matches' if m.query else 'The scene has no objects yet'),18,self.top+22,MUTED,x-30)
        if m.graph: self.graph()
        self.overlay()
        self.rect(x-2,0,2,h,EDGE)
        # Keep keys at the first visible frame clickable.
        self.region(x-5,0,5,h,'split')
        self.rect(w-12,0,12,h,HEAD)
        if len(m.rows)>self.capacity:
            bh=self.bottom-self.top
            self.rect(w-10,self.top+bh*m.scroll/len(m.rows),7,max(9,bh*self.capacity/len(m.rows)),0x5A5A5A)
            self.region(w-12,self.top,12,bh,'scroll')
        self.work_handles()
        self.footer()
    def work_handles(self):
        for frame,side,op in zip(self.m.work,(-1,1),('wa','wb')):
            if not self.m.lo<=frame<=self.m.hi-1: continue
            edge=self.px(frame)
            self.grip(edge,side,op,52,14)
    def grip(self,edge,side,op,y,h):
        left=edge-6 if side<0 else edge
        color=0xA9DBFF if self.hot(left+3,y+h//2) else ACCENT
        self.rect(left,y+2,6,h-4,color)
        for inset in (1,2):
            start=left+inset if side<0 else left
            self.rect(start,y+2-inset,6-inset,1,color)
            self.rect(start,y+h-3+inset,6-inset,1,color)
        self.region(left,y,6,h,op)
    def ticks(self):
        m,frames=self.m,self.u.prefs.frames
        self.u.DrawSetFont(c.FONT_STANDARD)
        widest=max(map(self.u.DrawGetTextWidth,
                       [fd_time.display(f,m.fps,True) for f in (m.first,m.end)] if frames else ('00:00f','0:00:00')))
        return fd_time.ticks(m.lo,m.hi,self.tw,m.fps,frames,max(70,widest+14))
    def ruler(self):
        m,x,w=self.m,self.x,self.tw
        self.rect(x,0,w,68,HEAD)
        self.rect(x,4,w,10,0x121212)
        nav=lambda f:round(self.origin+(f-m.first)*self.nav_scale)
        a,b=nav(m.lo),nav(m.hi-1)
        self.rect(a,4,b-a,10,0x565656)
        self.region(x,0,w,17,'nav')
        self.grip(a,-1,'nav_left',4,10)
        self.grip(b,1,'nav_right',4,10)
        self.region(x,17,w,51,'time')
        for f,major,s in self.ticks():
            xx=self.px(f)
            if xx>=x+w: continue
            self.line(xx,43 if major else 48,xx,51,0x909090 if major else 0x666666)
            if major:
                # A cut number reads as another frame, so omit it instead.
                if xx+4+self.u.DrawGetTextWidth(s)<=x+w: self.text(s,xx+4,31,MUTED)
                self.line(xx,self.top,xx,self.bottom,0x2C2C2C)
        a,b=map(self.px,m.work)
        self.clip(x,51,w,16)
        self.rect(x,52,w,15,0x171717)
        a,b=max(x,a),min(x+w,b)
        self.rect(a,52,b-a,14,0x626262)
        self.region(a,52,b-a,14,'work')
        self.reset()
        preview=self.u.preview
        for f,marker in m.markers:
            if preview and preview[0]=='marker' and preview[2]==marker: f=preview[1]
            xx=self.px(f)
            if x<=xx<x+w:
                self.u.DrawSetPen(col(HEAD))
                icon(self,'marker',xx,45,GOLD,14)
                self.text(marker.GetName(),xx+8,45,GOLD,min(110,x+w-xx-9))
                self.region(xx-6,37,14,15,'marker',marker)
    def cell(self,x,y):
        self.rect(x-6,y-7,12,14,0x101010)
        self.rect(x-7,y-6,14,12,0x101010)
    def drop_at(self,xx,yy,roots,dx):
        m=self.m
        if not (0<=xx<self.x and self.top<=yy<self.bottom): return None
        index=int((yy-self.top)//self.rh)+m.scroll
        if index>=m.scroll+self.capacity and index<len(m.rows): return None
        if index>=len(m.rows):
            return ('root',None,len(m.rows),0)
        target,ch=m.rows[index]
        if ch: return None
        offset=(yy-self.top)%self.rh
        depth=sum(1 for _ in ancestors(target))
        # Dragging a child to the left across its own branch exits that branch.
        if target.GetUp() and (xx<135+hierarchy_indent(depth,self.names_end)
                               or (target in roots and dx<=-28)):
            target=target.GetUp()
            depth-=1
            while depth and xx<135+hierarchy_indent(depth,self.names_end):
                target=target.GetUp()
                depth-=1
            mode='after'
        elif offset<self.rh*.25: mode='before'
        elif offset>=self.rh*.75: mode='after'
        else: mode='child'
        if not m.can_drop(roots,target,mode): return None
        if mode=='after':
            index+=1
            while index<len(m.rows):
                nxt=m.rows[index][0]
                if nxt!=target and target not in ancestors(nxt): break
                index+=1
        return (mode,target,index,hierarchy_indent(depth,self.names_end))
    def row(self,o,ch,y):
        x,m,r=self.x,self.m,self.rh
        cy=y+r/2
        selected=o.GetBit(c.BIT_ACTIVE)
        locked=flag(o,LOCK)
        color=object_color(m.d,o,self.u.prefs.ae_labels)
        bg=(0x383F46 if m.focus==ch.id else PROP) if ch else (0x515151 if selected else ROW)
        self.rect(0,y+r-1,x+self.tw,1,0x0E0E0E)
        self.rect(0,y,x,r-1,bg)
        self.rect(x,y,self.tw,r-1,0x282828 if ch else (0x373737 if selected else 0x2E2E2E))
        # Cinema composites transparent bitmap pixels against the current pen.
        self.u.DrawSetPen(col(bg))
        preview=self.u.preview
        shift=preview[1] if preview and preview[0]=='shift' and selected and not locked else 0
        if ch:
            self.property(o,ch,y)
        else:
            self.region(0,y,x,r,'object',o)
            editor,render=ranges.eye_state(o)
            fields=[('eye',editor or render),('solo',flag(o,SOLO)),('lock',locked)]
            for j,(n,on) in enumerate(fields):
                xx=10+j*17
                self.cell(xx,cy)
                if n=='eye' and editor!=render:
                    self.text('V' if editor else 'R',xx,cy,GOLD,14,'c')
                elif on or self.hot(xx,cy): icon(self,n,xx,cy,INK if on else 0x8A8A8A,12)
                self.region(xx-8,y,16,r,n,o)
            self.u.DrawSetPen(col(bg))
            icon(self,'down' if m.opened(o) else 'right',78,cy,INK,12)
            self.region(70,y,16,r,'expand',o)
            self.rect(89,cy-6,12,12,color)
            self.region(86,y,18,r,'label',o)
            self.text(self.indices[uid(o)],119,cy,INK,27,'c')
            indent=hierarchy_indent(sum(1 for _ in ancestors(o)),self.names_end)
            if indent>=16:
                stem=143+indent-16
                self.line(stem,y,stem,cy,0x777777)
                self.line(stem,cy,stem+6,cy,0x777777)
            drop=self.u.drop
            highlight=drop and drop[0]=='child' and drop[1]==o
            if highlight: self.rect(132+indent,y,self.names_end-132-indent,r,0)
            self.u.DrawSetPen(col(0 if highlight else bg))
            object_icon(self,o,143+indent,cy)
            name_color=0xFFFFFF if highlight else (0xFFB940 if drop and selected else (0xFFFFFF if selected else INK))
            self.text(o.GetName(),155+indent,cy,name_color,self.names_end-158-indent)
            if self.names_end<x:
                for j,n in enumerate(SWITCHES):
                    xx=self.names_end+10+j*17
                    if n=='collapse' and not o.GetDown(): continue
                    if n=='fx' and not o.GetInfo()&(c.OBJECT_GENERATOR|c.OBJECT_MODIFIER): continue
                    self.cell(xx,cy)
                    if n=='shy':
                        icon(self,'shy_down' if flag(o,SHY) else 'shy',xx,cy,INK,14)
                    else:
                        active=uid(o) in m.folded if n=='collapse' else bool(o[c.ID_BASEOBJECT_GENERATOR_FLAG])
                        icon(self,SYMBOLS[n],xx,cy,(BLUE if n=='collapse' else INK) if active else 0x8A8A8A,13)
                    self.region(xx-8,y,16,r,n,o)
        if m.graph: return
        self.clip(x,y,self.tw,r)
        if not ch:
            a0,b0=ranges.span(m.d,o)
            segments=[list(s) for s in ranges.segments(m.d,o)]
            animated=ranges.animated(o)
            if preview and not locked:
                action,delta=preview[:2]
                if action=='shift' and selected:
                    a0+=delta; b0+=delta
                    for s in segments: s[0]+=delta; s[1]+=delta
                elif action=='left' and selected and not segments:
                    a0=min(b0,a0+delta)
                elif action=='right' and selected and not segments:
                    b0=max(a0,b0+delta)
                elif action=='left' and selected and segments:
                    old=a0
                    a0=min(b0,a0+delta)
                    if segments[0][0]==old: segments[0][0]=min(segments[0][1],a0)
                    segments=[ [max(s[0],a0),*s[1:]] for s in segments if s[1]>=a0 ]
                elif action=='right' and selected and segments:
                    old=b0
                    b0=max(a0,b0+delta)
                    if segments[-1][1]==old: segments[-1][1]=max(segments[-1][0],b0)
                    segments=[ [s[0],min(s[1],b0),*s[2:]] for s in segments if s[0]<=b0 ]
                elif action=='edge' and len(preview)>=4 and preview[2]==uid(o):
                    frame=preview[3]
                    for s in segments:
                        if s[0]==frame: s[0]+=delta
                        if s[1]+1==frame: s[1]+=delta
            if segments:
                l,h=self.px(a0),self.px(b0+1)
                self.rect(l,y,h-l,r-1,0x202020)
                self.region(max(l,x),y,min(x+self.tw,h)-max(l,x),r,'span',o)
                muted=ranges.muted(o)
                for i,(a,b,ed,ren) in enumerate(segments):
                    l1,h1=self.px(a),self.px(b+1)
                    left,right=max(x,l1),min(x+self.tw,h1)
                    if right>left and (ed or ren):
                        fill=self.bar(left,right,y,color,selected,muted,l1>=x,h1<=x+self.tw)
                        if muted:
                            # Clip diagonal strokes to this section and the timeline.
                            self.clip(left,y+1,right-left,r-3)
                            for xx in range(int(left)-r,int(right)+r,7):
                                self.line(xx,y+r-2,xx+r,y+1,shade(fill,.75))
                            self.reset()
                            self.clip(x,y,self.tw,r)
                        if right-left>48:
                            suffix='' if ed and ren else ' · V' if ed else ' · R'
                            dark=luminance(fill)<.46
                            self.text(o.GetName()+suffix,left+7,cy,INK if dark else 0x1E2229,right-left-13)
                if animated:
                    for frame in sorted({v for s in segments for v in (s[0],s[1]+1)}):
                        xx=self.px(frame)
                        if not x<=xx<=x+self.tw: continue
                        self.rect(xx-2,y,5,5,GOLD)
                        if frame not in (a0,b0+1): self.region(xx-3,y,7,r,'edge',o,frame)
            else:
                l,h=self.px(a0),self.px(b0+1)
                self.rect(l,y,h-l,r-1,0x202020)
                self.region(max(l,x),y,min(x+self.tw,h)-max(l,x),r,'span',o)
            l,h=self.px(a0),self.px(b0+1)
            if x<=l<x+self.tw: self.region(l-2,y,7,r,'left',o)
            if b0==m.end and m.hi==m.end+1: h=min(h,x+self.tw)
            if x<h<=x+self.tw: self.region(h-5,y,7,r,'right',o)
            if not m.opened(o):
                fs=set()
                for t in o.GetCTracks():
                    if not ranges.is_gate(t): fs.update(track_frames(t,m.fps))
                mark=shade(bar_fill(color,selected),.45)
                for f in fs:
                    f+=shift
                    if m.lo<=f<m.hi:
                        shown=any(s[0]<=f<=s[1] and (s[2] or s[3]) for s in segments)
                        self.rect(self.px(f)-1,cy-3,3,7,mark if shown else shade(color,.55))
        else:
            self.u.DrawSetPen(col(0x282828))
            for f,items in ch.frames(m.fps).items():
                refs={(*ch.id,i,f) for i,k in items}
                selected=bool(refs&m.selected)
                delta=preview[1] if selected and preview and preview[0]=='keys' else shift
                xx=self.px(f+delta)
                if xx<x-1 or xx>x+self.tw: continue
                style=keys.key_style(items[0][1])
                name={'ease':'ease','in':'ease_in','out':'ease_out','hold':'hold','auto':'auto'}.get(style,'diamond')
                icon(self,name,xx,cy,BLUE if selected else 0xD2D2D2,14)
                self.dots.append((xx,cy,refs))
                self.region(xx-6,cy-7,13,15,'key',ch,refs)
        self.reset()
    def property(self,o,ch,y):
        cy=y+self.rh/2
        x=self.x
        ts=ch.tracks()
        keyed=any(ts)
        self.region(0,y,x,self.rh,'channel',ch)
        if keyed:
            for xx,n,op in [(11,'prev','prev'),(28,'diamond' if self.m.now in ch.frames(self.m.fps) else 'diamond_empty','diamond'),(45,'next','next')]:
                icon(self,n,xx,cy,BLUE if n=='diamond' else MUTED,12)
                self.region(xx-8,y,16,self.rh,op,ch)
        icon(self,'stopwatch',96,cy,BLUE if keyed else MUTED,15)
        self.region(86,y,20,self.rh,'watch',ch)
        start=max(158,min(249,x-191))
        if ch.group=='S':
            self.text(ch.title,111,cy,INK,start-134)
            linked=self.m.scale_linked(ch)
            if linked or self.hot(start-12,cy):
                icon(self,'parent',start-12,cy,BLUE if linked else 0x8A8A8A,14)
            self.region(start-21,y,18,self.rh,'scale_link',ch)
        else: self.text(ch.title,111,cy,INK,start-115)
        vs=list(ch.values())
        preview=self.u.preview
        if preview and preview[:2]==('value',ch.id):
            vs=self.m.scaled_values(ch,preview[2],preview[3])
        entry=getattr(self.u,'entry',None)
        field=None
        xx=start
        editing=bool(entry and entry.ch and entry.ch.id==ch.id)
        for i,v in enumerate(vs):
            last=i==len(vs)-1
            val=f'{v:.1f}'+(ch.suffix if last else ',')
            width=min(self.u.DrawGetTextWidth(val)+4,max(0,(x-6-xx)/(len(vs)-i)))
            if editing and entry.index==i:
                field=(xx,width)
                width=max(width,42,self.u.DrawGetTextWidth(entry.text)+12)+6
            else:
                self.text(val,xx,cy,0xA9DBFF if self.hot(xx,cy) else BLUE,width)
            self.region(xx-1,y,min(width,x-4-xx),self.rh,'value',ch,i)
            xx+=width
        if field:
            left,width=field
            measure=self.u.DrawGetTextWidth
            width=min(x-start-3,max(42,width,measure(entry.text)+12))
            if left+width>x-4:
                left=x-width-4
                self.rect(start-2,y,x-start-1,self.rh-1,PROP)
            self.field(left,y,width,self.rh,entry)
    def field(self,left,y,width,h,entry,big=False):
        self.u.DrawSetFont(c.FONT_BOLD if big else c.FONT_STANDARD)
        measure=self.u.DrawGetTextWidth
        self.rect(left-1,y+1,width+2,h-2,BLUE)
        self.rect(left,y+2,width,h-4,0x101010)
        s=entry.text
        caret=entry.caret
        while caret and measure(s[:caret])>width-10:
            s=s[1:]
            caret-=1
        while s and measure(s)>width-8: s=s[:-1]
        if entry.selected: self.rect(left+2,y+2,width-4,h-4,0x215F9C)
        at=left+4+measure(s[:caret])
        self.text(s,left+4,y+h/2,0xFFFFFF,width-7,big=big)
        if not entry.selected: self.rect(at,y+3,1,h-6,0xFFFFFF)
        self.region(left,y,width,h,'number')
    def graph(self):
        m,x,w=self.m,self.x,self.tw
        height=self.bottom-self.top
        y0,y1=self.top+min(27,height//4),self.bottom-min(25,height//4)
        if y1-y0<20: return
        self.rect(x,self.top,w,self.bottom-self.top,0x202020)
        self.region(x,self.top,w,self.bottom-self.top,'canvas')
        focused={a[:2] for a in m.selected}
        if not focused: focused=m.graph_channels
        if not focused and m.focus: focused={m.focus}
        groups=[ch for o,ch in m.rows if ch and (ch.id in focused if focused else o.GetBit(c.BIT_ACTIVE))]
        self.graph_channels={ch.id for ch in groups}
        curves=[]
        for ch in groups:
            for i,t in enumerate(ch.tracks()):
                if not t or not t.GetCurve().GetKeyCount(): continue
                # A dragged key or handle is drawn from a copy of its track.
                t,delta=self.u.curves.get((ch.id,i),(t,0))
                frames=track_frames(t,m.fps)
                def value(f):
                    v=t.GetCurve().GetValue(c.BaseTime(round(f*1000),m.fps*1000),m.fps)
                    return v*ch.factor
                samples=[]
                for dx in range(0,w+1,3):
                    f=self.frame(x+dx)
                    v=(value(f+.05)-value(f-.05))*m.fps*10 if m.speed else value(f)
                    samples.append((x+dx,v))
                curves.append((ch,i,t,frames,samples,delta))
        if not curves:
            self.text(tr('Select a property with keys'),x+w/2,(y0+y1)/2,MUTED,w-18,'c')
            return
        vals=[v for *_,samples,_ in curves for _,v in samples]
        low,high=min(vals),max(vals)
        if high-low<.001: high+=1;low-=1
        # The scale stands still under the pointer during a drag.
        low,high=self.graph_range=self.u.graph_range or (low,high)
        scale=(y1-y0)/(high-low)
        self.graph_scale=scale
        py=lambda val:y1-(val-low)*scale
        self.clip(x,self.top,w,self.bottom-self.top)
        divisions=max(1,min(5,int((y1-y0)/self.rh)))
        for j in range(divisions+1):
            v=low+j*(high-low)/divisions
            self.line(x,py(v),x+w,py(v),0x404040)
            self.text(f'{v:.1f}',x+5,py(v)-8,MUTED,67)
        for f,major,s in self.ticks():
            if major: self.line(self.px(f),self.top,self.px(f),self.bottom,0x383838)
        for ch,i,t,frames,samples,delta in curves:
            color=AXES[i] if len(ch.dids)>1 else GOLD
            for (a,v),(b,q) in zip(samples,samples[1:]): self.line(a,py(v),b,py(q),color)
            for n,(f,k) in enumerate(frames.items()):
                xx=self.px(f)
                if xx<x-1 or xx>x+w: continue
                yy=py(samples[min(len(samples)-1,max(0,round((xx-x)/3)))][1] if m.speed else k.GetValue()*ch.factor)
                ref=(*ch.id,i,f-delta)
                if ref in m.selected and not m.speed and k.GetInterpolation()==c.CINTERPOLATION_SPLINE:
                    for side,(seconds,number) in keys.handles(t.GetCurve(),n).items():
                        dx=seconds*m.fps*self.scale
                        dy=-number*ch.factor*scale
                        self.line(xx,yy,xx+dx,yy+dy,GOLD)
                        self.rect(xx+dx-3,yy+dy-3,7,7,GOLD)
                        self.region(xx+dx-5,yy+dy-5,11,11,'handle',ch,i,f,side,dx,dy,xx,yy)
                self.rect(xx-4,yy-4,9,9,0x141414)
                self.rect(xx-3,yy-3,7,7,GOLD if ref in m.selected else color)
                self.region(xx-5,yy-5,11,11,'key',ch,{ref})
                self.dots.append((xx,yy,{ref}))
        self.reset()
    def overlay(self):
        x=self.x
        xx=self.px(self.m.now)
        if x<=xx<=x+self.tw:
            self.poly([(xx-.36,30),(xx+.36,30),(xx+.36,self.bottom),(xx-.36,self.bottom)],ACCENT)
            self.poly([(xx-5,18),(xx+5,18),(xx+6,19),(xx+6,26),(xx,33),(xx-6,26),(xx-6,19)],ACCENT)
            self.rect(xx-2,21,4,1,0x183855)
            self.poly([(xx-.4,22),(xx+.4,22),(xx+.4,28),(xx-.4,28)],0x183855)
            self.region(xx-6,16,13,22,'time','head')
        if self.u.marquee:
            a,b,q,r=self.u.marquee
            for p in ((a,b,q,b),(a,b,a,r),(q,b,q,r),(a,r,q,r)): self.line(*p,BLUE)
        if self.u.drop:
            mode,target,index,indent=self.u.drop
            if mode!='child':
                y=min(self.bottom-2,self.top+(index-self.m.scroll)*self.rh)
                self.rect(132+indent,y-1,self.names_end-132-indent,2,0xEEEEEE)
    def preset_buttons(self,y):
        # Keep the full group together when the timeline is narrow.
        right=self.tw>=535
        left=self.x+159 if right else 64
        width=29 if right else min(29,(self.x-left-10)//8)
        end=left+8*width+6
        self.rect(left-7,y-8,1,16,0x515151)
        for i,op in enumerate(PRESETS):
            x=left+i*width+(6 if i>=6 else 0)
            cx=x+width//2
            bg=0x365774 if self.hot(cx,y) else 0x393939
            self.rect(x,y-10,width-1,20,bg)
            self.u.DrawSetPen(col(bg))
            size=min(20,width-2)
            icon(self,op,cx,y,INK,size)
            if op in INFLUENCE:
                incoming,outgoing=INFLUENCE[op]
                # Mark the short tangent; Quick's 0.1% arm is subpixel.
                for sign,weight in ((1,outgoing),(-1,incoming)):
                    if not 1<weight<100: continue
                    px=cx-sign*round(size*.4)
                    py=y+sign*round(size*.25)
                    end_x=px+sign*max(4,round(size*.8*weight/100))
                    self.line(px+2*sign,py,end_x,py,BLUE)
                    self.rect(end_x-1,py-1,2,2,BLUE)
            self.region(x,y-10,width-1,20,op)
        return end if right else None
    def footer(self):
        y=self.h-12
        self.rect(0,self.bottom,self.w,25,HEAD)
        self.button(15,y,'play','play',c.IsCommandChecked(12412))
        self.button(43,y,'marker','marker_dialog')
        x=self.x+15
        self.button(x,y,'zoom_out')
        a,b=x+17,x+77
        total=self.m.end+1-self.m.first
        limit=max(1,total/4)
        frac=math.log(total/(self.m.hi-self.m.lo),limit) if limit>1 else 0
        knob=round(a+(b-a)*min(1,max(0,frac)))
        self.rect(a,y-1,b-a,2,0x515151)
        self.u.DrawSetPen(col(HEAD))
        icon(self,'knob',knob,y,INK,13)
        self.region(a-6,y-10,b-a+12,20,'zoom_slider',a,b,knob)
        self.button(b+17,y,'zoom_in')
        if b+43<self.w-24: self.button(b+43,y,'fit')
        preset_end=self.preset_buttons(y)
        title_start=preset_end or self.x+150
        if self.u.note:
            note_y=y if preset_end else self.bottom-13
            self.rect(85,note_y-12,self.x-89,24,HEAD)
            self.text(self.u.note,89,note_y,GOLD,self.x-97)
        if self.m.graph and self.tw>355:
            self.text('Speed Graph' if self.m.speed else 'Value Graph',self.w-38,y,BLUE,86,'r')
            icon(self,'down',self.w-27,y,BLUE,10)
            self.region(self.w-124,y-10,109,20,'speed')
        elif self.w-title_start>95:
            self.text(self.m.d.GetDocumentName(),self.w-19,y,MUTED,self.w-title_start-30,'r')
