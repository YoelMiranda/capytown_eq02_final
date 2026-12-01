"""Pose de tag36h11 por esquinas AprilTag (BL, BR, TR, TL), coordenadas ópticas."""
import math
import cv2
import numpy as np

def estimar_pose(esquinas,K,dist,tamano):
    if not math.isfinite(tamano) or tamano<=0: raise ValueError('Tamano invalido')
    s=tamano/2
    obj=np.array([[-s,s,0],[s,s,0],[s,-s,0],[-s,-s,0]],dtype=np.float64)
    img=np.asarray(esquinas,dtype=np.float64).reshape(4,2)
    if not np.isfinite(img).all(): return None
    candidatos=[]
    try:
        _,rs,ts,*_=cv2.solvePnPGeneric(obj,img,K,dist,flags=cv2.SOLVEPNP_IPPE)
        candidatos.extend(zip(rs,ts))
    except cv2.error:
        pass

    try:
        ok,r,t=cv2.solvePnP(obj,img,K,dist,flags=cv2.SOLVEPNP_ITERATIVE)
        if ok:
            candidatos.append((r,t))
    except cv2.error:
        pass

    soluciones=[]
    for r,t in candidatos:
        R,_=cv2.Rodrigues(r); v=t.reshape(3)
        if not np.isfinite(v).all() or not np.isfinite(R).all() or v[2]<=0 or R[2,2]<=0: continue
        if np.min((obj@R.T+v)[:,2])<=0: continue
        proy,_=cv2.projectPoints(obj,r,t,K,dist)
        error=float(np.sqrt(np.mean(np.sum((proy.reshape(4,2)-img)**2,axis=1))))
        soluciones.append((error,R,v))
    if not soluciones:return None
    error,R,v=min(soluciones,key=lambda a:a[0])
    if error>2.0:return None
    return dict(x=float(v[0]),y=float(v[1]),z=float(v[2]),dth=math.degrees(math.atan2(R[0,2],R[2,2])),error=error)
