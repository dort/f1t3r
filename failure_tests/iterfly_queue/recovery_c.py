"""Ask 3. (1) host/replay reaction to an Unverified receipt; (2) hand transliteration of trial_check.rho collect/recordTrial."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from rholang.test_trial_check import CheckedFixture, row, receipt, replace_details
from rholang.test_activation_race import RUN
from rholang import trial_worker, activation_replay
f=CheckedFixture(); res=f.run('TrialCheck'); t=f.trace
T=row(t,37)['deploy']
# (1) Keep at 40 (queue 2) answered Unverified instead of Stored
alt=deepcopy(t)
for v in row(alt,40,2)['views'].values():
    v['receipts'][0].update(kind='Ignored', details=[T,'Keep',row(t,40,2)['deploy'],['Unverified',T],[]])
try: f.replay(res,alt); print('replay accepted')
except ValueError as e: print('replay of history with Unverified at 40:', e)
alt2=[r for r in alt if r['batch']<=40]; f2=deepcopy(f); f2.journal=[r for r in f.journal if r['batch']<=40]; f2.trace=alt2
with TemporaryDirectory() as tmp:
    f2.save(Path(tmp),alt2,scenario='TrialCheck',refused='stopped')
    try: print('diagnose:', {k:v for k,v in activation_replay.diagnose(Path(tmp)).items() if k in('status','last_complete_batch','queues')})
    except ValueError as e: print('diagnose raised:', e)

# (2) transliteration (reviewer's model, not the author's code)
class Book:
    def __init__(s, snap, ticket): s.rec=[snap,{}]; s.ticket=ticket
def slot_check(rec,ticket,mode):
    if rec==[]: return ['Closed']
    ref=rec[0][2][0]
    if ticket!=ref: return ['Other',ref]
    if mode in rec[1]: return ['Duplicate',ref,rec[1][mode][0]]
    return ['Matched',ref]
def peek(book,ticket,mode):            # collect: for (@start <<- book)
    start=deepcopy(book.rec); v=slot_check(start,ticket,mode)
    return (start,v)
def finish(book,start,ticket,mode,ident,result):   # for(@result<-computed){for(@current<-book){recordTrial}}
    cur=book.rec; v=slot_check(cur,ticket,mode)
    if v==['Matched',ticket]:
        if cur[0]==start[0] and result!=[]:
            cur[1][mode]=[ident,result]; return ('Complete' if len(cur[1])==3 else 'Stored',[ticket,mode,ident,v,result])
        return ('Ignored',[ticket,mode,ident,['Unverified',ticket],[]])
    return ('Ignored',[ticket,mode,ident,v,[]])
def read(book): return dict(run=RUN,kind='Trials',effect=['Quiet'],details=['rd',deepcopy(book.rec)])
snap=receipt(t,37)['state']; GOOD=receipt(t,43,1)['details'][4]
def W(book): return trial_worker.next_trial(read(book),'rd',RUN,T)[2:]
print('-- Unverified (empty result), then replacement')
b=Book(deepcopy(snap),T); b.rec[1]={m:['w'+m,GOOD] for m in('Keep','Augment')}
before=read(b); s,_=peek(b,T,'Replace'); print(' first writer:',finish(b,s,T,'Replace','w1',[])[1][3:]); print(' read identical before/after:',before==read(b),' worker says',W(b))
for i in range(3):
    s,_=peek(b,T,'Replace'); print(' replacement retry',i,'(same deterministic copy):',finish(b,s,T,'Replace','r%d'%i,[])[1][3][0],'-> worker says',W(b))
print('-- Silence (computation never answers), then replacement')
b=Book(deepcopy(snap),T); b.rec[1]={m:['w'+m,GOOD] for m in('Keep','Augment')}
s1,v1=peek(b,T,'Replace'); print(' silent writer peeked',v1[0],'; book taken?',False,'; worker says',W(b))
s2,_=peek(b,T,'Replace'); print(' replacement:',finish(b,s2,T,'Replace','r0',GOOD)[0],'; worker says',trial_worker.next_trial(read(b),'rd',RUN,T)[0])
print(' silent writer answers late:',finish(b,s1,T,'Replace','w1',GOOD)[1][3][:1], 'names', finish(b,s1,T,'Replace','w1',GOOD)[1][3][2])
print('-- Silent writer, review closed (Hear) before it answers')
b=Book(deepcopy(snap),T); s1,_=peek(b,T,'Keep'); b.rec=[]; print(' late answer:',finish(b,s1,T,'Keep','w1',GOOD)[1][3],' book restored:',b.rec)
print('-- Unverified cause is not distinguishable in the receipt')
b=Book(deepcopy(snap),T); s1,_=peek(b,T,'Keep'); b.rec[0]=deepcopy(snap); b.rec[0][0]=['changed facts']; x=finish(b,s1,T,'Keep','w1',GOOD)
b=Book(deepcopy(snap),T); s1,_=peek(b,T,'Keep'); y=finish(b,s1,T,'Keep','w1',[])
print(' changed snapshot receipt == failed computation receipt:', x==y, x[1][3])
