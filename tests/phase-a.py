import sys,json;import os;sys.path.insert(0,os.path.dirname(__file__))
from common import *
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def db(pg,js):
    return pg.evaluate("(async()=>{"+js+"})()")
with sync_playwright() as p:
    b,pg,logs=launch(p)
    login(pg)
    pg.evaluate("window._T=[];var o=showToast;showToast=function(m,t){_T.push(m||'');o(m,t);};")
    # ---------- T1 new consultant, confirmed save ----------
    pg.evaluate("openUserModal();EU.name='ZZTEST Consultant';EU.role='consultant';saveUser();")
    busy=pg.evaluate("document.querySelector('#m-foot .btn-p').textContent")
    pg.wait_for_function("users.some(u=>u.name==='ZZTEST Consultant')",timeout=20000)
    tuid=pg.evaluate("users.find(u=>u.name==='ZZTEST Consultant').id")
    row=db(pg,"var r=await sb.from('users').select('id,name').eq('id',%d);return r.data;"%tuid)
    check('T1 consultant saved to DB with real id',row and row[0]['name']=='ZZTEST Consultant',tuid)
    check('T1 button showed Saving while waiting',busy=='Saving...',busy)
    check('T1 login picker updated',pg.evaluate("[...document.getElementById('l-sel').options].some(o=>o.value==String(%d))"%tuid))
    check('T1 shows in assign dropdown source',pg.evaluate("users.filter(u=>u.role==='consultant').some(u=>u.id===%d)"%tuid))

    # ---------- T2 failed save rolls back ----------
    pg.route('**/rest/v1/users*',lambda rt: rt.fulfill(status=500,content_type='application/json',body='{"message":"forced test failure"}') if rt.request.method in('POST','PATCH') else rt.continue_())
    n0=pg.evaluate("users.length")
    pg.evaluate("openUserModal();EU.name='ZZTEST Fail';saveUser();")
    pg.wait_for_timeout(2500)
    check('T2 failed new user not added locally',pg.evaluate("users.length")==n0 and not pg.evaluate("users.some(u=>u.name==='ZZTEST Fail')"))
    t=toast(pg);check('T2 error toast shown',"failed" in t.lower(),t)
    check('T2 modal stays open so nothing typed is lost',pg.evaluate("document.getElementById('mo').style.display")=='flex')
    pg.evaluate("openUserModal(%d);EU.name='ZZTEST Renamed';saveUser();"%tuid)
    pg.wait_for_timeout(2500)
    check('T2 failed edit leaves old name',pg.evaluate("users.find(u=>u.id===%d).name"%tuid)=='ZZTEST Consultant')
    pg.unroute('**/rest/v1/users*')
    pg.evaluate("closeModal()")

    # ---------- T3 candidate create, assign to test consultant ----------
    pg.evaluate("openNewCand();EC.name='ZZTEST Candidate';EC.consultantId=%d;EC.phone='0400000999';saveCand();"%tuid)
    pg.wait_for_function("candidates.some(c=>c.name==='ZZTEST Candidate'&&_dbCandIds.has(c.id))",timeout=30000)
    pg.wait_for_timeout(1500)
    cid=pg.evaluate("candidates.find(c=>c.name==='ZZTEST Candidate').id")
    row=db(pg,"var r=await sb.from('candidates').select('id,consultant_id').eq('id',%d);return r.data;"%cid)
    check('T3 candidate saved, linked to test consultant',row and row[0]['consultant_id']==tuid,row)
    pg.wait_for_timeout(3000)
    t=pg.evaluate("_T.join(' | ')");check('T3 saved toast after confirm',"ZZTEST Candidate saved" in t,t[-80:])

    # ---------- T4 candidate edit fails, rolls back ----------
    pg.route('**/rest/v1/candidates*',lambda rt: rt.fulfill(status=500,content_type='application/json',body='{"message":"forced test failure"}') if rt.request.method=='PATCH' else rt.continue_())
    pg.evaluate("openCandPage(%d)"%cid);pg.wait_for_timeout(800)
    pg.evaluate("startCpEdit('details');cpEditData.notes='SHOULD NOT STICK';saveCpSection('details');")
    pg.wait_for_timeout(2500)
    check('T4 failed candidate edit rolled back',pg.evaluate("candidates.find(c=>c.id===%d).notes"%cid)!='SHOULD NOT STICK')
    t=toast(pg);check('T4 error toast shown',"failed" in t.lower(),t)
    pg.unroute('**/rest/v1/candidates*');pg.evaluate("cancelCpEdit()")

    # ---------- T5 delete consultant with linked candidate forces reassign ----------
    pg.evaluate("nav('team')");pg.wait_for_timeout(500)
    pg.evaluate("openUserModal(%d);delUser();"%tuid)
    title=pg.evaluate("document.getElementById('confirm-title').textContent")
    hasSel=pg.evaluate("!!document.getElementById('reassign-to')")
    check('T5 reassign step shown instead of plain delete','Reassign' in title and hasSel,title)
    pg.evaluate("document.getElementById('reassign-to').value='4';confirmYes();")
    pg.wait_for_function("!users.some(u=>u.id===%d)"%tuid,timeout=20000)
    row=db(pg,"var a=await sb.from('users').select('id').eq('id',%d);var c=await sb.from('candidates').select('consultant_id').eq('id',%d);return [a.data,c.data];"%(tuid,cid))
    check('T5 user really gone from DB',row[0]==[],row)
    check('T5 candidate moved to Priya in DB',row[1][0]['consultant_id']==4,row)
    check('T5 candidate moved locally',pg.evaluate("candidates.find(c=>c.id===%d).consultantId"%cid)==4)
    check('T5 activity logged',pg.evaluate("candidates.find(c=>c.id===%d).activity.some(a=>/Reassigned from ZZTEST/.test(a.content))"%cid))
    check('T5 cannot delete own login',pg.evaluate("openUserModal(CU.id);delUser();document.getElementById('confirm-ov').style.display")!='flex')
    pg.evaluate("closeModal()")

    # ---------- T6 facility with a job, move then delete ----------
    pg.evaluate("openFacModal();EF.name='ZZTEST Facility';EF.state='QLD';saveFac();")
    pg.wait_for_function("facilities.some(f=>f.name==='ZZTEST Facility'&&typeof f.id==='number'&&f.id<1e9)",timeout=20000)
    fid=pg.evaluate("facilities.find(f=>f.name==='ZZTEST Facility').id")
    check('T6 facility saved with real id',db(pg,"var r=await sb.from('facilities').select('id').eq('id',%d);return r.data.length;"%fid)==1,fid)
    rid=db(pg,"var r=await sb.from('roles').insert({facility_id:%d,ward:'ZZTEST Ward',nurse_type:'RN',status:'Open',positions_available:1}).select('id').single();if(r.error)return 'ERR '+r.error.message;roles.push(mapRole(r.data.id?Object.assign({facility_id:%d,ward:'ZZTEST Ward',nurse_type:'RN',status:'Open'},r.data):r.data));_dbRoleIds.add(r.data.id);return r.data.id;"%(fid,fid))
    other=pg.evaluate("facilities.find(f=>f.id!==%d&&f.state==='QLD').id"%fid)
    pg.evaluate("openFacModal(%d);delFac();"%fid)
    title=pg.evaluate("document.getElementById('confirm-title').textContent")
    check('T6 move step shown for facility with a job','Move records' in title and pg.evaluate("!!document.getElementById('refac-to')"),title)
    pg.evaluate("document.getElementById('refac-to').value='%s';confirmYes();"%other)
    pg.wait_for_function("!facilities.some(f=>f.id===%d)"%fid,timeout=20000)
    row=db(pg,"var a=await sb.from('facilities').select('id').eq('id',%d);var r=await sb.from('roles').select('facility_id').eq('id',%d);return [a.data,r.data];"%(fid,rid))
    check('T6 facility really gone from DB',row[0]==[],row)
    check('T6 job moved, not orphaned',row[1] and row[1][0]['facility_id']==other,row)

    # ---------- T7 job delete confirmed ----------
    pg.evaluate("ER=roles.find(r=>r.id===%d);delRole();confirmYes();"%rid)
    pg.wait_for_function("!roles.some(r=>r.id===%d)"%rid,timeout=20000)
    check('T7 job really gone from DB',db(pg,"var r=await sb.from('roles').select('id').eq('id',%d);return r.data.length;"%rid)==0)

    # ---------- T8 candidate delete fails, stays; then succeeds ----------
    pg.route('**/rest/v1/candidates*',lambda rt: rt.fulfill(status=500,content_type='application/json',body='{"message":"forced test failure"}') if rt.request.method=='DELETE' else rt.continue_())
    pg.evaluate("EC=JSON.parse(JSON.stringify(candidates.find(c=>c.id===%d)));ECid=EC.id;openCandModal();delCand();confirmYes();"%cid)
    pg.wait_for_timeout(2500)
    check('T8 failed delete keeps candidate',pg.evaluate("candidates.some(c=>c.id===%d)"%cid))
    pg.unroute('**/rest/v1/candidates*')
    pg.evaluate("delCand();confirmYes();")
    pg.wait_for_function("!candidates.some(c=>c.id===%d)"%cid,timeout=20000)
    check('T8 candidate really gone from DB',db(pg,"var r=await sb.from('candidates').select('id').eq('id',%d);return r.data.length;"%cid)==0)

    errs=[l for l in logs if 'PAGEERROR' in l]
    check('No JS page errors',not errs,errs[:3])
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    b.close()
