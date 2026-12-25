"""Compile FrameDeck's 20-unit outline masters. Requires PyMuPDF and Pillow at build time only."""
from pathlib import Path
import sys
import pymupdf
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'FrameDeck'))
from fd_icons import NAMES, COLORS, COLS, ROWS, TILE, PAD
from fd_presets import INFLUENCE, LABELS


def fill(d,opacity=1):
    return f'<path d="{d}" fill="white" fill-rule="evenodd" opacity="{opacity}"/>'

def line(d,w=1.6,cap='round'):
    return f'<path d="{d}" fill="none" stroke="white" stroke-width="{w}" stroke-linecap="{cap}" stroke-linejoin="round"/>'

def circle(x,y,r,weight=0):
    style='fill="white"' if not weight else f'fill="none" stroke="white" stroke-width="{weight}"'
    return f'<circle cx="{x}" cy="{y}" r="{r}" {style}/>'

def rotate(symbol,angle):
    return f'<g transform="rotate({angle} 10 10)">{symbol}</g>'

def rect(x,y,w,h,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="white"/>'

# The outside silhouette and counters are built as one path so that holes
# remain transparent for every switch background and every label colour.
s={}
s['eye']=fill('M1.2 10 Q4.8 4.5 10 4.5 Q15.2 4.5 18.8 10 Q15.2 15.5 10 15.5 Q4.8 15.5 1.2 10Z '
              'M6.4 10 A3.6 3.6 0 1 0 13.6 10 A3.6 3.6 0 1 0 6.4 10Z')
s['audio']=fill('M1 6.5H4L8.1 2.5Q9 1.8 9 3V17Q9 18.2 8.1 17.5L4 13.5H1Z')+line('M11.7 6.2 C15.5 7.6 15.5 12.4 11.7 13.8 M12.8 2.7 C20.3 5.4 20.3 14.6 12.8 17.3',1.65)
s['solo']=circle(10,10,5.55)
s['lock']=line('M5.3 9V6.4 A4.7 4.7 0 0 1 14.7 6.4V9',2.25)+fill('M3 8H17V17.5Q17 18.4 16 18.4H4Q3 18.4 3 17.5Z M9 13.6V16H11V13.6A1.8 1.8 0 1 0 9 13.6Z')
s['label']=fill('M1.3 2.4Q1.3 1.3 2.4 1.3H9.3L19 11L11 19L1.3 9.3Z M3.1 5A1.9 1.9 0 1 0 6.9 5A1.9 1.9 0 1 0 3.1 5Z')
s['shy']=fill('M3.5 12V8.8C3.5 .6 16.5 .6 16.5 8.8V12H11.7V16.9A1.7 1.7 0 0 1 8.3 16.9V12Z '
              'M4.9 8.5A2.15 2.15 0 1 0 9.2 8.5A2.15 2.15 0 1 0 4.9 8.5Z M10.8 8.5A2.15 2.15 0 1 0 15.1 8.5A2.15 2.15 0 1 0 10.8 8.5Z')+rect(.8,12.7,6.7,1.6)+rect(12.5,12.7,6.7,1.6)
s['shy_down']=rect(.7,12.7,18.6,1.6)+fill('M4 11.7 C4.6 5.8 15.4 5.8 16 11.7Z')
s['collapse']=fill('M9 1.4H11V6L15.4 3L17 4.6L14 9H18.6V11H14L17 15.4L15.4 17L11 14V18.6H9V14L4.6 17L3 15.4L6 11H1.4V9H6L3 4.6L4.6 3L9 6Z M7.15 10 A2.85 2.85 0 1 0 12.85 10 A2.85 2.85 0 1 0 7.15 10Z')
s['quality']=line('M2.1 17.9L17.9 2.1',2.0,'butt')
s['quality_draft']=''.join(rect(1.5+i*3.5,1.5+i*3.5,3.4,3.4) for i in range(5))
s['fx']=fill('M1 17.7L4.5 8H2L2.7 6.2H5.2L5.9 4.2Q7.1 .9 10.3 1.25L12.6 1.7L11.9 3.7Q8.9 2.5 8.1 4.7L7.6 6.2H11L10.4 8H7L3.5 17.7Z '
             'M10.2 7.1H12.6L13.7 10.4L16.6 7.1H19.4L14.5 12.3L16.4 17.6H14L12.9 14L9.6 17.6H6.8L12.1 12.1Z')
s['film']=fill('M1 2H19V18H1Z M5.3 4.2V8.8H14.7V4.2Z M5.3 11V15.8H14.7V11Z '+' '.join(f'M{x} {y}h1.6v1.9h-1.6Z' for x in (2.3,16.1) for y in (3.5,7.2,10.9,14.6)))
s['blur']=line('M3.1 9.8A5.75 5.75 0 0 0 10.2 16.9 M5.7 7.1A5.75 5.75 0 0 0 12.9 14.3',1.25)+circle(13.1,6.9,5.65,1.45)+fill('M7.5 7A5.6 5.6 0 1 0 18.7 7A5.6 5.6 0 1 0 7.5 7Z',.18)
s['adjust']=circle(10,10,7.6,1.55)+fill('M4.55 15.45L15.45 4.55A7.71 7.71 0 0 1 4.55 15.45Z')
s['cube']=line('M2.8 6.4L10 2.9L17.2 6.4V14L10 17.5L2.8 14Z M2.8 6.4L10 10L17.2 6.4M10 10V17.5',1.55)
s['pick']=line('M10.3 10.8 C7.75 13 5.35 9.85 7.65 7.15 C10.2 4.1 15.5 6.5 13.25 11.35 C10.8 16.75 2.95 15.15 3.1 9.4 C3.2 4 9 1.15 13.7 3.15 C19.7 5.65 17.8 14.8 11.3 16.9 C7.4 18.2 3.75 16.65 2.25 14',1.28)
s['parent']=line('M7 8L5.3 9.7A4 4 0 0 0 11 15.4L13.7 12.7M13 12L14.7 10.3A4 4 0 0 0 9 4.6L6.3 7.3M7 13L13 7',1.8)
s['search']=circle(7.5,8.1,5.3,1.5)+line('M11.3 12L16.8 17.5 M14.7 8.3L16.9 10.5L19.1 8.3',1.5)
s['graph']=line('M1.8 4H18.2V17.7H1.8Z M4.6 4V1.5M9.9 4V1.5M15.2 4V1.5M1.9 7.6C8.8 6.1 8.5 15.3 16 14.7',1.35)
s['stopwatch']=circle(10,11.45,6.55,1.65)+line('M10 11.5L13 8.25 M4.8 6.3L3.1 4.5 M7.25 1.55H12.75M10 1.65V4.35 M15.1 6.35L16.8 4.55',1.65)
s['diamond']=fill('M10 1L19 10L10 19L1 10Z')
s['diamond_empty']=line('M10 2L18 10L10 18L2 10Z',1.8)
s['ease']=fill('M1.9 1.9H18.1L12 10L18.1 18.1H1.9L8 10Z')
s['ease_in']=fill('M2 2H10.4L18.4 10L10.4 18H2L8 10Z')
s['ease_out']=rotate(s['ease_in'],180)
s['hold']=rect(2.5,2.5,15,15)
s['auto']=circle(10,10,7.25)
s['right']=line('M7 4L13 10L7 16',3.2)
s['down']=rotate(s['right'],90)
s['left']=rotate(s['right'],180)
s['up']=rotate(s['right'],270)
s['next']=fill('M5 2L16 10L5 18Z')
s['prev']=rotate(s['next'],180)
s['play']=fill('M4 2L18 10L4 18Z')
s['pause']=rect(4,3,4,14)+rect(12,3,4,14)
s['marker']=fill('M2.5 2.5H17.5V11.6L10 18.7L2.5 11.6Z M4.4 4.4V10.6L10 16L15.6 10.6V4.4Z')+rect(6,7,8,1.8)
s['menu']=''.join(rect(3,y,14,1.7,.3) for y in (4.4,9.1,13.8))
s['zoom_in']=fill('M1.2 15.8L6.2 9.1L8.2 11.6L12.3 4.2L19 15.8Z')
s['zoom_out']=fill('M2.8 14L7 9L9 11.3L12.2 7L17.2 14Z')
s['snap']=line('M4.3 3V11.1A5.7 5.7 0 0 0 15.7 11.1V3H12.1V11.1A2.1 2.1 0 0 1 7.9 11.1V3Z M4.3 7.5H7.9 M12.1 7.5H15.7',1.5)
s['switches']=line('M7 2H2V13H5M12 5H5V16H8M8 8H18V18H8Z',1.55)+circle(13,13,2.2)
s['null']=line('M2.2 2.2H17.8V17.8H2.2Z',1.5)+rect(4,4,12,12)
s['camera']=fill('M1 4.6H12.7V15.4H1Z M14 8L19 5V15L14 12Z')
s['light']=circle(10,10,3.7)+''.join(rotate(line('M10 1.5V4.1',1.6),i*45) for i in range(8))
s['solid']=rect(2,2,16,16)
s['folder']=fill('M1 4H7.8L10.5 6.2H19V16.6H1Z')
s['speed']=line('M2 15V11A8 8 0 0 1 18 11V15Z M10 12L14.9 6.9',1.65)+circle(10,12,1.5)
s['fit']=line('M2.5 7V3H7M13 3H17.5V7M17.5 13V17H13M7 17H2.5V13',1.8,'butt')+rect(6.3,7.1,7.4,5.8)
s['plus']=rect(2.5,9,15,2)+rect(9,2.5,2,15)
s['minus']=rect(2.5,9,15,2)
s['object']=line('M2 5.8L10 2L18 5.8V14.2L10 18L2 14.2Z M2 5.8L10 9.7L18 5.8M10 9.7V18',1.45)+fill('M2.7 6.9L9.35 10.1V16.9L2.7 13.8Z',.63)
s['power']=line('M5.1 4.7A7.4 7.4 0 1 0 14.9 4.7M10 1.8V9.4',2.25)
s['hierarchy']=rect(2,1.8,5.4,4.4,.65)+rect(12.6,7.8,5.4,4.4,.65)+rect(12.6,14,5.4,4.4,.65)+line('M4.7 6.2V16.2H12.6M4.7 10H12.6',1.45)
s['xray']=fill('M2.6 6.4L10 2.7L17.4 6.4V13.8L10 17.5L2.6 13.8Z',.24)+line('M2.6 6.4L10 2.7L17.4 6.4V13.8L10 17.5L2.6 13.8Z M2.6 6.4L10 10.1L17.4 6.4M10 10.1V17.5',1.45)+line('M10 3V5.7M10 7.5V9.8M3.3 13.4L5.4 12.4M7.2 11.5L9.2 10.5M10.8 10.5L12.8 11.5M14.6 12.4L16.7 13.4',1)
s['knob']=circle(10,10,6.8,4.1)


for name in LABELS:
    if name in INFLUENCE:
        incoming,outgoing=INFLUENCE[name]
        path=f'C{2+16*outgoing/100} 15 {18-16*incoming/100} 5 18 5'
    else:
        path='L18 5' if name=='kb_linear' else 'H18V5'
    s[name]=line('M2 15'+path,1.2)+circle(2,15,1.45)+circle(18,5,1.45)


def raster(body, side):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 20 20">{body}</svg>'
    with pymupdf.open(stream=svg.encode(),filetype='svg') as doc:
        scale=side*6/20
        pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=True)
        mask=Image.frombytes('L',(pix.width,pix.height),pix.samples[3::4])
        return mask.resize((side,side),Image.Resampling.LANCZOS)


