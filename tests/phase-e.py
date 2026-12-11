# Phase E: placement files. Attach itinerary and requirements to a
# confirmed placement in Manage Placement, see them live elsewhere, remove one.
import sys,os,tempfile;sys.path.insert(0,os.path.dirname(__file__))
from common import *
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=15000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
def db(pg,js):return pg.evaluate("(async()=>{"+js+"})()")
tmp=tempfile.mkdtemp()
f1=os.path.join(tmp,'ZZTEST itinerary.pdf');f2=os.path.join(tmp,'ZZTEST roster.pdf');f3=os.path.join(tmp,'ZZTEST site requirements.pdf')
for f in (f1,f2,f3):open(f,'wb').write(b'%PDF-1.4\n% ZZTEST\n')
with sync_playwright() as p:
    bA,A,lA=launch(p);bB,B,lB=launch(p)
    login(A);login(B,'consultant')
    waitfor(A,"rippleLive===true",20000);waitfor(B,"rippleLive===true",20000)
    db(A,"await sb.from('candidates').delete().like('name','ZZTEST%');");A.wait_for_timeout(2000)
    fid=A.evaluate("facilities[0].id");fname=A.evaluate("facilities[0].name")
    cid=db(A,"""var c={id:-Date.now(),name:'ZZTEST Placement Files',classification:'RN',nurseType:'RN',clinicalSkills:[],phase:'Contract',priority:'med',
      consultantId:CU.id,adminId:null,hot:false,phone:'',email:'',state:'QLD',regions:[],travelLocations:[],tags:[],notes:'',
      activity:[],compliance:{items:{}},submissions:[],travel:{flights:[],accommodation:[],carHire:[],expenses:[]},documents:[],
      contracts:[{facilityId:%d,facility:%r,ward:'ZZTEST Ward',status:'Signed',startDate:'2027-01-11',endDate:'2027-04-11',rateType:'Casual'}]};
      candidates.push(c);await syncCandidateToDb(c);return c.id;"""%(fid,fname))
    kid=A.evaluate("candidates.find(c=>c.id===%d).contracts[0].id"%cid)
    A.evaluate("openManagePlacement(%d)"%kid);A.wait_for_timeout(500)
    check('Placement files section shows in Manage Placement',A.evaluate("!!document.getElementById('mp-files')&&document.getElementById('mp-files').textContent.includes('No files attached')"))
    # ---- two files as Itinerary
    A.set_input_files('#mp-file-input',[f1,f2])
    check('Upload finishes',waitfor(A,"!MPFileBusy&&document.querySelectorAll('#mp-files .mp-file-row').length===2",30000))
    rows=db(A,"var r=await sb.from('documents').select('id,category,contract_id,candidate_id,file_path').eq('contract_id',%d);return r.data;"%kid)
    check('Two rows saved against the placement',len(rows)==2 and all(r['candidate_id']==cid and r['category']=='Itinerary' for r in rows),rows)
    # ---- one as Placement Requirements
    A.select_option('#mp-file-cat','Placement Requirements')
    A.set_input_files('#mp-file-input',[f3])
    waitfor(A,"!MPFileBusy&&document.querySelectorAll('#mp-files .mp-file-row').length===3",30000)
    cats=sorted(r['category'] for r in db(A,"var r=await sb.from('documents').select('category').eq('contract_id',%d);return r.data;"%kid))
    check('Category picked is saved',cats==['Itinerary','Itinerary','Placement Requirements'],cats)
    check('Section shows category badge',A.evaluate("document.getElementById('mp-files').textContent.includes('Placement Requirements')"))
    acts=db(A,"var r=await sb.from('activity').select('content').eq('candidate_id',%d);return r.data.map(a=>a.content);"%cid)
    check('Upload logged on candidate activity',sum(1 for a in acts if a.startswith('Placement file added'))==3,len(acts))
    # ---- live for B, and on the candidate Files tab
    check('B sees placement files live',waitfor(B,"(candidates.find(c=>c.id===%d)||{documents:[]}).documents.filter(d=>d.contractId===%d).length===3"%(cid,kid),20000))
    B.evaluate("openManagePlacement(%d)"%kid);B.wait_for_timeout(500)
    check('B Manage Placement lists 3 files',B.evaluate("document.querySelectorAll('#mp-files .mp-file-row').length")==3)
    B.evaluate("closeModal()")
    check('Files show on candidate Files list',A.evaluate("renderFilesSection('candidate',%d,true).includes('ZZTEST roster.pdf')"%cid))
    # ---- profile save leaves placement files alone
    db(A,"var c=candidates.find(c=>c.id===%d);c.notes='ZZTEST note';await syncCandidateToDb(c);"%cid)
    n=db(A,"var r=await sb.from('documents').select('id').eq('contract_id',%d);return r.data.length;"%kid)
    check('Profile save keeps placement files',n==3,n)
    # ---- remove one
    A.evaluate("openManagePlacement(%d)"%kid);A.wait_for_timeout(300)
    did=A.evaluate("mpPlacementDocs(candidates.find(c=>c.id===%d),{id:%d}).find(d=>d.fileName==='ZZTEST roster.pdf').id"%(cid,kid))
    A.evaluate("mpDeletePlacementFile(%d)"%did);A.wait_for_timeout(300)
    A.click('#confirm-btn')
    check('Removed from Manage Placement',waitfor(A,"document.querySelectorAll('#mp-files .mp-file-row').length===2",15000))
    gone=db(A,"var r=await sb.from('documents').select('id').eq('id',%d);return r.data.length===0;"%did)
    check('Removed from database',gone)
    check('B sees removal live',waitfor(B,"candidates.find(c=>c.id===%d).documents.filter(d=>d.contractId===%d).length===2"%(cid,kid),20000))
    check('Manage Placement still open after remove',A.evaluate("document.getElementById('mo').style.display==='flex'"))
    errs=[l for l in lA+lB if 'PAGEERROR' in l or '[DB]' in l]
    check('No JS or DB errors',not errs,errs[:3])
    # ---- cleanup (storage files then rows)
    db(A,"""var r=await sb.from('documents').select('file_path').eq('candidate_id',%d);
      var paths=(r.data||[]).map(x=>x.file_path).filter(Boolean);if(paths.length)await sb.storage.from('documents').remove(paths);
      await sb.from('documents').delete().eq('candidate_id',%d);
      await sb.from('activity').delete().like('content','%%ZZTEST%%');
      await sb.from('candidates').delete().like('name','ZZTEST%%');"""%(cid,cid))
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    bA.close();bB.close()
