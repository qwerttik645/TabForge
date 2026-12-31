import hashlib
import threading
import time
import uuid
import logging
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .audio import decode, SR
from .schema import Config, Score
from .guitar import arrange
from .pitch import detect

app = FastAPI(docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","testserver"])
pool = ThreadPoolExecutor(max_workers=1)
mutex = threading.Lock()
jobs = {}
cache = OrderedDict()
tracks = OrderedDict()
LIMIT = 64*1024*1024

@app.middleware("http")
async def local(request:Request, call_next):
    if request.method!="GET" and request.headers.get("X-TabForge")!="1":
        return Response(status_code=403)
    if int(request.headers.get("content-length","0"))>LIMIT:
        return Response(status_code=413)
    return await call_next(request)

@app.get("/api/ready")
def ready():
    return {"app":"TabForge"}

@app.post("/api/load")
async def load(request: Request, ext:str):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>LIMIT:
            raise HTTPException(413,"Лимит файла 64 МБ")
    key = hashlib.sha256(data).hexdigest()
    if key not in tracks:
        try:
            tracks[key] = await run_in_threadpool(decode,data,ext.lower())
        except ValueError as exc:
            raise HTTPException(400,str(exc))
    tracks.move_to_end(key)
    while len(tracks)>5:
        tracks.popitem(last=False)
    return Response(tracks[key],media_type="audio/wav",headers={"X-Track":key})

class Cancelled(Exception):
    pass

def work(job,key,wav,start,end,cfg):
    def report(value):
        if job["cancel"]:
            raise Cancelled
        job["progress"] = round(value)
    try:
        report(2)
        result = detect(wav,start,end,cfg,report)
        report(98)
        with mutex:
            cache[key] = result
            if len(cache)>16:
                cache.popitem(last=False)
            job.update(progress=100,notes=result)
    except Cancelled:
        job.update(error="Анализ отменён")
    except Exception:
        logging.exception("Transcription failed")
        job.update(error="Ошибка анализа. Проверьте установку модели и журнал сервера.")

@app.post("/api/run")
async def run(track:str,start:float,end:float,cfg:Config):
    if track not in tracks:
        raise HTTPException(404,"Откройте запись заново")
    if not 0<=start<end<=600.01 or end-start<.06:
        raise HTTPException(400,"Выберите хотя бы 60 мс")
    key = (track,start,end,cfg.model_dump_json(include={"algo","profile","instrument","minimum","sensitivity","threshold","smooth","octaves","chords"}))
    jid = uuid.uuid4().hex
    with mutex:
        for i,j in list(jobs.items()):
            if time.monotonic()-j["created"]>3600 or (len(jobs)>28 and ("notes" in j or "error" in j)):
                del jobs[i]
        if len(jobs)>=32:
            raise HTTPException(429,"Очередь заполнена")
        job = jobs[jid] = dict(created=time.monotonic(),progress=0,cancel=False)
        if key in cache:
            job.update(progress=100,notes=cache[key])
        else:
            pool.submit(work,job,key,tracks[track],start,end,cfg)
    return jid

@app.get("/api/job/{jid}")
def status(jid:str):
    with mutex:
        if jid not in jobs:
            raise HTTPException(404,"Задача не найдена")
        return jobs[jid].copy()

@app.delete("/api/job/{jid}")
def cancel(jid:str):
    if jid in jobs:
        jobs[jid]["cancel"]=True
    return True

@app.post("/api/arrange")
def tab(score:Score):
    return arrange(sorted(score.notes,key=lambda n:n.start),score.config)

@app.post("/api/export/{ext}")
def export(score:Score,ext:str):
    from .export import render
    try:
        return Response(render(score,ext),media_type={"mid":"audio/midi","pdf":"application/pdf","txt":"text/plain"}[ext])
    except ValueError as exc:
        raise HTTPException(400,str(exc))

app.mount("/",StaticFiles(directory="frontend",html=True),name="ui")