def build():
    assert set(s)==set(NAMES) and len(NAMES)==len(set(NAMES))
    sheet=Image.new('RGBA',(COLS*TILE,len(COLORS)*ROWS*TILE))
    proof=Image.new('RGB',(COLS*94,ROWS*89),0x242424)
    draw=ImageDraw.Draw(proof)
    for i,name in enumerate(NAMES):
        row,j=divmod(i,COLS)
        alpha=raster(s[name],TILE-2*PAD)
        assert alpha.getextrema()[1]>210,name
        for palette,rgb in enumerate(COLORS):
            tile=Image.new('RGBA',(TILE,TILE),'#%06x'%rgb)
            mask=Image.new('L',tile.size)
            mask.paste(alpha,(PAD,PAD))
            tile.putalpha(mask)
            sheet.paste(tile,(j*TILE,(row+palette*ROWS)*TILE))
        for side,x in ((44,5),(20,61)):
            mask=raster(s[name],side)
            y=row*89+(55-side)//2
            proof.paste('#b6b6b6',(j*94+x,y,j*94+x+side,y+side),mask)
        draw.text((j*94+6,row*89+58),name,fill='#dddddd')
    sheet.save(ROOT/'FrameDeck'/'fd_symbols.png',optimize=True)
    (ROOT/'_renders').mkdir(exist_ok=True)
    proof.save(ROOT/'_renders'/'symbols.png')
    print('Built',len(s),'symbols in',len(COLORS),'colours')


if __name__=='__main__':
    build()
