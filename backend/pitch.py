from functools import lru_cache
import numpy as np
from scipy import signal, ndimage
from .audio import SR, prepare
from .schema import Note

HOP = 256
STEP = HOP/SR

@lru_cache(1)
def model():
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession("models/nmp.onnx",options,providers=["CPUExecutionProvider"])

def neural(y, count, report):
    net = model()
    # Map interior frames of overlapping windows back to exact sample offsets.
    y = np.pad(y,(16*HOP,43844))
    scores = []
    for i in range(0,count,138):
        report(5+35*i/count)
        x = y[i*HOP:i*HOP+43844]
        values = net.run(["StatefulPartitionedCall:1"],{net.get_inputs()[0].name:x[None,:,None]})[0]
        scores.append(values[0,16:154])
    return np.concatenate(scores)[:count]

def classical(y,count,report):
    import librosa
    results = []
    for i in range(0,count,700):
        report(41+47*i/count)
        left = max(0,i-24)
        chunk = y[left*HOP:(i+724)*HOP]
        hz,_,prob = librosa.pyin(chunk,sr=SR,fmin=57,fmax=1550,frame_length=2048,
                                  hop_length=HOP,resolution=.25,fill_na=None)
        sl = slice(i-left,i-left+min(700,count-i))
        results.append(np.stack([librosa.hz_to_midi(hz[sl]),prob[sl]]))
    return np.concatenate(results,axis=1)

def envelope(y,cfg,profile):
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y,512),1024)[::HOP]
    rms = np.sqrt(np.mean(frames**2,axis=1))
    window = np.hanning(1024)
    flux = []
    prev = np.zeros(513)
    for i in range(0,len(frames),500):
        mag = np.abs(np.fft.rfft(frames[i:i+500]*window))
        diff = np.diff(mag,axis=0,prepend=prev[None,:])
        flux.extend(np.linalg.norm(diff.clip(min=0),axis=1))
        prev = mag[-1]
    strength = np.array(flux)/(rms+.003)/1024
    local = ndimage.median_filter(strength,13)
    # Saturation limits amplitude change even on a fresh pick attack.
    compressed = profile in ("drive","gain")
    threshold = (.19-.0016*cfg.sensitivity)*(.65 if compressed else 1)
    peaks = signal.find_peaks(strength,height=local*2.7+threshold,
                              distance=max(3,round(cfg.minimum/1000/STEP)))[0]
    ratio = 1.035 if compressed else 1.13
    attacks = {int(i) for i in peaks if rms[i]>ratio*rms[max(i-2,0)] or strength[i]>.46}
    floor = min(np.percentile(rms,10)*1.9,np.percentile(rms,90)*.09)
    gate = max(.0006,min(.015,floor),.006*(1-cfg.sensitivity/100))
    # Broadband noise can trigger the neural network before a real attack.
    # Gate only low-energy frames with rapid sign changes, retaining quiet tones.
    crossings = np.count_nonzero(np.diff(np.signbit(frames),axis=1),axis=1)/1023
    noise = (crossings>.17)&(rms<.17*np.percentile(rms,90))
    return (rms>gate)&~noise,attacks

def detect(wav,start,end,cfg,report=lambda p:None):
    y,profile = prepare(wav,start,end,cfg.profile,cfg.instrument)
    if y is None:
        return []
    active,attacks = envelope(y,cfg,profile)
    count = len(active)
    ai = None if cfg.algo=="pyin" else neural(y,count,report)
    py = None if cfg.algo=="ai" else classical(y,count,report)
    report(90)
    raw = np.zeros(count,dtype=int)
    reliability = np.zeros(count)
    for i in np.flatnonzero(active):
        a,b,p,q = 0,0.,0,0.
        if ai is not None:
            a = int(ai[i].argmax())+21
            b = float(ai[i,a-21])
        if py is not None:
            p = round(py[0,i])
            q = float(py[1,i])
        if ai is not None and py is not None and a==p:
            m,c = p,1-(1-b)*(1-q)
        elif q>.12 and (q>=b*.8 or (cfg.octaves and a-p==12 and q>.23)
                         or (profile in ("gain","drive") and q>.38)):
            m,c = p,q
        else:
            m,c = a,b
        if c>=.21-.0019*cfg.sensitivity:
            raw[i],reliability[i] = m,c
    pitch = ndimage.median_filter(raw,2*cfg.smooth+1,mode="nearest")
    pitch[~active] = 0
    # Bridge brief tracking gaps and octave flips only inside a stable note.
    edges = np.r_[0,np.flatnonzero(np.diff(pitch))+1,count]
    for l,r in zip(edges,edges[1:]):
        if l and r<count and r-l<=cfg.smooth+2 and pitch[l-1]==pitch[r]:
            if (not pitch[l] or (cfg.octaves and abs(pitch[l]-pitch[r])==12)) and not attacks.intersection(range(l,r+1)):
                pitch[l:r] = pitch[r]
    cuts = set(np.flatnonzero(np.diff(pitch))+1)
    for t in attacks:
        if t>=3 and t+3<count and np.all(pitch[t-3:t+4]==pitch[t]):
            cuts.add(t)
    out = []
    left = 0
    for right in sorted(cuts|{count}):
        m = pitch[left]
        t0,t1 = start+left*STEP,min(end,start+right*STEP,start+len(y)/SR)
        if m and t1-t0>=cfg.minimum/1000:
            conf = float(np.mean(reliability[left:right]))
            if conf>=cfg.threshold/100:
                out.append(Note(start=round(t0,5),end=round(t1,5),midi=int(m),confidence=round(conf,3)))
        left = right
    return out
