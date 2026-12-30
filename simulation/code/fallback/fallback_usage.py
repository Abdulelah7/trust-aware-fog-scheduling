# Counts how often the trust fallback is used (paper, Section VI-E). Seeds 61-90. sim.py here is the released simulator plus counters only.
import json,numpy as np,pandas as pd
from multiprocessing import Pool
import runner,sim
P=dict(runner.BASE,**json.loads('{"tmin":0.65,"alpha":0.7,"gamma":5.0,"fh_greedy":true,"fh_admit":true,"seeded":false}')); P['commit_delay']=runner.load_cd('2s')
CF=[('main',P)]+[(f'mtbf{m}',dict(P,mtbf=float(m),outage_every=m/3)) for m in (3600,900,300,120)]+[(f'mal{f}',dict(P,mal_frac=f)) for f in (.1,.3)]
def f(a):
    tag,p,s=a; sim.FB.clear(); sim.DISP.clear(); sim.BN.clear()
    r=sim.run('Proposed-v2',s,p)
    fb=[x for x in sim.FB if x[1]]; d=sim.DISP
    dn=[x for x in d if x[1]]
    return dict(tag=tag,seed=s,sr=r['success_rate'],ndec=len(sim.FB),nfb=len(fb),last=max([x[0] for x in fb],default=-1),late=sum(x[0]>15 for x in fb),disp=len(d),dfb=len(dn),dfbmal=sum(x[2] for x in dn),dmal=sum(x[2] for x in d),medn=np.median(sim.BN),meann=np.mean(sim.BN))
if __name__=='__main__':
    with Pool(4) as q: D=pd.DataFrame(q.map(f,[(t,p,s) for t,p in CF for s in range(61,91)],chunksize=1))
    D.to_csv(runner.ROOT+'/simulation/results/v3fallback_usage.csv',index=False)
    o=pd.read_csv(runner.ROOT+'/simulation/results/v3main.csv'); o=o[o.method=='Proposed-v2'].set_index('seed').success_rate
    m=D[D.tag=='main'].set_index('seed').sr
    print('max diff vs published',(m-o).abs().max())
    g=D.groupby('tag'); print(g[['sr','ndec','nfb','last','late','disp','dfb','dfbmal','dmal','medn','meann']].mean().round(2).to_string()); print(g[['nfb','last','late']].max()); print(g[['nfb','last']].min())
