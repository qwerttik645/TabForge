import io
import unittest
from pathlib import Path
import mido
import numpy as np
from .contrast import audio,CHORDS,LINES
from backend.guitar import arrange,chord_name
from backend.pitch import detect
from backend.export import render
from backend.schema import Config,Note,Score

def strums():
    wav,times,d = audio("strum",list(CHORDS.values()),.56)
    path=Path("tests/audio/strums.wav")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(wav)
    return wav,times,d

class HarmonyTests(unittest.TestCase):
    def test_strums(self):
        wav,times,d = strums()
        cfg=Config()
        rows=arrange(detect(wav,0,d,cfg),cfg)
        self.assertEqual(len(rows),2*len(CHORDS),[(n["note"],n["chord"]) for n in rows])
        for k,(symbol,t) in enumerate(zip(CHORDS,times)):
            root,third=rows[k*2:k*2+2]
            self.assertEqual(root["chord"],symbol)
            self.assertEqual(third["chord"],symbol)
            self.assertEqual(root["role"],"root")
            self.assertEqual(third["role"],"third")
            self.assertLess(abs(root["start"]-t),.055)
            self.assertEqual(root["start"],third["start"])
            self.assertEqual(root["end"],third["end"])
            self.assertNotEqual(root["string"],third["string"])
            self.assertEqual((third["midi"]-root["midi"])%12,3 if symbol.endswith("m") else 4)

    def test_inversions_and_dyads(self):
        wav,t,d=audio("triads",[[48,52,57],[47,52,56],[57,60],[52,56]],.5)
        for algo in ("ai","pyin"):
            cfg=Config(algo=algo)
            rows=arrange(detect(wav,0,d,cfg),cfg)
            self.assertEqual([n["chord"] for n in rows if n["role"]=="root"],["Am","E","Am","E"],algo)

    def test_all_keys(self):
        examples=[[m,m+k,m+7] for m in range(45,57) for k in (3,4)]
        wav,times,d=audio("strum2",examples,.41,3802)
        cfg=Config(algo="ai")
        rows=arrange(detect(wav,0,d,cfg),cfg)
        self.assertEqual(len(rows),2*len(examples))
        for t,group,row in zip(times,examples,rows[::2]):
            self.assertEqual(row["chord"],chord_name(*group[:2]))
            self.assertLess(abs(row["start"]-t),.05)

    def test_multiple_strums(self):
        labels=["Am"]*3+["E"]*3
        wav,times,d=audio("strum3",[CHORDS[k] for k in labels],.43,999)
        cfg=Config(algo="ai")
        rows=arrange(detect(wav,0,d,cfg),cfg)
        self.assertEqual([row["chord"] for row in rows[::2]],labels)

    def test_names(self):
        for m in range(40,76):
            self.assertTrue(chord_name(m,m+15).endswith("m"))
            self.assertFalse(chord_name(m,m+4).endswith("m"))
            self.assertIsNone(chord_name(m,m+7))

    def test_no_third(self):
        wav,t,d=audio("power",[[40,47],[45,52,57],[50,57],[45],[52],[55]],.38)
        notes=detect(wav,0,d,Config(algo="ai"))
        self.assertFalse(any(n.role for n in notes))
        wav,t,d=strums()
        self.assertFalse(any(n.role for n in detect(wav,0,d,Config(algo="ai",chords=False))))

    def test_repeated_and_ringing(self):
        for name in ("ringing","picked"):
            line,duration=LINES[name]
            wav,t,d=audio(name,[[m] for m in line],duration)
            notes=detect(wav,0,d,Config())
            self.assertFalse(any(n.role for n in notes))
            self.assertEqual([n.midi for n in notes],line)

    def test_export_and_positions(self):
        cfg=Config()
        pair=[Note(midi=m,start=.1,end=.6) for m in (45,48)]
        rows=arrange(pair,cfg)
        self.assertNotEqual(rows[0]["string"],rows[1]["string"])
        self.assertTrue(all(n["string"] for n in rows))
        score=Score(config=cfg,notes=pair)
        lines=render(score,"txt").decode().splitlines()
        column=lines[3].index("Am")
        self.assertEqual(sum(s[column].isdigit() for s in lines[4:10]),2)
        midi=mido.MidiFile(file=io.BytesIO(render(score,"mid")))
        self.assertEqual([m.text for m in midi if m.type=="marker"],["Am"])
        self.assertEqual([m.time for m in midi if m.type=="note_on"],[0,0])
        self.assertTrue(render(score,"pdf").startswith(b"%PDF"))
        pair.pop()
        self.assertIsNone(arrange(pair,cfg)[0]["chord"])
        self.assertNotIn(b"Am",render(Score(config=cfg,notes=pair),"txt"))
