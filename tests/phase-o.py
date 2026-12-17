# Phase O: Leave Cover and Transfer all.
# Priya goes on leave, Dan picks one up, Priya brings the rest back,
# ops transfers all of Priya's to Marcus. Everything put back after.
import sys,os,datetime
sys.path.insert(0,os.path.dirname(__file__))
from common import *
res=[]
def check(name,cond,extra=''):
    res.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' '+str(extra) if extra else ''))
def login_as(pg,name):
    pg.goto(URL)
    pg.wait_for_function("typeof users!=='undefined' && users.length>0 && !!document.getElementById('l-sel')",timeout=60000)
    pg.evaluate("(function(n){completeLogin(users.find(function(x){return x.name===n;}));})(%r)"%name)
    pg.wait_for_timeout(1500)
def click_btn(pg,label):
    pg.evaluate("(function(t){Array.from(document.querySelectorAll('button')).find(function(b){return b.textContent.trim().indexOf(t)===0&&b.offsetParent;}).click();})(%r)"%label)
def owners(pg,ids):
    return pg.evaluate("sb.from('candidates').select('id,consultant_id,cover_from').in('id',%s).then(function(r){var o={};r.data.forEach(function(x){o[x.id]=[x.consultant_id,x.cover_from];});return o;})"%ids)
start=datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
with sync_playwright() as p:
    b,pg,logs=launch(p)
    login_as(pg,'Priya Nair')
    me=pg.evaluate("CU.id");cover=pg.evaluate("coverUser().id")
    check('Leave Cover not on login picker',pg.evaluate("Array.from(document.getElementById('l-sel').options).every(function(o){return o.textContent.indexOf('Leave Cover')<0;})"))
    ids=pg.evaluate("candidates.filter(function(c){return c.consultantId===CU.id;}).map(function(c){return c.id;})")
    orig=owners(pg,ids)
    check('Priya has candidates',len(ids)>=2,len(ids))
    pg.evaluate("VCon=CU.id;nav('candidates')");pg.wait_for_timeout(600)
    click_btn(pg,'Going on leave');pg.wait_for_timeout(300)
    pg.fill('#cc-leave-reason','Phase O test')
    click_btn(pg,'Park all');pg.wait_for_timeout(3000)
    o=owners(pg,ids)
    check('all parked with Leave Cover',all(v==[cover,me] for v in o.values()),o)
    # Dan covers
    login_as(pg,'Dan Whitfield')
    pg.evaluate("VCon=CU.id;nav('candidates')");pg.wait_for_timeout(600)
    check('Leave Cover button shows count',pg.evaluate("Array.from(document.querySelectorAll('button')).some(function(b){return b.textContent.trim()==='Leave Cover (%d)';})"%len(ids)))
    click_btn(pg,'Leave Cover');pg.wait_for_timeout(600)
    check('cover view lists them',pg.evaluate("vc().length")==len(ids),pg.evaluate("vc().length"))
    one=ids[0]
    pg.evaluate("openCandPage(%d)"%one);pg.wait_for_timeout(800)
    check('Pick up link shows',pg.locator("button.cp-xfer-btn:has-text('Pick up')").count()==1)
    check('Usually Priya shown',pg.locator("text=Usually Priya Nair").count()>=1)
    pg.locator("button.cp-xfer-btn:has-text('Pick up')").click();pg.wait_for_timeout(300)
    check('defaults to Dan',pg.evaluate("document.getElementById('cp-cons-select').value")==str(pg.evaluate("CU.id")))
    click_btn(pg,'Transfer');pg.wait_for_timeout(2500)
    dan=pg.evaluate("CU.id")
    check('Dan picked one up',owners(pg,[one])[str(one)]==[dan,None])
    pg.evaluate("nav('home')");pg.wait_for_timeout(300)
    check('cover view resets on leaving candidates',pg.evaluate("VCon")==dan)
    # Priya back
    login_as(pg,'Priya Nair')
    pg.evaluate("VCon=CU.id;nav('candidates')");pg.wait_for_timeout(600)
    click_btn(pg,'Bring mine back');pg.wait_for_timeout(300)
    click_btn(pg,'Bring back');pg.wait_for_timeout(3000)
    o=owners(pg,ids)
    check('rest back with Priya',all(o[str(i)]==[me,None] for i in ids[1:]),o)
    check('picked-up one stays with Dan',o[str(one)][0]==dan)
    # Ops transfer all
    login_as(pg,'Josh Dermody')
    pg.evaluate("nav('settings')");pg.wait_for_timeout(600)
    check('Leave Cover row has no Edit',pg.evaluate("Array.from(document.querySelectorAll('tr')).filter(function(r){return r.textContent.indexOf('Leave Cover')>=0;}).every(function(r){return r.textContent.indexOf('Edit')<0;})"))
    pg.evaluate("ccTransferAll(%d)"%me);pg.wait_for_timeout(300)
    marcus=pg.evaluate("users.find(function(u){return u.name==='Marcus Tran';}).id")
    pg.select_option('#cc-all-to',str(marcus));pg.fill('#cc-all-reason','Phase O test')
    pg.evaluate("(function(t){Array.from(document.querySelectorAll('button')).find(function(b){return b.textContent.trim()===t&&b.offsetParent;}).click();})('Transfer all %d')"%(len(ids)-1));pg.wait_for_timeout(3000)
    o=owners(pg,ids[1:])
    check('ops moved all to Marcus',all(v==[marcus,None] for v in o.values()),o)
    # consultant cannot bulk someone else's
    check('consultant blocked from others',pg.evaluate("(function(){var s=CU;CU=users.find(function(u){return u.name==='Dan Whitfield';});var r=ccCanBulk(%d,%d);CU=s;return r;})()"%(me,marcus))==False)
    # restore
    for i,v in orig.items():
        pg.evaluate("sb.from('candidates').update({consultant_id:%d,cover_from:null}).eq('id',%s)"%(v[0],i))
    pg.evaluate("Promise.all([sb.from('notifications').delete().gte('created_at',%r).in('type',['assigned','reassigned']),sb.from('activity').delete().gte('ts',%r).eq('type','System')])"%(start,start))
    pg.wait_for_timeout(1500)
    o=owners(pg,ids)
    check('restored',all(o[str(i)]==[orig[str(i)][0],None] for i in ids),o)
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs,errs[:3])
    b.close()
print('%d/%d passed'%(sum(1 for r in res if r[1]),len(res)))
