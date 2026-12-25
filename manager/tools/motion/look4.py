from anchors import *
rows=[]
for n,up in (('35_17',6),('35_22',7),('78_06',9),('16_36',6),('143_01',7),('128_02',8),('127_06',9),('104_04',6),('104_48',8),('09_04',7)):
    c=anchor(n,up=up); f=np.linspace(0,N,13)[:-1].astype(int); print(n,round(c['v'],2),'T',round(c['T'],2),'sweep',round(c['s'],2),'hip',c['h'][:,1].min().round(3),c['h'][:,1].max().round(3)); rows.append([(0,.7+i*1.15,0,c['h'][j],c['q'][j],None) for i,j in enumerate(f)])
show(rows,'/tmp/gd/c4.png',wide=14.5)
