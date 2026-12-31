import io
import subprocess
import tempfile
from pathlib import Path
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy import signal

SR = 22050
MAX_TIME = 600
FORMATS = {"mp3":"mp3","wav":"wav","m4a":"mov","ogg":"ogg","flac":"flac"}

def decode(data, ext):
    if ext not in FORMATS:
        raise ValueError("Нужен WAV, MP3, FLAC, M4A или OGG")
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder)/("input."+ext)
        dst = Path(folder)/"audio.wav"
        src.write_bytes(data)
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin","-v","error","-xerror",
               "-protocol_whitelist","file","-f",FORMATS[ext],"-i",str(src),
               "-map","0:a:0","-t",str(MAX_TIME+1),"-ac","1","-ar",str(SR),
               "-c:a","pcm_s16le","-map_metadata","-1",str(dst)]
        try:
            subprocess.run(cmd, check=True, timeout=60, capture_output=True)
            duration = sf.info(dst).duration
        except Exception as e:
            raise ValueError("Не удалось прочитать аудиодорожку. Проверьте формат и целостность.") from e
        if not 0.06 <= duration <= MAX_TIME:
            raise ValueError("Допустимая длительность от 60 мс до 10 минут")
        return dst.read_bytes()

def prepare(wav, start, end, profile, instrument):
    x, rate = sf.read(io.BytesIO(wav), dtype="float32")
    x = x[round(start*rate):round(end*rate)]
    if rate != SR or len(x)<0.06*SR:
        raise ValueError("Слишком короткий фрагмент")
    x -= np.mean(x)
    if np.max(abs(x)) < 0.00005:
        return None, profile
    if profile == "auto":
        crest = np.max(abs(x))/(np.sqrt(np.mean(x*x))+1e-8)
        profile = ("acoustic" if instrument != "electric" else
                   "gain" if crest < 2.2 else "drive" if crest < 3.6 else "clean")
    hi = dict(acoustic=6900,clean=5300,drive=4000,gain=3100)[profile]
    sos = signal.butter(2,[47,hi],fs=SR,btype="bandpass",output="sos")
    y = signal.sosfiltfilt(sos,x)
    return (y*.94/np.max(abs(y))).astype("float32"), profile
