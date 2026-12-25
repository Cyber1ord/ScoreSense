# the lines of a pitch as distances: one quarter, 5 cm a point. Red: how far it is to the middle of the nearest line (0 to 0.5 m). Green: how worn the grass is.
# Blue: how much the line lies across x (1 = a goal line, 0 = a touch line), so that the shader knows how broad a point of the screen is there
import numpy as np
from PIL import Image
S=0.05; W,H=58.4,40.0
nx,nz=int(W/S),int(H/S)
x=(np.arange(nx)+.5)*S; z=(np.arange(nz)+.5)*S
X,Z=np.meshgrid(x,z)
d=np.full(X.shape,9.0)
def seg(x0,z0,x1,z1):
    global d
    dx,dz=x1-x0,z1-z0; L=dx*dx+dz*dz
    t=np.clip(((X-x0)*dx+(Z-z0)*dz)/L,0,1) if L else 0
    d=np.minimum(d,np.hypot(X-x0-t*dx,Z-z0-t*dz))
seg(52.5,0,52.5,34); seg(0,34,52.5,34); seg(0,0,0,34)            # goal line, touch line, half-way line
seg(36,0,36,20.15); seg(36,20.15,52.5,20.15)                       # penalty area
seg(47,0,47,9.15); seg(47,9.15,52.5,9.15)                          # goal area
d=np.minimum(d,np.abs(np.hypot(X,Z)-9.15))                         # centre circle
a=np.hypot(X-41.5,Z)
arc=np.abs(a-9.15); d=np.minimum(d,np.where(X<=36.0,arc,9))        # the arc in front of the area
k=np.hypot(X-52.5,Z-34); d=np.minimum(d,np.where((X<52.5)&(Z<34),np.abs(k-1),9))   # corner
d=np.minimum(d,np.maximum(np.hypot(X,Z)-.16+.062,0))               # centre spot
d=np.minimum(d,np.maximum(a-.14+.062,0))                           # penalty spot
r=np.clip(d/0.5,0,1)
worn=np.maximum(np.maximum(1-np.hypot((X-50.2)*.26,Z*.15),.68-np.hypot(X,Z)*.30),.42-np.abs(Z-35.1)*.8)
g=np.clip(worn,0,1)
from scipy import ndimage as ni
idx=ni.maximum_filter(d,3)
far_=np.where(d<.06,9,d)
gz,gx=np.gradient(d)
bad=(d<.06)
near=ni.distance_transform_edt(bad,return_distances=False,return_indices=True)
gx=gx[near[0],near[1]]; gz=gz[near[0],near[1]]; n=np.abs(gx)/np.maximum(np.hypot(gx,gz),1e-6)
im=np.zeros((nz,nx,3),np.uint8); im[...,2]=np.round(np.clip(n,0,1)*255); im[...,0]=np.round(r*255); im[...,1]=np.round(g*255)
Image.fromarray(im).save('/home/claude/sports-prediction-app/manager/ground/marks.png')
print(im.shape)
