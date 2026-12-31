from pathlib import Path
import hashlib
import sys
import subprocess
import zipfile

root = Path("models")
root.mkdir(exist_ok=True)
wheel = root / "basic_pitch-0.4.0-py2.py3-none-any.whl"
if not wheel.exists():
    subprocess.check_call([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:", "basic-pitch==0.4.0", "-d", str(root)])
if hashlib.sha256(wheel.read_bytes()).hexdigest() != "738adb503aae7fdfc7d1e1511aa0ce35052315f260a19531ef4c356708425db0":
    raise ValueError("Неверная контрольная сумма модели")
with zipfile.ZipFile(wheel) as z:
    for name in z.namelist():
        if name.endswith(("/nmp.onnx", "/LICENSE", "/NOTICE")):
            (root / Path(name).name).write_bytes(z.read(name))
