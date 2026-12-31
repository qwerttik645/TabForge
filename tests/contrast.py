"""Synthetic tests for separation, with deterministic room reflections and detuning."""
import io
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from backend.audio import SR
from backend.pitch import detect
from backend.schema import Config

LINES = {
    "semitones": ([40,41,42,41,40,43,44,45,46,47,46,45], .103),
    "picked": ([52,52,52,52,57,57,57,60,60,60,60], .146),
    "fast": ([64,65,66,67,66,65,64,62,60,59,57,55,53], .078),
    "ringing": ([45,52,55,57,59,60,62,64,65,64,62,59], .175),
    "weak_fundamental": ([41,46,48,53,58,62,65,67,70], .213),
    "detuned": ([40,43,44,45,48,49,50,53,54,55,59,60], .155),
    "dynamics": ([55,56,57,58,57,56,55,52,51,50,49,48], .184)
}
CHORDS = {"Am":[45,52,57,60,64], "E":[40,47,52,56,59,64], "A":[45,52,57,61,64],
          "Em":[40,47,52,55,59,64], "C":[48,52,55,60,64], "Dm":[50,57,62,65],
          "G":[43,47,50,55,59,67], "D":[50,57,62,66], "F":[41,48,53,57,60,65],
          "Bm":[47,54,59,62,66], "F#m":[42,49,54,57,61,66]}

def audio(name, events, spacing, seed=720):
    rng = np.random.default_rng(seed)
    y = np.zeros(round((.34+len(events)*spacing)*SR))
    times = [.12+i*spacing for i in range(len(events))]
    for i,group in enumerate(events):
        for j,m in enumerate(group):
            delay = j*.009 if name.startswith("strum") else 0
            offset = round((times[i]+delay)*SR)
            decay = .115 if name=="ringing" else .019
            t = np.arange(round((spacing-delay+decay)*SR))/SR
            cents = (37 if name=="detuned" else 0)+rng.uniform(-7,7)
            f = 440*2**((m-69+cents/100)/12)
            phase = 2*np.pi*f*(t+.00024*(1-np.exp(-35*t)))
            x = np.zeros_like(t)
            for h in range(1,10):
                a = .12 if name=="weak_fundamental" and h==1 else 1/h**.94
                x += a*np.sin(phase*h*np.sqrt(1+.00006*h*h)+rng.uniform(-2,2))*np.exp(-(2+h*.65)*t)
            x += rng.normal(0,.12,len(t))*np.exp(-t*150)
            x *= np.minimum(1,t/.003)*np.minimum(1,(t[-1]-t)/decay)
            gain = .14 if name=="dynamics" and i%2 else rng.uniform(.72,1)
            y[offset:offset+len(t)] += x*gain
    if name=="picked":
        y = np.tanh(3*y)
    y += .145*np.roll(y,round(SR*.027))+.07*np.roll(y,round(SR*.061))
    y += rng.normal(0,.009,len(y))
    buf=io.BytesIO()
    sf.write(buf,.92*y/max(abs(y)),SR,format="WAV")
    return buf.getvalue(),times,len(y)/SR

def measure(seed=720):
    out={}
    for name,(line,duration) in LINES.items():
        wav,times,d = audio(name,[[m] for m in line],duration,seed)
        notes = detect(wav,0,d,Config())
        expected=list(zip(line,times))
        errors=[]
        for n in notes:
            best=min((abs(t-n.start),i) for i,(m,t) in enumerate(expected) if m==n.midi) if any(m==n.midi for m,t in expected) else None
            if best and best[0]<=.05:
                errors.append(best[0])
                expected.pop(best[1])
        out[name]=dict(total=len(line),detected=len(notes),matches=len(errors),error_ms=sum(errors)*1000)
        print(name,[(n.midi,round(n.start,3)) for n in notes],flush=True)
    total,k,tp,err=[sum(v[key] for v in out.values()) for key in ("total","detected","matches","error_ms")]
    out["summary"]=dict(total=total,detected=k,matches=tp,precision=tp/k,recall=tp/total,
                        f1=2*tp/(k+total),onset_ms=err/tp)
    print(out["summary"],flush=True)
    return out

if __name__=="__main__":
    Path("tests/contrast-results.json").write_text(json.dumps(measure(),indent=2))
