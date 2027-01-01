"""a new face (npz of nh2.py) becomes a head of the game.  mkhead.py FACE.npz BASE NUMBER"""
import sys; sys.path.insert(0,'/home/claude/sports-prediction-app/manager/tools/figures'); sys.path.insert(0,'/tmp/v2')
import numpy as np, json, shutil, hb; import build_people as bp; from PIL import Image
f,base,no=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); d=np.load(f); n=len(d['p']); G=hb.D
h=dict(p=d['p'].astype(float),u=np.c_[d['u'][:,0],1-d['u'][:,1]],b=d['b'].astype(int),w=d['w'],i=d['i'],k=d['k'],d=d['d'].transpose(1,0,2).reshape(n,-1)); K=hb.load('kit'); kit=dict(p=K['p'],i=K['i'][:,[0,2,1]])
strip=(h['k']==6)&(h['p'][:,1]<1.4745)&(h['u'][:,1]<.30)&(np.abs(h['u'][:,0]-.5)<.25); h['u'][strip,1]+=np.clip((1.4745-h['p'][strip,1])/.08,0,1)*.09
live=h['i'][h['k'][h['i'][:,0]]!=7]; h['n']=np.zeros((n,3)); s=h['k']!=7; h['n'][s]=bp.smooth(h['p'],live)[s]; t7=~s; h['n'][t7]=bp.norm(h['p'][t7]-np.array([0,1.665,-.005]))
q=h['d'].reshape(n,-1,3); shut={**h,'i':live}; ao=bp.sky(shut,[kit]); free=bp.sky(shut,[]); low=1-bp.st(1.485,1.53,h['p'][:,1]); ao=np.maximum(ao,low*free*.78); lip=(h['k']==6)&(np.linalg.norm(q[:,0],axis=1)>.002)&(abs(h['p'][:,0])<.036)&(h['p'][:,2]>.085); ao=np.where(lip,np.maximum(ao,.9*bp.sky({**shut,'p':h['p']+q[:,0]},[kit])),ao)
h['dn']=np.stack([np.where((h['k']==7)[:,None],0,bp.smooth(h['p']+q[:,e],live)-h['n']) for e in range(q.shape[1])]); h['c']=np.c_[ao,h['k']/10.,np.zeros((n,1)),np.ones(n)]; o=np.argsort(h['k'][h['i'][:,0]]==7,kind='stable'); h['i']=h['i'][o]
bp.write(f'head{no:02d}',h,{'tufts':int((h['k'][h['i'][:,0]]==7).sum())})
mask=np.asarray(Image.open(G+f'h{base:02d}_c.webp').convert('RGBA'))[:,:,3]/255.; mask=np.clip((mask-.251)/.749,0,1); S=len(mask); T=h['i'][h['k'][h['i'][:,0]]==6]; v=d['u']; w=mask[np.clip((v[:,1]*S).astype(int),0,S-1),np.clip((v[:,0]*S).astype(int),0,S-1)]
old=hb.load(f'hair{base:02d}'); print('old hair: how much',np.unique(old['c'][:,1].round(2))[:12],'faces',len(old['i']),old['h'].get('layers'))
T=T[w[T].mean(1)>.04]; used=np.unique(T); new=np.full(n,-1); new[used]=np.arange(len(used)); T=new[T]; m=len(used); L=bp.SHELLS; lv=np.repeat((np.arange(L)+1)/L,m)
bp.write(f'hair{no:02d}',{**{x:np.concatenate([h[x][used]]*L) for x in ('p','n','u','b','w','k')},'d':np.zeros((m*L,0)),'c':np.c_[np.tile(ao[used],L),np.tile(w[used],L),lv,np.ones(m*L)],'i':np.concatenate([T+e*m for e in range(L)])},{'layers':L})
