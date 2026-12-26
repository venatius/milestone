"""Minimal reader for the uncompressed or deflated GeoTIFFs returned by the Planetary Computer API."""
import struct
import zlib

import numpy as np


def tif(fn):
    b=open(fn,'rb').read(); off=struct.unpack('<I',b[4:8])[0]; n=struct.unpack('<H',b[off:off+2])[0]; T={}
    sz={1:1,2:1,3:2,4:4,5:8,6:1,8:2,9:4,11:4,12:8,16:8}; fm={1:'B',3:'H',4:'I',11:'f',12:'d',16:'Q'}
    for i in range(n):
        t,ty,c,v=struct.unpack('<HHI4s',b[off+2+i*12:off+14+i*12]); s=sz.get(ty,1)*c
        r=v[:s] if s<=4 else b[struct.unpack('<I',v)[0]:struct.unpack('<I',v)[0]+s]
        T[t]=struct.unpack('<%d%s'%(c,fm[ty]),r) if ty in fm else r
    W,H=T[256][0],T[257][0]; spp=T.get(277,(1,))[0]; bits=T[258][0]; sf=T.get(339,(1,))[0]; dt={(1,8):'u1',(1,16):'<u2',(2,16):'<i2',(3,32):'<f4'}[(sf,bits)]
    comp=T.get(259,(1,))[0]; pl=T.get(284,(1,))[0]; pred=T.get(317,(1,))[0]
    tiled=322 in T; tw,th=(T[322][0],T[323][0]) if tiled else (W,T.get(278,(H,))[0]); offs,cnt=(T[324],T[325]) if tiled else (T[273],T[279])
    nx=-(-W//tw); ny=-(-H//th); out=np.zeros((spp,H,W),dt); k=0
    for p in range(spp if pl==2 else 1):
        for j in range(ny):
            for i in range(nx):
                d=b[offs[k]:offs[k]+cnt[k]]; k+=1
                if comp in(8,32946): d=zlib.decompress(d)
                elif comp!=1: raise ValueError('comp',comp)
                h=th if tiled else min(th,H-j*th); s=1 if pl==2 else spp
                a=np.frombuffer(d,dt,h*tw*s).reshape(h,tw,s).copy()
                if pred==2: a=np.cumsum(a,1,dtype=a.dtype)
                elif pred==3: raise ValueError('pred3')
                a=a[:H-j*th,:W-i*tw]
                for q in range(s): out[p+q,j*th:j*th+a.shape[0],i*tw:i*tw+a.shape[1]]=a[:,:,q]
    return out
