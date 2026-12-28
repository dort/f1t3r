import json
from copy import deepcopy
from unittest.mock import patch
from rholang.test_at_use import UseFixture
from rholang.test_prompt import PromptFixture, TRY, INSTALL
from rholang.test_instance import CUSTOM
from rholang.test_trial_check import row, receipt
from rholang.test_activation_race import RUN
from rholang import learn_probe, learn_worker, recover_probe, mm2, activation_race as race, instance_worker, instance
def sh(x): return json.dumps(x).replace('0'*120,'..')[:230]
print('ASK6 AtUse')
class Other(learn_probe.Ledger):
    def update(self, key, status, due):
        if (key, status) == ("A", "Delivered"):
            super().update("B", "Waiting", "Now"); status = "Superseded"
        return super().update(key, status, due)
class Third(learn_probe.Ledger):   # reviewer's variant: A delivered and B activated but still due later
    def update(self, key, status, due):
        if (key, status) == ("A", "Delivered"): super().update("B", "Active", "Later")
        return super().update(key, status, due)
res=[]
for cls in (learn_probe.Ledger, Other, Third):
    led=cls(); f=UseFixture()
    with patch.object(learn_probe,'Ledger',return_value=led): r=f.run('AtUse')
    res.append((f.trace,f.journal,r,led))
print(' traces/journals/summaries identical across 3 services:', all(x[:3]==res[0][:3] for x in res))
for name,x in zip(('A delivered','A superseded,B now','A delivered,B active later'),res):
    print('  service[%s]: Open=%s Attention=%s' % (name, x[3].answer('Open'), x[3].answer('Attention')))
t=res[0][0]; ins=receipt(t,54); hist=ins['state'][0][3][1]
print(' Inspect 54 kind',ins['kind'],' active rule:',sh(ins['state'][1][0][:2]+ins['state'][1][0][3:]),' progress:',ins['state'][2])
print(' ledger rows known to controller:', dict(learn_worker.latest_rows(hist)))
print(' newest Past entries:', sh([hist[1], hist[2][1], hist[2][2][1]]))
print(' Open predicted from Past alone:', learn_worker.predict(hist, race.OPEN,'Open'))
act=recover_probe.disposable(ins); print(' fresh worker action:', act[:3]); child=mm2.compile_program(act[3])[len(race.OPEN):]
print(' its Attention draft predicts from Past:', learn_worker.predict(hist, race.OPEN+child,'Attention'))

print('ASK7 Prompt')
f=PromptFixture(CUSTOM)
def R(): 
    reply,read=f.issue('agent',['ReadPrompt']); return instance_worker.recover_prompt(reply,read,RUN,INSTALL)
def tag(x): return x[0] if x[0]=='NoQuestion' else x[:2]
print(' rest:',tag(R()))
f.issue('agent',['Event','Open']); print(' after Hear (Think):',tag(R()))
ask,step=f.issue('agent',['Step']); num=ask['effect'][1]; w=R()
print(' model wait:',w[:2],' recovered offer == original Ask effect:', ['AskModel',w[2],w[3]]==ask['effect'])
for role,sig in (('agent',['Step']),('helper',['Answer',['Zero'],['Rests']]),('agent',['Inspect']),('owner',TRY),('agent',['Event','late']),('helper',['Result',num,'Open',['Ids',[]]])):
    k=f.issue(role,sig)[0]['kind']; w2=R(); print('   %s %s -> %s ; question unchanged: %s'%(role,sig[0],k,w2==w))
act,_=f.issue('helper',['Answer',num,['Wants','Open']]); print(' Act:',act['kind'],act['effect'])
tool=R(); print(' tool wait:',tag(tool),' state slot:',f.state[0][4])
ins,_=f.issue('agent',['Inspect']); print(' Inspect during tool wait:',ins['kind'],' carries state:', 'state' in ins, ' RunTool recoverable from state slot:', ['RunTool',*ins['state'][0][4][1:]]==act['effect'])
f.issue('helper',['Result',num,'Open',['Ids',['A']]]); note=R()
print(' after Note:',tag(note),' tool-wait read == after-Note read:', tool==note)
ask2,step2=f.issue('agent',['Step']); w3=R(); print(' next model wait: new step id:', w3[1]!=w[1], ' history has Did Open:', w3[3][2][2][1][:2])
f.issue('helper',['Answer',ask2['effect'][1],['Rests']]); rest=R(); print(' at Rest:',tag(rest),' == tool-wait read:', rest==tool)
# replacement misreading: lost Answer vs outstanding
g=PromptFixture(CUSTOM); g.issue('agent',['Event','x']); a,s=g.issue('agent',['Step']); n=a['effect'][1]
before=g.issue('agent',['ReadPrompt'])[0]['details'][3]; 
print(' Waiting record names Step id only; provider delivery/Start evidence in read:', before[:2], len(before))
