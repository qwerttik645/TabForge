from pathlib import Path
import numpy as np
import soundfile as sf
from backend.audio import SR,decode
from backend.pitch import detect
from backend.schema import Config
import json

CASES = {
 "single":[57], "line":[40,47,52,55,59,64,69,76],
 "repeat":[52,52,52,52], "fast":[49,51,53,54,56,58],
 "pause":[45,0,50,0,57],"quiet":[55,58,60,62],
 "decay":[64,60,56,52],"harmonics":[42,47,51,57],
 "drive":[43,50,59,65],"noise":[40,53,59,62],
 "limits":[36,40,81,88],"silence":[0,0],
 "pluck":[41,48,53,53,55,57,60,55,50,45,41],
 "compressed":[38,38,45,50,57,57,62,64,62,50],
 "practice":[45,52,57,60,64,60,59,55,50,57,62,65,69,65,62,57,48,55,60,64,67,64,60,55]
}
def make(name):
    rng = np.random.default_rng(42)
    data = [np.zeros(round(.15*SR))]
    ref = []
    length = .115 if name=="fast" else .4
    t = np.arange(round(length*SR))/SR
    for i,m in enumerate(CASES[name]):
        if name in ("pluck","compressed"):
            length = rng.uniform(.095,.46)
            t = np.arange(round(length*SR))/SR
        sec = sum(map(len,data))/SR
        if not m:
            data.append(np.zeros_like(t))
            continue
        ref.append((m,sec,sec+length))
        phase = 2*np.pi*440*2**((m-69)/12)*t
        x = np.sin(phase)+(.35 if name!="harmonics" else 1.4)*np.sin(2*phase)+.21*np.sin(3*phase)
        x *= np.minimum(1,t*500)*np.exp(-t*(10 if name in ("decay","repeat") else 2))
        if name=="drive":
            x = np.tanh(5*x)
        if name in ("pluck","compressed"):
            phase *= 2**(rng.uniform(-.24,.24)/12)
            x = sum(np.sin(h*phase+rng.uniform(-1,1))*np.exp(-t*(3+.85*h))/h**.78
                    for h in range(1,10))
            x += rng.normal(0,.24,len(t))*np.exp(-170*t)
            x *= np.minimum(1,t*400)
            if name=="compressed":
                x = np.tanh(7*x)
        data.append(x*(.014 if name=="quiet" and i%2 else .32))
    data.append(np.zeros(round(.15*SR)))
    y = np.concatenate(data)
    if name=="noise":
        y += rng.normal(0,.021,len(y))
    path = Path("tests/audio")/(name+".wav")
    path.parent.mkdir(exist_ok=True)
    sf.write(path,y,SR)
    return path,ref,len(y)/SR

def benchmark(algo):
    tp = total = predicted = octaves = 0
    errors = []
    for name in CASES:
        path,ref,d = make(name)
        wav = decode(path.read_bytes(),"wav")
        notes = detect(wav,0,d,Config(algo=algo))
        total += len(ref)
        predicted += len(notes)
        for n in notes:
            candidates = [(abs(n.start-t),m,t,e) for m,t,e in ref if abs(n.start-t)<=.05]
            match = min((v for v in candidates if v[1]==n.midi),default=None)
            if match:
                tp += 1
                errors.append(match[0])
                ref.remove(match[1:])
            elif any(abs(n.midi-v[1])==12 for v in candidates):
                octaves += 1
        print(algo,name,[(n.midi,round(n.start,3)) for n in notes],flush=True)
    return dict(total=total,predicted=predicted,matched=tp,precision=tp/max(1,predicted),
                recall=tp/total,f1=2*tp/(predicted+total),octaves=octaves,
                onset_ms=1000*sum(errors)/max(1,tp))

if __name__=="__main__":
    results = {a:benchmark(a) for a in ("auto","pyin","ai")}
    print(results)
    Path("tests/results.json").write_text(json.dumps(results,indent=2))
