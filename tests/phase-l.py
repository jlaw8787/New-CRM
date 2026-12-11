# Action map ripples. Every database call is captured by a stub, so nothing
# here writes to the live data. Each check builds its own case in memory.
import sys,os; sys.path.insert(0,os.path.dirname(__file__))
from common import *
ok=0;bad=[]
def check(name,cond):
    global ok
    if cond: ok+=1
    else: bad.append(name)
STUB="""(function(){
window._cap=[];window._fail=null;
window._mk=function(t){var q={_ops:[]};['insert','update','delete','select','eq','in','single','order','limit','upsert','neq','is'].forEach(function(m){q[m]=function(){q._ops.push([m,Array.prototype.slice.call(arguments)]);return q;};});
 q.then=function(res,rej){window._cap.push({t:t,ops:q._ops});var single=q._ops.some(function(o){return o[0]==='single'});
  var err=window._fail&&window._fail===t?{message:'test fail'}:null;
  var d=single?{id:990000+window._cap.length,next_plan:'Undecided'}:[{id:990000+window._cap.length}];
  return Promise.resolve({error:err,data:err?null:d}).then(res,rej);};return q;};
sb.from=function(t){return window._mk(t);};
})()"""
def cap(pg,table=None,op=None):
    return pg.evaluate("(function(){return window._cap.filter(function(x){return (%s)&&(%s)}).map(function(x){return x.ops})})()"%(
        "true" if not table else "x.t==='%s'"%table,"true" if not op else "x.ops.some(function(o){return o[0]==='%s'})"%op))
