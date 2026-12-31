"""Identify the third and the root only when they coexist in the signal."""
from dataclasses import dataclass
import numpy as np
from scipy import fft, ndimage
from .audio import SR

LOW, HIGH = 36, 90
MIDIS = np.arange(LOW, HIGH)
PITCH_CLASSES = MIDIS % 12
ROOTS = np.repeat(np.arange(12), 2)
THIRDS = (ROOTS + np.tile([4,3],12)) % 12
FIFTHS = (ROOTS + 7) % 12


@dataclass
class Harmony:
    left: int
    right: int
    root: int
    third: int
    confidence: float


def spectral_support(y, count, hop, report):
    """Peaks with parabolic interpolation; suppress harmonics explained by a lower pitch."""
    length, nfft = 3072, 8192
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(y, length//2), length)[::hop]
    window = np.hanning(length).astype("float32")
    support = np.zeros((count, len(MIDIS)), dtype="float32")
    for start in range(0,count,256):
        report(90+6*start/count)
        mag = np.abs(fft.rfft(frames[start:start+256]*window,n=nfft))[:,:640]
        center = mag[:,1:-1]
        peak = (center>mag[:,:-2]) & (center>=mag[:,2:])
        i,k = np.where(peak & (center>.075*np.max(mag,axis=1,keepdims=True)))
        k += 1
        a,b,c = mag[i,k-1],mag[i,k],mag[i,k+1]
        delta = .5*(a-c)/(a-2*b+c-1e-12)
        midi = np.rint(69+12*np.log2((k+delta)*SR/(nfft*440))).astype(int)
        within = (midi>=LOW)&(midi<HIGH)
        np.maximum.at(support,(start+i[within],midi[within]-LOW),b[within])
    support /= np.maximum(1e-7,support.max(axis=1,keepdims=True))
    # The 3rd and 5th harmonics in particular look like extra chord tones.
    # Do not let a single low string imply its own major triad.
    for offset in (19,28,31,34,38,40,42,43,45,46,47,49,50,51):
        support[:,offset:] *= np.where(support[:,:-offset]>.14,.04,1.)
    return support


def evidence(spectrum, ai):
    if ai is None:
        confidence = np.minimum(1,spectrum*1.35)
    else:
        activations = ai[:,LOW-21:HIGH-21]
        # Spectral and learned evidence must support the same absolute pitch.
        confidence = .72*activations+.28*np.sqrt(spectrum)
        confidence[(activations<.26)|(spectrum<.085)] = 0
        # A strong separate sinusoid can be missed by the guitar model.
        confidence = np.maximum(confidence,np.where(spectrum>.49,.64*spectrum,0))
    chroma = np.column_stack([confidence[:,PITCH_CLASSES==pc].max(axis=1) for pc in range(12)])
    bass = np.argmax(confidence>.36,axis=1) % 12
    root,third,fifth = (chroma[:,idx] for idx in (ROOTS,THIRDS,FIFTHS))
    pair = np.minimum(root,third)
    # A full triad should outrank its embedded third + fifth dyad, even in inversion.
    scores = .60*pair+.20*np.maximum(root,third)+.20*fifth
    scores += .05*(bass[:,None]==ROOTS)
    scores[(pair<.36)|((pair<.46)&(fifth<.32))] = 0
    return scores,confidence


def harmonies(y,active,ai,attacks,cfg,hop,report):
    if not cfg.chords:
        return []
    count = len(active)
    spectrum = spectral_support(y,count,hop,report)
    scores,confidence = evidence(spectrum,ai)
    scores[~active] = 0
    filtered = ndimage.uniform_filter1d(scores,5,axis=0,mode="nearest")
    best = filtered.argmax(axis=1)
    strength = filtered.max(axis=1)
    labels = np.where(strength>=max(.35,cfg.threshold/100*.78),best,-1)
    edges = np.r_[0,np.flatnonzero(np.diff(labels))+1,count]
    # Fill short dropouts inside the same sustained chord, never across silence.
    for l,r in zip(edges,edges[1:]):
        if 0<l and r<count and r-l<=4 and labels[l-1]==labels[r] and active[l:r].all():
            labels[l:r] = labels[r]
    edges = np.r_[0,np.flatnonzero(np.diff(labels))+1,count]
    minimum = max(9,int(np.ceil(cfg.minimum/1000*SR/hop)))
    runs = []
    for l,r in zip(edges,edges[1:]):
        code = labels[l]
        if code<0 or r-l<minimum:
            continue
        level = float(scores[l:r,code].mean())
        if level<max(.36,cfg.threshold/100):
            continue
        # Prefer sounding octaves. Favor the bass root over its octave doublings.
        avg = confidence[l:r].mean(axis=0)
        def representative(pc):
            ids = np.flatnonzero(PITCH_CLASSES==pc)
            return int(MIDIS[ids[np.flatnonzero(avg[ids]>=.68*avg[ids].max())[0]]])
        root = representative(ROOTS[code])
        third = representative(THIRDS[code])
        # A fading string can briefly coexist with the next picked single note.
        # Reject the overlap if the two solo pitches flank a short, bare dyad.
        if r-l<20 and avg[PITCH_CLASSES==FIFTHS[code]].max()<.34:
            pair = [root-LOW,third-LOW]
            before = confidence[max(0,l-10):max(0,l-3),pair]
            after = confidence[r+3:r+10,pair]
            if len(before) and len(after):
                pre,post = before.mean(axis=0),after.mean(axis=0)
                if pre.max()>.48 and post.max()>.48 and pre.argmax()!=post.argmax():
                    continue
        def attack_near(frame):
            nearby = [t for t in range(frame-5,frame+6) if t in attacks]
            return min(nearby,key=lambda t:abs(t-frame),default=frame)
        left,right = attack_near(l),attack_near(r)
        if right-left<minimum:
            left,right = l,r
        if runs and runs[-1].right+7>=left and active[runs[-1].right:left].all():
            left = runs[-1].right = attack_near((runs[-1].right+left)//2)
        # Keep distinct strums of the same harmony as separate events.
        last = left
        for t in range(left+minimum,right-minimum+1):
            if t not in attacks:
                continue
            if t-last>=minimum:
                runs.append(Harmony(last,t,root,third,min(level,1.)))
                last=t
        runs.append(Harmony(last,right,root,third,min(level,1.)))
    return runs
