import io
from itertools import groupby
import mido
from fpdf import FPDF
from .guitar import TUNINGS, title, arrange

def blocks(rows,cfg):
    names = [title(m+cfg.capo) for m in TUNINGS.get(cfg.tuning,cfg.custom)]
    lines = [f"{name:>4} |" for name in names]
    symbols = " "*6
    start = prev = rows[0]["start"]
    for t,items in groupby(rows,key=lambda row:row["start"]):
        group = list(items)
        symbol = group[0].get("chord") or ""
        gap = max(1,round((t-prev)*12)-2)
        if len(lines[0])+gap>94:
            yield start,lines,symbols.rstrip()
            lines = [f"{name:>4} |" for name in names]
            symbols = " "*6
            start = t
            gap = 1
        width = max(2,len(symbol))
        symbols += " "*gap+symbol.ljust(width)
        for i in range(6):
            mark = next((str(row["fret"]) for row in group if row["string"]==i+1),"-")
            lines[i] += "-"*gap+mark.ljust(width,"-")
        prev = t
    yield start,lines,symbols.rstrip()

def sheet(rows,cfg):
    out = [f"TabForge    {cfg.tuning}    Capo {cfg.capo}    Relative frets",""]
    for start,lines,symbols in blocks(rows,cfg):
        out.append(f"{start:.3f} s")
        if symbols:
            out.append(symbols)
        out.extend([*[line+'-|' for line in lines],""])
    for row in rows:
        if not row["string"]:
            out.append(f'Out of range: {row["note"]} @ {row["start"]:.3f} s')
    return out

def midi_file(rows):
    f = mido.MidiFile(type=0,ticks_per_beat=500)
    track = f.add_track()
    track.append(mido.MetaMessage("set_tempo",tempo=500000))
    track.append(mido.Message("program_change",program=25))
    events = []
    for row in rows:
        start = round(row["start"]*1000)
        end = max(start+1,round(row["end"]*1000))
        events.extend([(start,1,row["midi"]),(end,0,row["midi"])])
        if row.get("role")=="root":
            events.append((start,-1,row["chord"]))
    prev = 0
    for tick,on,m in sorted(events):
        if on==-1:
            track.append(mido.MetaMessage("marker",text=m,time=tick-prev))
        else:
            track.append(mido.Message("note_on" if on else "note_off",note=m,velocity=90 if on else 0,time=tick-prev))
        prev = tick
    buf = io.BytesIO()
    f.save(file=buf)
    return buf.getvalue()

def render(score,ext):
    rows = arrange(sorted(score.notes,key=lambda n:n.start),score.config)
    if not rows:
        raise ValueError("Нет нот для экспорта")
    if ext=="mid":
        return midi_file(rows)
    lines = sheet(rows,score.config)
    if ext=="txt":
        return "\r\n".join(lines).encode()
    if ext!="pdf":
        raise ValueError("Неизвестный формат")
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Courier",size=8.5)
    for i,line in enumerate(lines):
        if line.endswith(" s") and pdf.get_y()>232:
            pdf.add_page()
        pdf.cell(0,4.6,line,new_x="LMARGIN",new_y="NEXT")
    return bytes(pdf.output())
