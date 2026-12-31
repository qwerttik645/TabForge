import math

TUNINGS = {"E":[64,59,55,50,45,40],"Eb":[63,58,54,49,44,39],
           "D":[62,57,53,48,43,38],"Drop D":[64,59,55,50,45,38],
           "Drop C":[62,57,53,48,43,36]}

def midi(hz):
    return round(69+12*math.log2(hz/440))

def title(m):
    return "C C# D D# E F F# G G# A A# B".split()[m%12]+str(m//12-1)

def positions(m, tuning, frets=22, capo=0):
    return [(s,m-o-capo) for s,o in enumerate(tuning,1) if capo<=m-o<=frets]

def chord_name(root, third):
    interval = (third-root)%12
    if interval not in (3,4):
        return None
    return title(root).rstrip("-0123456789")+("m" if interval==3 else "")


def make_events(notes,cfg):
    """Keep simultaneous root + third in one DP layer, including open strings."""
    tuning = TUNINGS.get(cfg.tuning,cfg.custom)
    rows = []
    for i,n in enumerate(notes):
        m = n.midi
        options = positions(m,tuning,cfg.frets,cfg.capo)
        lock = (n.string,n.fret) if n.locked else None
        row = dict(id=i+1,midi=m,note=title(m),octave=m//12-1,
                   frequency=round(440*2**((m-69)/12),2),start=n.start,end=n.end,
                   duration=round(n.end-n.start,5),confidence=n.confidence,
                   string=None,fret=None,positions=options,locked=lock in options,
                   role=None,chord=None)
        rows.append((row,[lock] if row["locked"] else options))
    i = 0
    while i<len(rows):
        a,opts = rows[i]
        if i+1<len(rows) and notes[i].start==notes[i+1].start:
            b,other = rows[i+1]
            name = chord_name(a["midi"],b["midi"])
            reverse = chord_name(b["midi"],a["midi"])
            if name or reverse:
                a.update(role="root" if name else "third",chord=name or reverse)
                b.update(role="third" if name else "root",chord=name or reverse)
            pairs = [(p,q) for p in opts for q in other if p[0]!=q[0]]
            if not pairs:
                # A physically impossible double stop stays visible as unplayable.
                if opts and (a["locked"] or not b["locked"]):
                    pairs = [(p,None) for p in opts]
                else:
                    pairs = [(None,q) for q in other]
            yield [a,b],pairs
            i += 2
        else:
            yield [a],[(p,) for p in opts]
            i += 1


def arrange(notes,cfg):
    mode = cfg.mode
    low,high = sorted([cfg.low,cfg.high])
    costs = {}
    layers = []
    previous = None
    for group,choices in make_events(notes,cfg):
        links = {}
        layers.append((group,links))
        if not choices:
            continue
        t = group[0]["start"]
        speed = 1 if previous is None else 1+.23/max(.055,t-previous)
        new = {}
        for choice in choices:
            sounding = [p for p in choice if p]
            strings = [s for s,_ in sounding]
            frets = [f for _,f in sounding if f]
            local = 0.
            for s,f in sounding:
                local += max(0,low-f,f-high)*(100 if mode=="fixed" else .62)
                if not f:
                    local -= 5 if mode=="open" else 1 if mode=="beginner" else .16
                local += f*(.29 if mode=="beginner" else .045)
            if len(frets)==2:
                stretch = abs(frets[0]-frets[1])
                local += .24*stretch+4*max(0,stretch-3)**2
            if len(strings)==2:
                local += .22*(abs(strings[0]-strings[1])-1)
            center = sum(strings)/len(strings)
            for before,total in (costs or {None:0}).items():
                hand = min(frets) if frets else (before[1] if before else 0)
                state = (center,hand)
                score = total+local
                if before:
                    ds = abs(before[0]-center)
                    df = abs(before[1]-hand) if before[1] else 0
                    shift = max(0,df-3)
                    score += speed*((.14*df+.34*shift**1.55)*(3 if mode=="minimal" else 1)
                                    + .28*ds+.27*max(0,ds-1)**2)
                if score < new.get(state,math.inf):
                    new[state],links[state] = score,(before,choice)
        costs,previous = new,t
    state = min(costs,key=costs.get) if costs else None
    for group,links in reversed(layers):
        if links:
            state,choice = links[state]
            for row,position in zip(group,choice):
                if position:
                    row["string"],row["fret"] = position
                else:
                    row["locked"] = False
    return [row for group,_ in layers for row in group]
