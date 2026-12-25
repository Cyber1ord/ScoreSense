# the 22 joints used in the match, in three.js axes (x right of screen, y up, z forward)
import numpy as np
BONES = ['Pelvis','Spine','Spine1','Spine2','Neck','Head','L Clavicle','L UpperArm','L Forearm','L Hand','R Clavicle','R UpperArm','R Forearm','R Hand','L Thigh','L Calf','L Foot','L Toe0','R Thigh','R Calf','R Foot','R Toe0']
PAR = [-1,0,1,2,3,4,3,6,7,8,3,10,11,12,0,14,15,16,0,18,19,20]
M = np.array([[1,0,0],[0,0,1],[0,-1,0]], float)      # blender (z up, facing -y) -> three (y up, facing +z)
def qmul(a, b):
    w1,x1,y1,z1 = np.moveaxis(a,-1,0); w2,x2,y2,z2 = np.moveaxis(b,-1,0)
    return np.stack([w1*w2-x1*x2-y1*y2-z1*z2, w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2], -1)
def qinv(q): return q*np.array([1.,-1,-1,-1])
def qrot(q, v):
    u = q[...,1:]; w = q[...,:1]; t = 2*np.cross(u, v); return v + w*t + np.cross(u, t)
def q2m(q):
    w,x,y,z = np.moveaxis(q,-1,0)
    return np.stack([np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],-1),np.stack([2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],-1),np.stack([2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1)],-2)
def m2q(m):
    m = np.asarray(m, float); t = np.trace(m, axis1=-2, axis2=-1)
    q = np.zeros(m.shape[:-2]+(4,))
    c = np.stack([t, m[...,0,0], m[...,1,1], m[...,2,2]], -1).argmax(-1)
    for k in range(4):
        i = c == k
        if not i.any(): continue
        a = m[i]
        if k == 0:
            s = np.sqrt(np.maximum(t[i]+1,1e-12))*2; q[i] = np.stack([.25*s,(a[:,2,1]-a[:,1,2])/s,(a[:,0,2]-a[:,2,0])/s,(a[:,1,0]-a[:,0,1])/s],-1)
        elif k == 1:
            s = np.sqrt(np.maximum(1+a[:,0,0]-a[:,1,1]-a[:,2,2],1e-12))*2; q[i] = np.stack([(a[:,2,1]-a[:,1,2])/s,.25*s,(a[:,0,1]+a[:,1,0])/s,(a[:,0,2]+a[:,2,0])/s],-1)
        elif k == 2:
            s = np.sqrt(np.maximum(1+a[:,1,1]-a[:,0,0]-a[:,2,2],1e-12))*2; q[i] = np.stack([(a[:,0,2]-a[:,2,0])/s,(a[:,0,1]+a[:,1,0])/s,.25*s,(a[:,1,2]+a[:,2,1])/s],-1)
        else:
            s = np.sqrt(np.maximum(1+a[:,2,2]-a[:,0,0]-a[:,1,1],1e-12))*2; q[i] = np.stack([(a[:,1,0]-a[:,0,1])/s,(a[:,0,2]+a[:,2,0])/s,(a[:,1,2]+a[:,2,1])/s,.25*s],-1)
    return q/np.linalg.norm(q, axis=-1, keepdims=True)
def between(a, b):          # shortest turn from direction a to b
    a = a/np.linalg.norm(a); b = b/np.linalg.norm(b); q = np.concatenate([[1+a@b], np.cross(a,b)]); return q/np.linalg.norm(q)
def smooth_signs(q):        # neighbouring frames on the same side, so blending never takes the long way
    q = q.copy()
    for f in range(1, len(q)):
        s = np.sum(q[f]*q[f-1], -1) < 0; q[f][s] *= -1
    return q
