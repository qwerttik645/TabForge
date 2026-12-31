from typing import Literal
from pydantic import BaseModel, Field, model_validator

class Config(BaseModel):
    instrument: Literal["electric","classical","acoustic"]="electric"
    profile: Literal["auto","clean","drive","gain","acoustic"]="auto"
    algo: Literal["auto","ai","pyin"]="auto"
    sensitivity: int=Field(60,ge=0,le=100)
    minimum: int=Field(55,ge=20,le=500)
    threshold: int=Field(32,ge=0,le=100)
    smooth: int=Field(2,ge=0,le=6)
    octaves: bool=True
    chords: bool=True
    tuning: Literal["E","Eb","D","Drop D","Drop C","custom"]="E"
    custom: list[int]=Field([64,59,55,50,45,40],min_length=6,max_length=6)
    frets: Literal[19,20,21,22,24]=22
    capo: int=Field(0,ge=0,le=18)
    mode: Literal["balanced","beginner","minimal","open","fixed"]="balanced"
    low: int=Field(0,ge=0,le=24)
    high: int=Field(12,ge=0,le=24)

    @model_validator(mode="after")
    def check(self):
        if not all(0<=x<=103 for x in self.custom):
            raise ValueError("Недопустимый строй")
        return self

class Note(BaseModel):
    midi: int=Field(ge=0,le=127)
    start: float=Field(ge=0,le=600)
    end: float=Field(gt=0,le=600.001)
    confidence: float=Field(1,ge=0,le=1)
    string: int|None=None
    fret: int|None=None
    locked: bool=False
    role: Literal["root","third"]|None=None

    @model_validator(mode="after")
    def check(self):
        if self.end<=self.start:
            raise ValueError("Неверная длительность")
        return self

class Score(BaseModel):
    config: Config
    notes: list[Note]=Field(max_length=30000)
