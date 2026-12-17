# Phase N: consultant transfers one of their own candidates to another consultant.
# Puts the candidate back and removes the test rows afterwards.
import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from common import *
res=[]
def check(name,cond,extra=''):
    res.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' '+str(extra) if extra else ''))
with sync_playwright() as p:
    b,pg,logs=launch(p)
    me=login(pg,'consultant')
    info=pg.evaluate("""(function(){
      var mine=candidates.filter(function(c){return c.consultantId===CU.id;});
      var other=candidates.find(function(c){return c.consultantId!==CU.id;});
      var to=users.find(function(u){return u.role==='consultant'&&u.id!==CU.id;});
      return {mine:mine.length?mine[0].id:null,other:other?other.id:null,to:to?to.id:null,toName:to?to.name:''};})()""")
    check('consultant has a candidate and a colleague',info['mine'] and info['to'],info)
    pg.evaluate("openCandPage(%d)"%info['mine']);pg.wait_for_timeout(800)
    check('Transfer link shows on own candidate',pg.locator("button.cp-xfer-btn").count()==1)
    pg.evaluate("openCandPage(%d)"%info['other']);pg.wait_for_timeout(800)
    check('no Transfer link on another consultant candidate',pg.locator("button.cp-xfer-btn").count()==0)
    check('function refuses other candidate',pg.evaluate("cpCanTransfer(candidates.find(function(c){return c.id===%d;}))"%info['other'])==False)
    pg.evaluate("openCandPage(%d)"%info['mine']);pg.wait_for_timeout(800)
    pg.locator("button.cp-xfer-btn").click();pg.wait_for_timeout(400)
    opts=pg.evaluate("Array.from(document.querySelectorAll('#cp-cons-select option')).map(function(o){return o.value;})")
    check('own name not in the list',str(me) not in opts,opts)
    pg.select_option('#cp-cons-select',str(info['to']))
    pg.fill('#cp-cons-reason','Phase N test')
    pg.evaluate("Array.from(document.querySelectorAll('button')).filter(function(b){return b.textContent.trim()==='Transfer'&&b.offsetParent&&!b.classList.contains('cp-xfer-btn');}).pop().click()")
    pg.wait_for_timeout(3000)
    print('toast:',toast(pg))
    db=pg.evaluate("sb.from('candidates').select('consultant_id').eq('id',%d).single().then(function(r){return r.data.consultant_id;})"%info['mine'])
    check('saved to the new consultant',db==info['to'],db)
    n=pg.evaluate("sb.from('notifications').select('id,user_id,body').ilike('body','%%Phase N test%%').then(function(r){return r.data;})")
    check('new consultant and admins flagged',any(x['user_id']==info['to'] for x in n) and len(n)>=2,len(n))
    check('Transfer link gone after handing over',pg.locator("button.cp-xfer-btn").count()==0)
    # clean up
    pg.evaluate("Promise.all([sb.from('candidates').update({consultant_id:%d}).eq('id',%d),sb.from('notifications').delete().ilike('body','%%Phase N test%%'),sb.from('activity').delete().ilike('content','%%Phase N test%%')])"%(me,info['mine']))
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs,errs[:3])
    b.close()
print('%d/%d passed'%(sum(1 for r in res if r[1]),len(res)))
