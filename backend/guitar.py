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

def arrange(notes, cfg):
    tuning = TUNINGS.get(cfg.tuning,cfg.custom)
    mode = cfg.mode
    low, high = sorted([cfg.low,cfg.high])
    # State includes hand position. An open string can keep any previous position.
    costs = {}
    layers = []
    previous = None
    for i,n in enumerate(notes):
        m = n.midi
        options = positions(m,tuning,cfg.frets,cfg.capo)
        lock = (n.string,n.fret) if n.locked else None
        row = dict(id=i+1,midi=m,note=title(m),octave=m//12-1,
                   frequency=round(440*2**((m-69)/12),2),start=n.start,end=n.end,
                   duration=round(n.end-n.start,5),confidence=n.confidence,
                   string=None,fret=None,positions=options,locked=lock in options)
        if not options:
            layers.append((row,{}))
            continue
        new, links = {}, {}
        speed = 1 if previous is None else 1+0.23/max(.055,n.start-previous.start)
        for s,f in ([lock] if lock in options else options):
            local = max(0,low-f,f-high)*(100 if mode=="fixed" else .62)
            if not f:
                local -= 5 if mode=="open" else 1 if mode=="beginner" else .16
            local += f*(.29 if mode=="beginner" else .045)
            for before,total in (costs or {None:0}).items():
                hand = f or (before[2] if before else 0)
                state = (s,f,hand)
                score = total+local
                if before:
                    ds = abs(before[0]-s)
                    df = abs(before[2]-hand) if before[2] else 0
                    shift = max(0,df-3)
                    score += speed*((.14*df+.34*shift**1.55)*(3 if mode=="minimal" else 1)
                                    + .28*ds+.27*max(0,ds-1)**2)
                if score < new.get(state,math.inf):
                    new[state],links[state] = score,before
        costs,previous = new,n
        layers.append((row,links))
    state = min(costs,key=costs.get) if costs else None
    for row,links in reversed(layers):
        if links:
            row["string"],row["fret"],_ = state
            state = links[state]
    return [row for row,_ in layers]
