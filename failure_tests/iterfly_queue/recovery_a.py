import json
from copy import deepcopy
from rholang.test_trial_check import CheckedFixture, row, receipt
from rholang.test_activation_race import RUN, URI
from rholang import gslt, trial_worker, evidence
W=trial_worker.next_trial
def short(x): return json.dumps(x).replace('0'*120,'..')[:230]
def cmd(f, role, sig, dep):
    return f.reply(dict(role=role, term=gslt.Call(sig).term(RUN, URI)), dep)
def branch(t, n, slots):
    f=CheckedFixture(); f.batch=n
    st=[r for r in t if r['batch']<=n and 'state' in r['raw']['views']['observer']['receipts'][0]][-1]
    f.state=deepcopy(st['raw']['views']['observer']['receipts'][0]['state']); f.slots=deepcopy(slots); return f
runs={}
for o25 in ((0,1),(1,0)):
  for o43 in ((0,1),(1,0)):
    f=CheckedFixture(orders={25:o25,43:o43}); f.run('TrialCheck'); runs[o25,o43]=f.trace
a=runs[(0,1),(0,1)]; b=runs[(1,0),(0,1)]; c=runs[(0,1),(1,0)]
T={n:row(a,n)['deploy'] for n in (24,34,37)}
print('ASK1')
print(' keep verdict by order:', receipt(a,25)['kind'], receipt(a,25)['details'][3], '|', receipt(b,25)['kind'], receipt(b,25)['details'][3])
print(' cleared slots by order:', list(receipt(a,25,2)['details'][1][1]), list(receipt(b,25,2)['details'][1][1]))
print(' read26 identical across orders:', receipt(a,26)==receipt(b,26), ' rows>25 identical:', [r for r in a if r['batch']>25]==[r for r in b if r['batch']>25])
for tr,name in ((a,'KeepFirst'),(b,'HearFirst')):
    print(' ',name,'worker@26 job24:', W(receipt(tr,26),row(tr,26)['deploy'],RUN,T[24]), 'job None:', W(receipt(tr,26),row(tr,26)['deploy'],RUN))
# late Keep for 24 at later prefixes
slots44=receipt(a,44)['details'][1][1]; slots42=receipt(a,42)['details'][1][1]
for n,sl in ((25,{}),(33,{}),(34,{}),(37,{}),(42,slots42),(44,slots44)):
    f=branch(a,n,sl); r=cmd(f,'runner',['Trial',T[24],'Keep'],'late')
    print('  late Trial(24,Keep) after batch',n,'->',r['kind'],short(r['details'][3]))
r42=receipt(a,42); d42=row(a,42)['deploy']
print(' worker@42 job34:',short(W(r42,d42,RUN,T[34])),' job37:',short(W(r42,d42,RUN,T[37])),' unbound:',short(W(r42,d42,RUN)))
f=branch(a,42,slots42)
for m in ('Keep','Augment','Replace'):
    r=cmd(f,'runner',['Trial',T[34],m],'old'+m); print('  Trial(34,%s)@42 ->'%m, r['kind'], short(r['details'][3:]))
print(' 34 and 37 same goal+clauses:', receipt(a,34)['state'][2][1:]==receipt(a,37)['state'][2][1:], ' same facts:', receipt(a,34)['state'][0]==receipt(a,37)['state'][0])
print(' slots stored for 34 at 35 equal slots for 37 at 40 (results only):', [receipt(a,35,q)['details'][4] for q in (1,2)]==[receipt(a,40,q)['details'][4] for q in (2,3)])
print('ASK2')
ra,rc=receipt(a,44),receipt(c,44)
da,dc=ra['details'][1],rc['details'][1]
print(' read44 differs across order43 only in Replace writer:', da[0]==dc[0], da[1]['Keep']==dc[1]['Keep'], da[1]['Augment']==dc[1]['Augment'], da[1]['Replace'][1]==dc[1]['Replace'][1], da[1]['Replace'][0][-3:], dc[1]['Replace'][0][-3:])
print(' winners at 43:', row(a,43,1)['deploy'][-3:], row(c,43,2)['deploy'][-3:], ' loser named anywhere in read44:', row(a,43,2)['deploy'] in json.dumps(ra))
print(' worker@44 job37:', short(W(ra,row(a,44)['deploy'],RUN,T[37])), ' job34:', short(W(ra,row(a,44)['deploy'],RUN,T[34])))
alt=deepcopy(ra); alt['details'][1][1]['Replace']=['not-a-deploy',['garbage']]; alt['details'][1][1]['Keep']=None
print(' worker@44 with garbage slot contents:', short(W(alt,row(a,44)['deploy'],RUN,T[37])))
# after Compared / Authorized: fixture read vs Rholang reading
for n in (45,46):
    f=branch(a,n,slots44); r=cmd(f,'runner',['Trials'],'rd%d'%n)
    print(' fixture Trials read after batch',n,'(progress',f.state[2][0] if f.state[2] else None,'):',short(r['details'][1])[:60])
    try: print('   worker:', W(r,'rd%d'%n,RUN,T[37]))
    except Exception as e: print('   worker raised', repr(e))
    # what the Rholang book would hold by reading trial_collection.rho:151-165: unchanged record
    rh=dict(r,details=['rd%d'%n, da]); print('   worker on Rholang-retained record:', short(W(rh,'rd%d'%n,RUN,T[37])))
# Stale
f=branch(a,46,slots44); prog=f.state[2]; approval=prog[4]; rows=prog[3][3]
bad=deepcopy(rows); bad[0][2]='Later' if bad[0][2]!='Later' else 'Now'
r=cmd(f,'runner',['Activate',approval[0],evidence.BUILD,bad],'act')
print(' Activate with changed rows ->',r['kind'],' progress len',len(f.state[2]),' fixture slots kept:',sorted(f.slots))
r=cmd(f,'runner',['Trials'],'rdS'); print('   fixture read after Stale -> worker:', W(r,'rdS',RUN,T[37]))
rh=dict(r,details=['rdS',[f.state,{}]]); print('   Rholang (Stale => [[after,chosen,waiting],{}]) -> worker:', short(W(rh,'rdS',RUN,T[37])))
print('   snapshot after Stale == snapshot at 37:', f.state==receipt(a,37)['state'])
