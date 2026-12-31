import unittest
import io
import mido
from backend.schema import Config,Note,Score
from backend.export import render

class ExportTests(unittest.TestCase):
    def test_formats(self):
        score = Score(config=Config(),notes=[Note(start=0.2,end=.5,midi=40),Note(start=.5,end=.88,midi=42)])
        self.assertIn(b"E2 |-0",render(score,"txt"))
        self.assertTrue(render(score,"pdf").startswith(b"%PDF"))
        f = mido.MidiFile(file=io.BytesIO(render(score,"mid")))
        self.assertAlmostEqual(f.length,.88)
        self.assertEqual([msg.note for msg in f if msg.type=="note_on"],[40,42])
