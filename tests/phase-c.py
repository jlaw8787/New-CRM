# Phase C: ripple actions. A (ops) adds candidates and a job, B (Priya,
# consultant) should be flagged live and see it on Alerts.
import sys,os;sys.path.insert(0,os.path.dirname(__file__))
from common import *
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=15000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
def db(pg,js):return pg.evaluate("(async()=>{"+js+"})()")
with sync_playwright() as p:
    bA,A,lA=launch(p);bB,B,lB=launch(p)
    login(A);login(B,'consultant')
    PRI=B.evaluate("CU.id")
    waitfor(B,"rippleLive===true",20000);B.wait_for_timeout(5000)
    A.evaluate("(()=>{window._T=[];var o=showToast;showToast=function(m,t){_T.push(m||'');o(m,t);};})()")
    # ---- new RN candidate in QLD, assigned to Priya
    A.evaluate("openNewCand();EC.name='ZZTEST RN Qld';EC.nurseType='RN';EC.state='QLD';EC.consultantId=%d;EC.ahpraExpiry='2027-06-30';saveCand();"%PRI)
    waitfor(A,"candidates.some(c=>c.name==='ZZTEST RN Qld'&&_dbCandIds.has(c.id))",30000);A.wait_for_timeout(3000)
    c1=A.evaluate("candidates.find(c=>c.name==='ZZTEST RN Qld').id")
    items=db(A,"var r=await sb.from('compliance_items').select('item_key,expiry').eq('candidate_id',%d);return r.data;"%c1)
    keys=[i['item_key'] for i in items]
    check('Checklist built in DB for new candidate',len(keys)>=13 and 'als' in keys and 'ahpra' in keys,len(keys))
    check('AHPRA expiry carried onto checklist',any(i['item_key']=='ahpra' and i['expiry']=='2027-06-30' for i in items))
    check('Save toast mentions checklist',any('checklist ready' in t for t in A.evaluate('_T')),A.evaluate('_T')[-1:])
    check('Priya flagged live: candidate assigned',waitfor(B,"myNotifs.some(n=>n.type==='assigned'&&n.candidate_id===%d)"%c1))
    # ---- EN candidate: BLS not ALS
    A.evaluate("openNewCand();EC.name='ZZTEST EN Tas';EC.nurseType='EN';EC.classification='EN';EC.state='TAS';EC.consultantId=%d;saveCand();"%PRI)
    waitfor(A,"candidates.some(c=>c.name==='ZZTEST EN Tas'&&_dbCandIds.has(c.id))",30000);A.wait_for_timeout(3000)
    c2=A.evaluate("candidates.find(c=>c.name==='ZZTEST EN Tas').id")
    k2=[i['item_key'] for i in db(A,"var r=await sb.from('compliance_items').select('item_key').eq('candidate_id',%d);return r.data;"%c2)]
    check('EN gets BLS instead of ALS','bls' in k2 and 'als' not in k2)
    check('TAS candidate gets TAS state items','antt' in k2 and 'ppe' in k2,len(k2))
    # ---- new job RN at a QLD facility
    fid=A.evaluate("facilities.find(f=>f.state==='QLD').id")
    B.evaluate("nav('stateguide')");B.wait_for_timeout(1500)
    B.evaluate("window._fr=document.getElementById('sg-frame')")
    before=B.evaluate("document.getElementById('sg-strip')&&document.getElementById('sg-strip').textContent")
    check('State Guide shows open jobs strip',before and 'QLD' in before,before)
    A.evaluate("openRoleModal();ER.facilityId=%d;ER.ward='ZZTEST Ward';ER.nurseType='RN';saveRole();"%fid)
    waitfor(A,"roles.some(r=>r.ward==='ZZTEST Ward'&&_dbRoleIds.has(r.id))",20000);A.wait_for_timeout(3000)
    rid=A.evaluate("roles.find(r=>r.ward==='ZZTEST Ward').id")
    t=[x for x in A.evaluate('_T') if 'Job saved' in x]
    check('Job save toast reports matches and flags',t and 'matched' in t[-1],t[-1:])
    check('Priya flagged live: job match',waitfor(B,"myNotifs.some(n=>n.type==='job_match'&&n.role_id===%d&&(n.candidate_ids||[]).includes(%d))"%(rid,c1)))
    acts=db(A,"var r=await sb.from('activity').select('content,entity_type').or('candidate_id.eq.%d,and(entity_type.eq.facility,entity_id.eq.%d)').order('ts',{ascending:false}).limit(20);return r.data;"%(c1,fid))
    check('Match logged on candidate activity',any('Matched to new job' in a['content'] and 'ZZTEST Ward' in a['content'] for a in acts))
    check('Job logged on facility activity',any(a['entity_type']=='facility' and 'ZZTEST Ward' in a['content'] for a in acts))
    check('EN Tas candidate not matched to RN Qld job',not db(A,"var r=await sb.from('notifications').select('candidate_ids').eq('role_id',%d);return (r.data||[]).some(n=>(n.candidate_ids||[]).includes(%d));"%(rid,c2)))
    after=B.evaluate("document.getElementById('sg-strip').textContent")
    check('State Guide counts updated live',after!=before,after)
    check('State Guide not reloaded by live update',B.evaluate("window._fr===document.getElementById('sg-frame')"))
    check('Job Board shows new job for B',waitfor(B,"roles.some(r=>r.id===%d)"%rid))
    # ---- Alerts page for Priya
    B.evaluate("nav('alerts')");B.wait_for_timeout(800)
    check('Alerts page shows Flagged for you',B.evaluate("document.getElementById('page').textContent.includes('Flagged for you')"))
    check('Alerts badge counts flags',B.evaluate("+document.getElementById('nb-al').textContent")>=2)
    nid=B.evaluate("myNotifs.find(n=>n.role_id===%d).id"%rid)
    B.evaluate("dismissNotif(%d)"%nid);B.wait_for_timeout(2500)
    check('Done marks flag read in DB',db(B,"var r=await sb.from('notifications').select('read_at').eq('id',%d);return !!r.data[0].read_at;"%nid))
    # ---- new candidate matching an existing open job
    A.evaluate("openNewCand();EC.name='ZZTEST RN Qld 2';EC.nurseType='RN';EC.state='QLD';EC.consultantId=%d;saveCand();"%PRI)
    check('Second new candidate flagged as matching open jobs',waitfor(B,"myNotifs.some(n=>n.type==='candidate_match'&&/ZZTEST RN Qld 2/.test(n.title))",30000))
    # ---- new consultant reaches dropdowns and Team page
    A.evaluate("openUserModal();EU.name='ZZTEST New Cons';EU.role='consultant';saveUser();")
    check('New consultant live for B',waitfor(B,"users.some(u=>u.name==='ZZTEST New Cons')"))
    B.evaluate("nav('team')");B.wait_for_timeout(800)
    check('New consultant on Team page',B.evaluate("document.getElementById('page').textContent.includes('ZZTEST New Cons')"))
    errs=[l for l in lA+lB if 'PAGEERROR' in l or '[Ripple]' in l or '[Notif]' in l]
    check('No JS or ripple errors',not errs,errs[:3])
    # ---- cleanup
    db(A,"""await sb.from('roles').delete().eq('ward','ZZTEST Ward');
      await sb.from('activity').delete().like('content','%ZZTEST%');
      await sb.from('candidates').delete().like('name','ZZTEST%');
      await sb.from('users').delete().like('name','ZZTEST%');""")
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    bA.close();bB.close()
