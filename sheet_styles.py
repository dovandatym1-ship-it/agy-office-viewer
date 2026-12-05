"""Subset of explicit OOXML cell styles, without recalculation or formatting guesses."""
import re
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
def tag(name):return '{'+NS+'}'+name
def style_id(v):
    return int(v) if isinstance(v,str) and re.fullmatch(r'[0-9]{1,5}',v) and int(v)<4096 else None
def children(root,name):
    e=root.find(tag(name));return list(e)[:4096] if e is not None else []
def at(values,key):
    i=style_id(key)
    return values[i] if i is not None and i<len(values) else None
def rgb(e):
    v=e.get('rgb','') if e is not None else ''
    return '#'+v[-6:] if re.fullmatch('[0-9a-fA-F]{6}|[0-9a-fA-F]{8}',v) else None
def enabled(parent,name):
    e=parent.find(tag(name))
    return e is not None and e.get('val','1') not in ('0','false','off')

def parse(z,read_xml):
    if 'xl/styles.xml' not in z.namelist() or z.getinfo('xl/styles.xml').file_size>2*1024*1024:return {}
    root=read_xml(z,'xl/styles.xml')
    fonts=children(root,'fonts');fills=children(root,'fills')
    formats={e.get('numFmtId'):e.get('formatCode','')[:160] for e in children(root,'numFmts')}
    out={}
    for i,xf in enumerate(children(root,'cellXfs')):
        style={}
        font=at(fonts,xf.get('fontId'))
        if font is not None and xf.get('applyFont')!='0':
            for name in ('b','i','u','strike'):
                if enabled(font,name):style[name]=True
            c=rgb(font.find(tag('color')))
            if c:style['color']=c
        fill=at(fills,xf.get('fillId'))
        if fill is not None and xf.get('applyFill')!='0':
            pattern=fill.find(tag('patternFill'))
            if pattern is not None and pattern.get('patternType')=='solid':
                c=rgb(pattern.find(tag('fgColor')))
                if c:style['fill']=c
        align=xf.find(tag('alignment'))
        if align is not None and xf.get('applyAlignment')!='0':
            h=align.get('horizontal');v=align.get('vertical')
            if h in ('left','center','right'):style['align']=h
            if v in ('top','center','bottom'):style['vertical']='middle' if v=='center' else v
            if align.get('wrapText') in ('1','true'):style['wrap']=True
        fmt=xf.get('numFmtId','0')
        if fmt!='0' and xf.get('applyNumberFormat')!='0':
            style['format']=formats.get(fmt,'Excel format #'+fmt[:12])
        if style:out[str(i)]=style
    return out
