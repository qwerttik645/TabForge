from functools import lru_cache
import numpy as np
from scipy import signal, ndimage
from .audio import SR, prepare
from .schema import Note
from .harmony import harmonies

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
    scores, onsets = [], []
    for i in range(0,count,138):
        report(5+35*i/count)
        x = y[i*HOP:i*HOP+43844]
        values, attacks = net.run(["StatefulPartitionedCall:1","StatefulPartitionedCall:2"],
                                  {net.get_inputs()[0].name:x[None,:,None]})
        scores.append(values[0,16:154])
        onsets.append(attacks[0,16:154])
    return np.concatenate(scores)[:count],np.concatenate(onsets)[:count]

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
    return (rms>gate)&~noise,attacks,strength,local

def refine_attacks(active, attacks, strength, local, neural_onsets, cfg):
    """A broadband pick transient may be strong even with no rise in RMS."""
    distance = max(3,round(cfg.minimum/1000/STEP))
    peaks = signal.find_peaks(strength,distance=distance,
                              height=2.1*local+.067-.00055*cfg.sensitivity)[0]
    candidates = set(attacks)
    if neural_onsets is not None:
        aligned = ndimage.maximum_filter1d(neural_onsets.max(axis=1),7)
        candidates.update(int(i) for i in peaks if aligned[i]>.87-.002*cfg.sensitivity)
    else:
        candidates.update(int(i) for i in peaks if strength[i]>.095 and strength[i]>5*local[i])
    selected = set()
    for t in sorted(candidates,key=lambda i:-strength[i]):
        if active[t] and not any(i in selected for i in range(t-distance+1,t+distance)):
            selected.add(t)
    return selected

def strum_attacks(attacks,onsets,ai,strength):
    """Multiple strings may enter over 30–60 ms, flattening the flux peak."""
    combined = np.where(ai>.27,onsets,0.)
    agreement = np.partition(combined,-2,axis=1)[:,-2]
    peaks = signal.find_peaks(agreement,height=.69,prominence=.19,distance=8)[0]
    result = set(attacks)
    for frame in peaks:
        lo=max(0,frame-3)
        t = lo+int(np.argmax(strength[lo:frame+2]))
        if strength[t]>.055:
            result.difference_update(range(t-5,t+6))
            result.add(t)
    return result

def detect(wav,start,end,cfg,report=lambda p:None):
    y,profile = prepare(wav,start,end,cfg.profile,cfg.instrument)
    if y is None:
        return []
    active,energy_attacks,strength,local = envelope(y,cfg,profile)
    count = len(active)
    ai,onsets = (None,None) if cfg.algo=="pyin" else neural(y,count,report)
    attacks = refine_attacks(active,energy_attacks,strength,local,onsets,cfg)
    py = None if cfg.algo=="ai" else classical(y,count,report)
    report(90)
    # Without the neural onset head, spectral beating between sustained strings
    # can resemble a fresh strum. Require energy confirmation for chord splits.
    strums = energy_attacks if ai is None or not cfg.chords else strum_attacks(attacks,onsets,ai,strength)
    groups = harmonies(y,active,ai,strums,cfg,HOP,report)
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
    # Median filters must not erase short, deliberately articulated pitches.
    radius = min(cfg.smooth,max(1,round(cfg.minimum/1000/STEP)-1))
    pitch = ndimage.median_filter(raw,2*radius+1,mode="nearest")
    pitch[~active] = 0
    # Bridge brief tracking gaps and octave flips only inside a stable note.
    edges = np.r_[0,np.flatnonzero(np.diff(pitch))+1,count]
    for l,r in zip(edges,edges[1:]):
        if l and r<count and r-l<=cfg.smooth+2 and pitch[l-1]==pitch[r]:
            if (not pitch[l] or (cfg.octaves and abs(pitch[l]-pitch[r])==12)) and not attacks.intersection(range(l,r+1)):
                pitch[l:r] = pitch[r]
    # Move pitch boundaries onto nearby pick transients. An onset is used only
    # once, and only if both pitch segments remain long enough afterwards.
    edges = np.r_[0,np.flatnonzero(np.diff(pitch))+1,count]
    size = int(np.ceil(cfg.minimum/1000/STEP))
    aligned = set()
    for a,b,c in zip(edges,edges[1:],edges[2:]):
        if not pitch[b]:
            continue
        # pYIN's long window can still follow the louder previous note for ~55 ms.
        early = 5 if cfg.algo=="pyin" else 3
        nearby = [t for t in range(b-early,b+4) if t in attacks and t not in aligned]
        if nearby:
            t = max(nearby,key=lambda k:strength[k]/(1+.25*abs(k-b)))
            if (not pitch[b-1] or t-a>=size) and c-t>=size and t>a:
                pitch[min(t,b):max(t,b)] = pitch[b] if t<b else pitch[b-1]
                aligned.add(t)
    out = []
    stop = min(end,start+len(y)/SR)
    for group in groups:
        pitch[group.left:group.right] = 0
        for role in ("root","third"):
            out.append(Note(start=round(start+group.left*STEP,5),
                            end=round(min(stop,start+group.right*STEP),5),
                            midi=getattr(group,role),role=role,
                            confidence=round(group.confidence,3)))
    cuts = set(np.flatnonzero(np.diff(pitch))+1)
    for t in attacks:
        if t>=size and t+size<=count and pitch[t] and np.all(pitch[t-size:t+size]==pitch[t]):
            cuts.add(t)
    left = 0
    for right in sorted(cuts|{count}):
        m = pitch[left]
        t0,t1 = start+left*STEP,min(end,start+right*STEP,start+len(y)/SR)
        if m and t1-t0>=cfg.minimum/1000:
            conf = float(np.mean(reliability[left:right]))
            if conf>=cfg.threshold/100:
                out.append(Note(start=round(t0,5),end=round(t1,5),midi=int(m),confidence=round(conf,3)))
        left = right
    return sorted(out,key=lambda n:n.start)
