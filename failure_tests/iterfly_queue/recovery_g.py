import json
from rholang.test_prompt import PromptFixture, TRY, INSTALL
from rholang.test_instance import CUSTOM
from rholang.test_activation_race import RUN
from rholang import instance_worker
f=PromptFixture(CUSTOM)
def raw(): return f.issue('agent',['ReadPrompt'])
def R():
    reply,read=raw(); return instance_worker.recover_prompt(reply,read,RUN,INSTALL)
def tag(x): return x[0] if x[0]=='NoQuestion' else x[:2]
_,writer=f.issue('owner',TRY); rollback=['ChangePrompt',writer,'Rollback']
print(' rest:',tag(R()))
f.issue('agent',['Event','Open']); think=R(); print(' after Hear (Think):',tag(think))
ask,step=f.issue('agent',['Step']); num=ask['effect'][1]; w=R()
print(' model wait:',w[:2],'step id is the Ask deploy:',w[1]==step,' recovered offer == original Ask effect:', ['AskModel',w[2],w[3]]==ask['effect'], ' prompt rev:',w[3][2][1][1])
for role,sig in (('agent',['Step']),('helper',['Answer',['Next',num],['Rests']]),('agent',['Inspect']),('owner',rollback),('agent',['Event','late']),('helper',['Result',num,'Open',['Ids',[]]]),('runner',['Trials'])):
    k=f.issue(role,sig)[0]['kind']; w2=R(); print('   %s %s -> %s ; question unchanged: %s'%(role,sig[0],k,w2==w))
act,adep=f.issue('helper',['Answer',num,['Wants','Open']]); print(' Act:',act['kind'],act['effect'])
tool=R(); print(' tool wait read:',tag(tool),' live slot:',f.state[0][4])
ins,_=f.issue('agent',['Inspect']); print(' Inspect during tool wait:',ins['kind'],' carries state:', 'state' in ins, ' RunTool offer rebuildable from state:', ['RunTool',*ins['state'][0][4][1:]]==act['effect'], ' Act deploy id in state:', adep in json.dumps(ins))
print(' rollback during tool wait:', f.issue('owner',rollback)[0]['kind'])
f.issue('helper',['Result',num,'Open',['Ids',['A']]]); note=R()
print(' after Note:',tag(note),'; tool-wait read == Think-before-Step read == after-Note read:', tool==note==think)
ask2,step2=f.issue('agent',['Step']); w3=R(); print(' next model wait: new step id:', w3[1]!=w[1], ' pinned prompt rev:', w3[3][2][1][1], ' newest history entry:', w3[3][2][2][1])
f.issue('helper',['Answer',ask2['effect'][1],['Rests']]); rest=R(); print(' at Rest:',tag(rest),' == tool-wait read:', rest==tool)
print(' rollback at Rest:', f.issue('owner',rollback)[0]['kind'], tag(R()), R()[2][1])
