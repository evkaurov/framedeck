"""Integration of the shortcut dispatcher, timeline slots and persistence."""
import c4d as c
from fd_model import *
import fd_shortcuts
from types import SimpleNamespace

def run():
    print('Command 12412:', c.GetCommandName(12412))
    d=c.documents.BaseDocument()
    d.SetFps(25)
    d.SetMaxTime(c.BaseTime(250,25))
    a,b=[c.BaseObject(c.Osphere) for i in range(2)]
    d.InsertObject(a)
    d.InsertObject(b)
    m=Model(d)
    m.select(a)
    area=SimpleNamespace(m=m)
    def key(name,s=False,ctrl=False,alt=False):
        assert fd_shortcuts.handle(area,name,s,ctrl,alt),name
        m.refresh()
    def goto(f):
        d.SetTime(c.BaseTime(f,25))
        m.refresh()
    assert not fd_shortcuts.handle(area,'F4',False,False,False)
    for switch in ['shy','fx']:
        m.toggle(a,switch)
        m.toggle(a,switch)
    assert not a.GetTag(c.Tdisplay) and not a.GetTag(c.Tmotionblur)
    key('P')
    key('S',True)
    assert m.expanded[uid(a)]=={'P','S'}
    goto(10)
    key('P',True,False,True)
    goto(30)
    key('P',True,False,True)
    ch=m.chans(a)['P']
    m.selected=m.all_keys(ch)
    assert len(m.selected)==6
    key('F9')
    key('RIGHT',False,False,True)
    assert sorted(ch.frames(25))==[11,31]
    key('C',ctrl=True)
    goto(70)
    key('V',ctrl=True)
    assert sorted(ch.frames(25))==[11,31,70,90]
    key('DELETE')
    assert sorted(ch.frames(25))==[11,31]
    goto(10)
    key('[',alt=True)
    goto(90)
    key(']',alt=True)
    assert ranges.span(d,a)==(10,90)
    key('PGDOWN',True,False,True)
    assert ranges.span(d,a)==(20,100) and sorted(ch.frames(25))==[21,41]
    key('B')
    assert m.work[0]==90
    goto(180)
    key('N')
    assert m.work==(90,180)
    key('1',True)
    assert m.markers[0][0]==180
    goto(42)
    key('1',True)
    assert m.markers[0][0]==42
    key('D',True,True)
    assert len(m.obs)==3
    key('=')
    assert m.hi-m.lo<251
    key(';',True)
    assert (m.lo,m.hi)==(0,251)
    m.select(None)
    assert not m.active()
    print('Shortcut sequence OK')
