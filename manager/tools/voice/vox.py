import numpy as np, onnxruntime as ort, sys, re
sys.path.insert(0,'/tmp/voice')
from kokoro_onnx import Kokoro
from phon import ipa
R=24000
class Vox:
    def __init__(s,threads=1):
        o=ort.SessionOptions(); o.intra_op_num_threads=threads; o.inter_op_num_threads=1
        s.s=ort.InferenceSession('/tmp/voice/kokoro-x.onnx',o,providers=['CPUExecutionProvider'])
        s.k=Kokoro.from_session(s.s,'/tmp/voice/voices-v1.0.bin'); s.v=s.k.voices
        s.t=s.k.tokenizer
    def style(s,voice,n):
        if isinstance(voice,str): return s.v[voice][n]
        return sum(w*s.v[v][n] for v,w in voice)
    def raw(s,ph,voice,speed=1.1,dmul=None,fmul=None,nadd=None,row=None):
        """-> sound, length of every sound in frames of 600 samples (with the two silences), pitch, loudness"""
        tk=s.t.tokenize(ph); n=len(tk)
        a={'tokens':np.array([[0,*tk,0]],np.int64),'style':np.asarray(s.style(voice,n if row is None else row),np.float32).reshape(1,256),'speed':np.array([speed],np.float32),
           'dmul':np.ones((1,1),np.float32) if dmul is None else np.asarray(dmul,np.float32).reshape(1,-1),
           'fmul':np.ones((1,1,1),np.float32) if fmul is None else np.asarray(fmul,np.float32).reshape(1,1,-1),
           'nadd':np.zeros((1,1,1),np.float32) if nadd is None else np.asarray(nadd,np.float32).reshape(1,1,-1)}
        x,d,f,e=s.s.run(None,a); return x.ravel(),d.ravel(),f.ravel(),e.ravel()
    def text(s,t,lang='en-gb'): return ipa(t,lang)
