# Phase B: two people logged in at once. Changes made by A (or straight in
# the database) must show up for B without a reload.
import sys,os;sys.path.insert(0,os.path.dirname(__file__))
from common import *
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=15000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
with sync_playwright() as p:
    bA,A,logA=launch(p);bB,B,logB=launch(p)
    login(A);login(B,'consultant')
    waitfor(B,"rippleLive===true",20000);B.wait_for_timeout(5000)
    check('B realtime connected',B.evaluate("rippleLive"))
    # new candidate by A appears for B
    A.evaluate("openNewCand();EC.name='ZZTEST Live Cand';EC.consultantId=4;saveCand();")
    ok=waitfor(B,"candidates.some(c=>c.name==='ZZTEST Live Cand')")
    check('New candidate appears live for B',ok)
    cid=A.evaluate("candidates.find(c=>c.name==='ZZTEST Live Cand').id")
    # edit by A
    A.evaluate("openCandPage(%d);startCpEdit('details');cpEditData.notes='live note';saveCpSection('details');"%cid)
    check('Candidate edit appears live for B',waitfor(B,"(candidates.find(c=>c.id===%d)||{}).notes==='live note'"%cid))
    # child table: contract inserted straight in DB, once A's own save has finished
    waitfor(A,"!Object.keys(_syncingCands).length",30000)
    A.evaluate("(async()=>{await sb.from('contracts').insert({candidate_id:%d,facility_id:2,facility:'x',ward:'ZZTEST',status:'Draft',rate_type:'Hourly'});})()"%cid)
    check('New contract appears live for B',waitfor(B,"(candidates.find(c=>c.id===%d)||{contracts:[]}).contracts.some(k=>k.ward==='ZZTEST')"%cid))
    # hot toggle
    A.evaluate("toggleHot(%d)"%cid)
    check('Hot List change live for B',waitfor(B,"(candidates.find(c=>c.id===%d)||{}).hot===true"%cid))
    # new user appears in B's dropdown source
    A.evaluate("openUserModal();EU.name='ZZTEST Live User';EU.role='consultant';saveUser();")
    check('New consultant appears live for B',waitfor(B,"users.some(u=>u.name==='ZZTEST Live User')"))
    check('...and in B login picker',waitfor(B,"[...document.getElementById('l-sel').options].some(o=>/ZZTEST Live User/.test(o.textContent))",5000))
    tuid=A.evaluate("users.find(u=>u.name==='ZZTEST Live User').id")
    # new facility
    A.evaluate("openFacModal();EF.name='ZZTEST Live Fac';EF.state='QLD';saveFac();")
    check('New facility appears live for B',waitfor(B,"facilities.some(f=>f.name==='ZZTEST Live Fac')"))
    fid=A.evaluate("(facilities.find(f=>f.name==='ZZTEST Live Fac')||{}).id")
    # typing guard: B typing on page should not be wiped
    B.evaluate("nav('candidates')");B.wait_for_timeout(500)
    has=B.evaluate("(()=>{var i=document.querySelector('#main input, .main input, input[type=text]');if(!i)return false;i.focus();i.value='typing...';return true;})()")
    A.evaluate("(async()=>{await sb.from('candidates').update({notes:'while typing'}).eq('id',%d);})()"%cid)
    B.wait_for_timeout(3000)
    if has: check('Typing not wiped by live update',B.evaluate("document.activeElement&&document.activeElement.value==='typing...'"))
    check('Data still updated behind the scenes',B.evaluate("(candidates.find(c=>c.id===%d)||{}).notes==='while typing'"%cid))
    # deletes
    # a candidate with a live contract cannot be deleted (action map row 4), so finish the test contract first
    A.evaluate("(async()=>{await sb.from('contracts').update({status:'Cancelled'}).eq('candidate_id',%d);(candidates.find(c=>c.id===%d).contracts||[]).forEach(k=>k.status='Cancelled');})()"%(cid,cid)); A.wait_for_timeout(1500)
    A.evaluate("EC=JSON.parse(JSON.stringify(candidates.find(c=>c.id===%d)));ECid=EC.id;openCandModal();delCand();confirmYes();"%cid)
    check('Candidate delete live for B',waitfor(B,"!candidates.some(c=>c.id===%d)"%cid))
    A.evaluate("openUserModal(%d);delUser();confirmYes();"%tuid)
    check('Consultant removal live for B',waitfor(B,"!users.some(u=>u.id===%d)"%tuid))
    A.evaluate("openFacModal(%d);delFac();confirmYes();"%fid)
    check('Facility delete live for B',waitfor(B,"!facilities.some(f=>f.id===%d)"%fid))
    errs=[l for l in logA+logB if 'PAGEERROR' in l or '[Ripple]' in l]
    check('No JS or ripple errors',not errs,errs[:3])
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    bA.close();bB.close()
