import json
from copy import deepcopy
from rholang.test_recheck import RecheckFixture
from rholang.test_last_open import LastOpenFixture
from rholang.test_trial_check import row, receipt
from rholang.test_activation_race import RUN, URI
from rholang import gslt, last_open, learn_worker, activation_race as race
def cmd(f, role, sig, dep): return f.reply(dict(role=role, term=gslt.Call(sig).term(RUN, URI)), dep)
def sh(x): return json.dumps(x).replace('0'*120,'..')[:200]
print('ASK4 Recheck')
F=RecheckFixture(); F.run('Recheck'); t=F.trace
tk=row(t,20)['deploy']
def at(n):
    f=RecheckFixture(); f.batch=n
    f.state=deepcopy([r for r in t if r['batch']<=n and 'state' in r['raw']['views']['observer']['receipts'][0]][-1]['raw']['views']['observer']['receipts'][0]['state']); return f
n42=receipt(t,42)['effect'][1]
a,b=receipt(t,44),receipt(t,45)
print(' 44 vs 45 differ only in field 2:', [i for i in range(6) if a['details'][i]!=b['details'][i]], ' Result deploy 43 present in either:', row(t,43)['deploy'] in json.dumps([a,b]))
# two different writers for the Result at 43
f0=at(42); outs=[]
for w in ('writerX','writerY'):
    f=deepcopy(f0); r=cmd(f,'helper',['Result',n42,'Open',['Ids',['A','B']]],w); c=cmd(f,'agent',['CheckOpen',tk,n42],'read')
    outs.append((r['kind'],f.state,c))
print(' two writers -> same Note state and same read:', outs[0]==outs[1], outs[0][2]['kind'])
# replacement with no local memory: Inspect at Think is Ignored but carries state
f=at(43); ins=cmd(f,'agent',['Inspect'],'ins'); st=ins.get('state')
print(' Inspect after Note:', ins['kind'], 'has state:', st is not None)
num=st[0][2][1][1]; tick=st[1][0][0]
print(' number+ticket derived from that receipt ->', cmd(f,'agent',['CheckOpen',tick,num],'r1')['kind'])
print(' second Result after Note ->', cmd(f,'helper',['Result',n42,'Open',['Ids',['B']]],'dup')['kind'], '; read again ->', cmd(f,'agent',['CheckOpen',tk,n42],'r2')['details'][4:])
# Hear, then everything after
f=at(43); print(' Hear ->',cmd(f,'agent',['Event','x'],'h')['kind'],'; read ->',cmd(f,'agent',['CheckOpen',tk,n42],'r')['kind'])
ask=cmd(f,'agent',['Step'],'s'); n2=ask['effect'][1]
print('  then Step; read(old n) ->',cmd(f,'agent',['CheckOpen',tk,n42],'r')['kind'],' read(new n) ->',cmd(f,'agent',['CheckOpen',tk,n2],'r')['kind'])
cmd(f,'helper',['Answer',n2,['Rests']],'p'); print('  then Pause; read ->',cmd(f,'agent',['CheckOpen',tk,n42],'r')['kind'], '; Did Open still in Past:', ['Did','Open',['Ids',['A','B']]] == f.state[0][3][1][2][2][1])
# Step without Hear
f=at(43); ask=cmd(f,'agent',['Step'],'s'); n2=ask['effect'][1]
print(' Step (no Hear) -> read(old n)',cmd(f,'agent',['CheckOpen',tk,n42],'r')['kind'],' read(new n)',cmd(f,'agent',['CheckOpen',tk,n2],'r')['kind'], ' head of Past still Did Open:', f.state[0][3][1][1][:2])
cmd(f,'helper',['Answer',n2,['Says','hi']],'nag'); print('  then Nag -> read(old)',cmd(f,'agent',['CheckOpen',tk,n42],'r')['kind'],' read(new)',cmd(f,'agent',['CheckOpen',tk,n2],'r')['kind'])
# pending Result at 43 seen as: read Ignored. Is that distinguishable from other refusals?
f=at(42); r1=cmd(f,'agent',['CheckOpen',tk,n42],'r'); f=at(43); cmd(f,'agent',['Event','x'],'h'); r2=cmd(f,'agent',['CheckOpen',tk,n42],'r'); r3=cmd(at(43),'helper',['CheckOpen',tk,n42],'r')
print(' Ignored while Result outstanding == Ignored after Hear == wrong role:', r1==r2==r3)

print('ASK5 LastOpen')
L=LastOpenFixture(); L.run('LastOpen'); lt=L.trace
def L_at(n, upto_fixture=None):
    f=LastOpenFixture(); 
    def submit(reqs):
        if f.batch==n: raise StopIteration
        return f.submit(reqs)
    try: race.exercise(RUN, __import__('rholang.evidence',fromlist=['x']).KEYS, 'LastOpen', submit)
    except StopIteration: pass
    return f
def rd(f,dep='peek',role='agent'):
    r=cmd(f,role,['LastOpen'],dep); return r
f=L_at(37); r=rd(f); print(' after batch 37 record:', sh(last_open.recover(r,'peek',RUN)[1:]) )
# later ledger write through the controller, then compare stale verdict with current prediction
f=L_at(33); n=f.state[0][4][1]
cmd(f,'helper',['Answer',n,['Wants','Open']],'act'); cmd(f,'helper',['Result',n,'Open',['Ids',['B']]],'res')
cmd(f,'agent',['Event','e'],'h'); k=cmd(f,'agent',['Step'],'s')['effect'][1]
cmd(f,'helper',['Answer',k,['Wants','ledger']],'a2'); cmd(f,'helper',['Result',k,'ledger',['Row','A','Delivered','Now']],'r2')
rec=last_open.recover(rd(f),'peek',RUN)
print(' after ledger write: saved prediction',rec[4],'answer',rec[5],rec[6],'| prediction from current Past:',learn_worker.predict(f.state[0][3][1],race.OPEN,'Open'))
print('  fields a replacement gets:', sh(rec[:4]), ' current counter in the read:', False)
# displacement by the next Open Act; Result never arrives
k2=cmd(f,'agent',['Step'],'s2')['effect'][1]; r_model=rd(f)
print(' during model wait after ledger write: read',r_model['kind'])
cmd(f,'helper',['Answer',k2,['Wants','Open']],'act2'); r_wait=rd(f)
fresh=L_at(31); r_never=rd(fresh); r_role=rd(L_at(37),role='helper')
print(' after next Open Act (Result outstanding): read',r_wait['kind'],'| equals never-used read:',r_wait==r_never,'| equals wrong-role read:',r_wait==r_role, '| recover ->', last_open.recover(r_wait,'peek',RUN))
print('  refused/duplicate/wrong Results keep it Ignored:', [cmd(f,x,['Result',y,'Open',['Ids',['B']]],'z')['kind'] for x,y in (('agent',k2),('helper',k))], rd(f)['kind'])
# intervening non-Open tool outstanding: old pair still returned
f=L_at(37); 
st=f.state[0]; print(' state at 37:', st[1], st[4])
n3=st[4][1]; cmd(f,'helper',['Answer',n3,['Wants','count']],'ac'); r=rd(f)
print(' count tool outstanding (',f.state[0][4],'): read',r['kind'], sh(r['details'][1:4]))
cmd(f,'helper',['Result',n3,'count',['Count','9']],'rc'); print(' after count Note: read',rd(f)['kind'],' head of Past:',f.state[0][3][1][1])
