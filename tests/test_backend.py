import unittest
from .benchmark import make
from backend.audio import decode
from backend.guitar import arrange,positions,midi,TUNINGS
from backend.pitch import detect
from backend.schema import Config,Note

class Checks(unittest.TestCase):
    def test_pitch(self):
        for hz,n in [(440,69),(82.41,40),(220,57)]:
            self.assertEqual(midi(hz),n)

    def test_positions(self):
        for name,base in zip(TUNINGS,[40,39,38,38,36]):
            tuning = TUNINGS[name]
            self.assertEqual(positions(base,tuning),[(6,0)])
            self.assertEqual(positions(base,tuning,22,1),[])
            self.assertIn((6,2),positions(base+4,tuning,22,2))
        self.assertEqual(positions(87,TUNINGS["E"],22),[])

    def test_path(self):
        notes = [Note(midi=m,start=i*.08,end=i*.08+.08) for i,m in enumerate([59,60,61,62,63])]
        rows = arrange(notes,Config(mode="fixed",low=4,high=9))
        self.assertTrue(all(4<=n["fret"]<=9 for n in rows))
        notes[0].locked,notes[0].string,notes[0].fret=True,2,0
        self.assertEqual(arrange(notes,Config())[0]["string"],2)

    def test_time(self):
        path,ref,d = make("single")
        rows = detect(path.read_bytes(),0,d,Config())
        self.assertEqual(len(rows),1)
        self.assertAlmostEqual(rows[0].end-rows[0].start,.4,delta=.055)

    def test_formats(self):
        import subprocess,imageio_ffmpeg
        path,_,d = make("single")
        for ext in ["mp3","ogg","m4a","flac","wav"]:
            out = path.with_name("converted."+ext)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-y","-i",str(path),str(out)],check=True)
            self.assertTrue(decode(out.read_bytes(),ext).startswith(b"RIFF"))
        with self.assertRaises(ValueError):
            decode(b"bad","mp3")
