# Phase D: profile save writes only what changed. A edits a profile section
# while B adds a contract, a compliance item and changes a field directly.
# A's save must keep B's work and still save A's own changes.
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
    waitfor(A,"rippleLive===true",20000)
    db(A,"await sb.from('candidates').delete().like('name','ZZTEST%');");A.wait_for_timeout(2500)
    fid=A.evaluate("facilities[0].id");fname=A.evaluate("facilities[0].name")
    # ---- build a candidate with one contract, one flight (status set) and a compliance item
    cid=db(A,"""var c={id:-Date.now(),name:'ZZTEST Concurrent',classification:'RN',nurseType:'RN',clinicalSkills:[],phase:'New Lead',priority:'med',
      consultantId:CU.id,adminId:null,hot:false,phone:'0400 000 001',email:'',state:'QLD',regions:[],travelLocations:[],tags:[],notes:'start',
      activity:[],compliance:{items:{ahpra:{status:'Verified',itemLabel:'AHPRA',category:'Registration',expiry:'2027-01-01'}}},submissions:[],
      travel:{flights:[{airline:'Qantas',flightNo:'QF1',from:'Brisbane',to:'Darwin',departDate:'2027-01-10',status:'Booked',approvalStatus:'Approved'}],accommodation:[],carHire:[],expenses:[]},
      contracts:[{facilityId:%d,facility:%r,ward:'ZZTEST Ward A',status:'Signed',startDate:'2027-01-11',endDate:'2027-04-11',rateType:'Casual',nextPlan:'Extend'}]};
      candidates.push(c);await syncCandidateToDb(c);return c.id;"""%(fid,fname))
    check("Test candidate saved",cid and cid>0,cid)
    k1=A.evaluate("candidates.find(c=>c.id===%d).contracts[0].id"%cid)
    f1=A.evaluate("candidates.find(c=>c.id===%d).travel.flights[0].id"%cid)
    check('Snapshot recorded after save',A.evaluate("!!candidates.find(c=>c.id===%d)._seen"%cid))
    # ---- A opens the profile section for editing (stale copy from here on)
    A.evaluate("openCandPage(%d)"%cid);A.wait_for_timeout(800)
    A.evaluate("startCpEdit('contact')")
    # ---- B works on the same candidate at the same moment
    k2=db(B,"var r=await sb.from('contracts').insert({candidate_id:%d,facility_id:%d,facility:%r,ward:'ZZTEST Ward B',status:'Draft',rate_type:'Casual'}).select('id').single();return r.data.id;"%(cid,fid,fname))
    db(B,"await sb.from('compliance_items').insert({candidate_id:%d,item_key:'zztest_b',item_label:'ZZTEST B item',status:'Received',checked:true});"%cid)
    db(B,"await sb.from('candidates').update({notes:'changed by B'}).eq('id',%d);"%cid)
    db(B,"await sb.from('flights').update({notes:'B flight note'}).eq('id',%d);"%f1)
    A.wait_for_timeout(500)
    # ---- A saves only the phone change
    A.evaluate("cpEditData.phone='0400 999 999';saveCpSection('contact')")
    waitfor(A,"cpEditing===null",15000);A.wait_for_timeout(1500)
    cons=db(A,"var r=await sb.from('contracts').select('id,ward,next_plan').eq('candidate_id',%d);return r.data;"%cid)
    ids=[x['id'] for x in cons]
    check('Concurrent contract survives profile save',k2 in ids,ids)
    check('Own contract kept same id',k1 in ids)
    check('Contract next plan not wiped',any(x['id']==k1 and x['next_plan']=='Extend' for x in cons))
    comp=[x['item_key'] for x in db(A,"var r=await sb.from('compliance_items').select('item_key').eq('candidate_id',%d);return r.data;"%cid)]
    check('Concurrent compliance item survives',('zztest_b' in comp) and ('ahpra' in comp),comp)
    fl=db(A,"var r=await sb.from('flights').select('id,status,notes').eq('candidate_id',%d);return r.data;"%cid)
    check('Flight not reinserted (same id)',len(fl)==1 and fl[0]['id']==f1,fl)
    check('Flight status kept',fl and fl[0]['status']=='Booked')
    check('B flight note kept (flight untouched by A)',fl and fl[0]['notes']=='B flight note')
    row=db(A,"var r=await sb.from('candidates').select('phone,notes').eq('id',%d).single();return r.data;"%cid)
    check('A phone change saved',row['phone']=='0400 999 999',row)
    check('B notes change not overwritten',row['notes']=='changed by B',row)
    check('A catches up with B contract after save',waitfor(A,"candidates.find(c=>c.id===%d).contracts.some(k=>k.id===%d)"%(cid,k2),15000))
    # ---- A edits own contract and removes it in turn
    db(A,"var c=candidates.find(c=>c.id===%d);c.contracts.find(k=>k.id===%d).ward='ZZTEST Ward A2';await syncCandidateToDb(c);"%(cid,k1))
    w=db(A,"var r=await sb.from('contracts').select('ward').eq('id',%d).single();return r.data.ward;"%k1)
    check('Edited contract updated in place',w=='ZZTEST Ward A2',w)
    db(A,"var c=candidates.find(c=>c.id===%d);c.contracts=c.contracts.filter(k=>k.id!==%d);await syncCandidateToDb(c);"%(cid,k1))
    ids2=[x['id'] for x in db(A,"var r=await sb.from('contracts').select('id').eq('candidate_id',%d);return r.data;"%cid)]
    check('Removed contract deleted',k1 not in ids2,ids2)
    check('Other contract still there after delete',k2 in ids2)
    # ---- save with nothing changed sends no candidate update
    n=db(A,"""var c=candidates.find(c=>c.id===%d);var n=0;var o=sb.from.bind(sb);
      sb.from=function(t){var q=o(t);if(t==='candidates'){var u=q.update.bind(q);q.update=function(x){n++;return u(x);};}return q;};
      try{await syncCandidateToDb(c);}finally{sb.from=o;}return n;"""%cid)
    check('No-change save sends no candidate update',n==0,n)
    errs=[l for l in lA+lB if 'PAGEERROR' in l or '[DB]' in l]
    check('No JS or DB errors',not errs,errs[:3])
    # ---- cleanup
    db(A,"""await sb.from('activity').delete().like('content','%ZZTEST%');
      await sb.from('candidates').delete().like('name','ZZTEST%');""")
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    bA.close();bB.close()