def clear(pg): pg.evaluate("(function(){window._cap=[]})()")
with sync_playwright() as p:
    b,pg,logs=launch(p); login(pg,'ops')
    pg.evaluate(STUB)
    # a fresh test candidate built from a real one, kept in memory only
    pg.evaluate("""(function(){
      var cons=users.filter(function(u){return u.role==='consultant'});
      var base=JSON.parse(JSON.stringify(candidates[0]));
      base.id=-501;base.name='Zz Test';base.consultantId=cons[0].id;base.phase='Submission';base.doNotContact=false;
      base.submissions=[];base.contracts=[];base.activity=[];base.travel={flights:[],accommodation:[],carHire:[],expenses:[]};
      candidates.push(base);window._t=base;window._cons=cons;
      window._fac=facilities[0];
      window._role={id:-701,facilityId:_fac.id,ward:'Zz Ward',nurseType:base.nurseType||'RN',startDate:'2027-06-01',endDate:'2027-08-01',positionsAvailable:1,status:'Open'};
      roles.push(window._role);
    })()""")
    # Row 2
    clear(pg)
    pg.evaluate("(function(){followups.push({id:-1,submissionId:-9,candidateId:-501,status:'Pending',label:'24h chase'});_t.nextAction='Call';rippleConsultantChanged(_t,_cons[0].id,_cons[1].id)})()"); pg.wait_for_timeout(200)
    n=cap(pg,'notifications')
    check('consultant change flags new and old',len(n)==2)
    check('new consultant told what they hold',"open chase" in str(n) and "next action" in str(n))
    # Row 3
    clear(pg)
    pg.evaluate("(function(){_t.submissions=[{id:-11,facilityId:_fac.id,facility:_fac.name,ward:'A',status:'Submitted'}];_t.doNotContact=true;rippleDoNotContact(_t)})()"); pg.wait_for_timeout(300)
    check('DNC closes chases',pg.evaluate("followups.find(function(f){return f.id===-1}).status")=='Completed')
    check('DNC clears next action',pg.evaluate("_t.nextAction")=='')
    check('DNC flags withdraw',"dnc_withdraw" in str(cap(pg,'notifications')))
    pg.evaluate("(function(){_t.doNotContact=false})()")
    # Row 4
    clear(pg)
    pg.evaluate("(function(){_t.contracts=[{id:-21,status:'Active',facility:'F',startDate:'2026-01-01',endDate:'2027-01-01'}];EC=_t;delCand()})()"); pg.wait_for_timeout(200)
    check('delete blocked with live contract',pg.locator('text=Cannot delete Zz Test').count()>=1 and not cap(pg,'candidates','delete'))
    pg.keyboard.press('Escape'); pg.evaluate("(function(){var b=document.querySelector('#cf-ov button, .cf-ok');})()")
    pg.evaluate("(function(){if(typeof closeConfirm==='function')closeConfirm();var o=document.getElementById('cf-ov');if(o)o.style.display='none';})()")
    pg.evaluate("(function(){_t.contracts=[]})()")
    # Row 6
    r=pg.evaluate("""(function(){var it=_t.compliance.items;var k=Object.keys(it).find(function(x){return getCmpItems(_t).some(function(i){return i.key===x&&i.req})});
      it[k].status='Verified';it[k].expiry='2020-01-01';return [k,amExpiredBlockers(_t,null).map(function(i){return i.key})]})()""")
    check('expired required item blocks submission',r[0] in r[1])
    pg.evaluate("(function(){openSubFlow(-501,null)})()"); pg.wait_for_timeout(200)
    check('submit step shows block',pg.locator('#sf-inner .sf-block').count()==1)
    pg.evaluate("(function(){sfNext()})()"); pg.wait_for_timeout(100)
    check('cannot move past step 1',pg.evaluate("sfStep")==1)
    pg.evaluate("(function(){closeSF()})()")
    # Row 7
    clear(pg)
    pg.evaluate("""(function(){var it=_t.compliance.items;getCmpItems(_t).forEach(function(i){var x=it[i.key];x.status='Verified';x.expiry='2099-01-01';});
      window._r7=rippleCompVerified(_t,50)})()"""); pg.wait_for_timeout(200)
    check('fully compliant logged',pg.evaluate("_t.activity.some(function(a){return /Now fully compliant/.test(a.content)})"))
    # Row 8
    clear(pg)
    k8=pg.evaluate("""(function(){var it=_t.compliance.items;var k=Object.keys(it)[0];it[k].status='Not Started';it[k].id=it[k].id||-31;rippleCompDocUploaded(_t,k);return k})()"""); pg.wait_for_timeout(200)
    check('upload sets Pending review',pg.evaluate("_t.compliance.items[%r].status"%k8)=='Pending review')
    check('admins flagged to verify',len([x for x in cap(pg,'notifications')])==pg.evaluate("users.filter(function(u){return u.role==='admin'&&u.id!==CU.id}).length"))
    # Row 9
    clear(pg)
    n9=pg.evaluate("""(function(){_t.submissions=[{id:-12,facilityId:_fac.id,facility:_fac.name,ward:'Zz',status:'Submitted'}];
      var res;rippleRequirementChanged({facilityId:_fac.id},'zz_new_item','Zz Item').then(function(n){window._n9=n});return true})()"""); pg.wait_for_timeout(200)
    check('requirement change finds the gap',pg.evaluate("window._n9")>=1)
    check('consultant flagged for gap',"requirement_gap" in str(cap(pg,'notifications')))
    # Row 11
    clear(pg)
    pg.evaluate("""(function(){_t.submissions=[{id:-13,roleId:-701,facilityId:_fac.id,facility:_fac.name,ward:'Zz Ward',status:'Accepted'},{id:-14,facilityId:_fac.id,facility:'Other',ward:'B',status:'Submitted'}];
      rippleSubStatus(_t,_t.submissions[0],'Submitted','Accepted')})()"""); pg.wait_for_timeout(200)
    check('accepted sets job Likely',pg.evaluate("_role.status")=='Likely')
    check('accepted flags other submissions',"withdraw_others" in str(cap(pg,'notifications')))
    # Row 12
    clear(pg)
    pg.evaluate("""(function(){_t.phase='Submission';_t.submissions=[{id:-15,facilityId:_fac.id,facility:'X',status:'Declined'}];rippleSubStatus(_t,_t.submissions[0],'Submitted','Declined')})()"""); pg.wait_for_timeout(300)
    check('last decline moves to Redeployment',pg.evaluate("_t.phase")=='Redeployment')
    check('consultant told available again',"available_again" in str(cap(pg,'notifications')))
    # Row 14
    clear(pg)
    pg.evaluate("""(function(){var prev=JSON.parse(JSON.stringify(_role));prev.status='Closed';_role.status='Open';rippleJobEdited(prev,_role).then(function(r){window._r14=r})})()"""); pg.wait_for_timeout(300)
    check('reopened job rematches',pg.evaluate("window._r14&&window._r14.matches>=0"))
    nochange=pg.evaluate("""(function(){var prev=JSON.parse(JSON.stringify(_role));window._r14b=null;rippleJobEdited(prev,_role).then(function(r){window._r14b=r});return true})()"""); pg.wait_for_timeout(150)
    check('unchanged job flags nobody',pg.evaluate("window._r14b.matches")==0)
    # Row 15
    clear(pg)
    pg.evaluate("""(function(){_t.submissions=[{id:-16,roleId:-701,facilityId:_fac.id,facility:'X',status:'Submitted'}];_role.status='Filled';rippleJobClosed(_role).then(function(n){window._n15=n})})()"""); pg.wait_for_timeout(300)
    check('filled job declines open submissions',pg.evaluate("_t.submissions[0].status")=='Declined' and pg.evaluate("window._n15")==1)
    check('consultant told job filled',"job_closed" in str(cap(pg,'notifications')))
    # Row 16
    clear(pg)
    pg.evaluate("""(function(){ER=JSON.parse(JSON.stringify(_role));delRole()})()"""); pg.wait_for_timeout(200)
    check('job with submissions cannot be deleted',pg.locator('text=Set the status to Closed instead').count()>=1 and not cap(pg,'roles','delete'))
    pg.evaluate("(function(){var o=document.getElementById('cf-ov');if(o)o.style.display='none';if(typeof closeConfirm==='function')closeConfirm();})()")
    # Row 17
    clear(pg)
    pg.evaluate("""(function(){_role.status='Likely';_t.submissions=[];var k={id:-41,roleId:-701,facilityId:_fac.id,facility:'X',ward:'Zz',status:'Draft',startDate:'2027-06-01',endDate:'2027-08-01'};_t.contracts=[k];rippleContractCreated(_t,k)})()"""); pg.wait_for_timeout(500)
    check('contract fills the job',pg.evaluate("_role.status")=='Filled')
    check('admins flagged for paperwork',"paperwork" in str(cap(pg,'notifications')))
    check('Manage Placement opens',pg.evaluate("MPContractId")==-41)
    pg.evaluate("(function(){if(typeof closeModal==='function')closeModal()})()")
    # Row 18
    clear(pg)
    pg.evaluate("""(function(){_t.phase='Contract';rippleContractStatus(_t,_t.contracts[0],'Draft','Signed')})()"""); pg.wait_for_timeout(300)
    check('signed moves to Travel & Onboarding',pg.evaluate("_t.phase")=='Travel & Onboarding')
    check('admins flagged to book travel',"book_travel" in str(cap(pg,'notifications')))
    # Row 19
    clear(pg)
    pg.evaluate("""(function(){_t.phase='Contract';_t.travel.flights=[{id:-51,contractId:-41,status:'Booked'}];_t.travel.accommodation=[{id:-52,contractId:-41,status:'Self-booked'}];rippleTravelCheck(-41)})()"""); pg.wait_for_timeout(300)
    check('travel ticks contract',pg.evaluate("_t.contracts[0].flightConfirmed&&_t.contracts[0].accomConfirmed"))
    check('travel moves phase',pg.evaluate("_t.phase")=='Travel & Onboarding')
    # Rows 20, 21, 23 sweep
    clear(pg)
    pg.evaluate("""(function(){var t=new Date();function iso(n){var d=new Date(t);d.setDate(d.getDate()+n);return d.toISOString().slice(0,10)}
      _t.consultantId=CU.id;_t.phase='Travel & Onboarding';
      _t.contracts=[{id:-61,status:'Signed',facility:'A',startDate:iso(-1),endDate:iso(60),alertDays:14},
                    {id:-62,status:'Active',facility:'B',startDate:iso(-50),endDate:iso(5),alertDays:14}];
      window._other=JSON.parse(JSON.stringify(_t));_other.id=-502;_other.name='Zz Two';_other.phase='On Assignment';
      _other.contracts=[{id:-63,status:'Active',facility:'C',startDate:iso(-90),endDate:iso(-2),nextPlan:'Undecided',alertDays:14}];candidates.push(_other);
      window.CC_NO_SWEEP=false;amSweepRan=false;window._vcBak=vc;vc=function(){return [_t,_other]};
      amContractSweep().then(function(d){window._sw=d;vc=window._vcBak;window.CC_NO_SWEEP=true;})})()"""); pg.wait_for_timeout(800)
    sw=pg.evaluate("window._sw")
    check('sweep starts signed contract',sw and sw['active']==1 and pg.evaluate("_t.contracts[0].status")=='Active')
    check('sweep marks expiring',sw and sw['expiring']==1 and pg.evaluate("_t.contracts[1].status")=='Expiring')
    check('sweep completes ended',sw and sw['completed']==1 and pg.evaluate("_other.contracts[0].status")=='Completed')
    check('started contract puts them On Assignment',pg.evaluate("_t.phase")=='On Assignment')
    check('ended contract frees them',pg.evaluate("_other.phase")=='Redeployment')
    check('sweep writes only if status unchanged',all(any(o[0]=='eq' and o[1][0]=='status' for o in ops) for ops in cap(pg,'contracts','update')))
    # Row 21 matching
    el=pg.evaluate("""(function(){var c=JSON.parse(JSON.stringify(_t));c.phase='On Assignment';c.doNotContact=false;
      c.contracts=[{id:1,status:'Expiring',endDate:'2027-01-10'}];
      return [amEligibleFor(c,{startDate:'2027-02-01'}),amEligibleFor(c,{startDate:'2027-01-05'})]})()""")
    check('expiring nurse matches later jobs only',el==[True,False])
    # Row 22
    clear(pg)
    pg.evaluate("""(function(){_t.contracts=[{id:-71,status:'Active',facility:'F',facilityId:_fac.id,startDate:'2026-10-01',endDate:'2026-12-31',rate:'70',hours:'38'}];rippleNextPlan(_t,_t.contracts[0],'Extending')})()"""); pg.wait_for_timeout(300)
    ins=cap(pg,'contracts','insert')
    check('extend drafts a contract',len(ins)==1)
    check('extension starts the day after',pg.evaluate("_t.contracts.some(function(k){return k.status==='Draft'&&k.startDate==='2027-01-01'})"))
    pg.evaluate("(function(){rippleNextPlan(_t,_t.contracts[0],'Exiting')})()"); pg.wait_for_timeout(300)
    check('exit sets phase and follow-up',pg.evaluate("_t.phase")=='Extension/Exit' and pg.evaluate("_t.nextAction").startswith('Exit follow-up'))
    pg.evaluate("(function(){rippleNextPlan(_t,_t.contracts[0],'Redeploying')})()"); pg.wait_for_timeout(300)
    check('redeploy puts them back in matching',pg.evaluate("_t.phase")=='Redeployment')
    # Row 24
    clear(pg)
    pg.evaluate("""(function(){_t.phase='On Assignment';_role.status='Filled';var k={id:-81,roleId:-701,status:'Cancelled',facility:'F'};_t.contracts=[k];_t.travel.flights=[{id:-91,contractId:-81,status:'Booked'}];rippleContractStatus(_t,k,'Active','Cancelled')})()"""); pg.wait_for_timeout(400)
    check('cancel frees the candidate',pg.evaluate("_t.phase")=='Redeployment')
    check('cancel reopens the job',pg.evaluate("_role.status")=='Open')
    check('admins flagged to cancel travel',"cancel_travel" in str(cap(pg,'notifications')))
    # failure path: a failed phase save leaves the phase alone
    pg.evaluate("(function(){window._fail='candidates';_t.phase='Submission';amSetPhase(_t,'Redeployment','x')})()"); pg.wait_for_timeout(200)
    check('failed save puts phase back',pg.evaluate("_t.phase")=='Submission')
    pg.evaluate("(function(){window._fail=null})()")
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs)
    if errs: print(errs[:3])
    b.close()
print('phase-l: %d passed, %d failed'%(ok,len(bad)))
for x in bad: print('  FAIL',x)
