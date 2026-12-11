# Help tab: search, categories, answers, walkthroughs, '?' key, main search.
import sys,os; sys.path.insert(0,os.path.dirname(__file__))
from common import *
ok=0;bad=[]
def check(name,cond):
    global ok
    if cond: ok+=1
    else: bad.append(name)
with sync_playwright() as p:
    b,pg,logs=launch(p); login(pg,os.environ.get('ROLE','consultant'))
    check('help button visible to consultant',pg.is_visible(".sbi[onclick*=\"nav('help')\"]"))
    pg.click(".sbi[onclick*=\"nav('help')\"]"); pg.wait_for_timeout(400)
    check('help page title',pg.inner_text('#tb-h')=='Help')
    check('search box focused',pg.evaluate("document.activeElement&&document.activeElement.id==='hp-inp'"))
    n=pg.evaluate("HELP.length"); check('all answers listed',pg.locator('.hp-card').count()==n)
    pg.fill('#hp-inp','add a job'); pg.wait_for_timeout(200)
    check('search add a job top hit',pg.evaluate("document.querySelector('.hp-card .hp-title').textContent")=='Add a job')
    pg.fill('#hp-inp','sms'); pg.wait_for_timeout(200)
    check('search sms finds Send an SMS',pg.locator('.hp-card',has_text='Send an SMS').count()==1)
    check('search highlights',pg.locator('.hp-card mark').count()>0)
    pg.fill('#hp-inp','zzzqqq'); pg.wait_for_timeout(200)
    check('no result shows ask assistant',pg.locator('.hp-empty').count()==1)
    pg.fill('#hp-inp',''); pg.wait_for_timeout(200)
    pg.click(".hp-chip:has-text('Compliance')"); pg.wait_for_timeout(200)
    cc=pg.evaluate("HELP.filter(function(a){return a.cat==='Compliance'}).length")
    check('category chip filters',pg.locator('.hp-card').count()==cc)
    pg.click(".hp-chip:has-text('All')"); pg.wait_for_timeout(200)
    pg.click('#hp-addjob .hp-head'); pg.wait_for_timeout(200)
    check('card opens with steps',pg.locator('#hp-addjob ol li').count()==3)
    check('no em dashes in help',pg.evaluate("JSON.stringify(HELP).indexOf('\\u2014')<0&&JSON.stringify(HELP).indexOf('\\u2013')<0"))
    # every walkthrough step: runs, card shows, pointer found where one is named
    ids=pg.evaluate("HELP.filter(function(a){return a.steps&&a.steps.length}).map(function(a){return a.id})")
    missing=[]
    for i in ids:
        pg.evaluate("nav('help')"); pg.wait_for_timeout(150)
        pg.evaluate("hwStart(%r)"%i)
        steps=pg.evaluate("HELP.find(function(a){return a.id===%r}).steps.length"%i)
        for k in range(steps):
            pg.wait_for_timeout(600)
            if not pg.is_visible('#hw-card'): bad.append('card hidden %s/%d'%(i,k))
            sel=pg.evaluate("HW.a.steps[HW.i].sel||''")
            adm=pg.evaluate("!!HW.a.admin")
            if sel and not pg.evaluate("!!HW.el") and not (adm and os.environ.get('ROLE','consultant')=='consultant'): missing.append('%s step %d: %s'%(i,k+1,sel))
            if k<steps-1: pg.click('#hw-card .btn-p',timeout=5000)
        pg.click('#hw-card .btn-p'); pg.wait_for_timeout(150)
        check('walkthrough %s closes'%i,not pg.is_visible('#hw-card'))
    check('all walkthrough pointers found',not missing)
    if missing: print('MISSING POINTERS:'); print('\n'.join(missing))
    # Esc closes, arrows move
    pg.evaluate("hwStart('tour')"); pg.wait_for_timeout(600)
    pg.keyboard.press('ArrowRight'); pg.wait_for_timeout(300)
    check('arrow key moves step',pg.evaluate("HW.i")==1)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    check('Esc closes walkthrough',pg.evaluate("HW===null"))
    # ? key opens help
    pg.evaluate("nav('candidates')"); pg.wait_for_timeout(300)
    pg.evaluate("document.activeElement&&document.activeElement.blur()")
    pg.keyboard.press('Shift+Slash'); pg.wait_for_timeout(300)
    check('? key opens help',pg.evaluate("curPage")=='help')
    # main search includes help
    pg.evaluate("openSearch('contract pdf')"); pg.wait_for_timeout(300)
    check('main search shows Help section',pg.locator('#sr-res .sr-sec',has_text='Help').count()==1)
    pg.click("#sr-res .sr-item:has-text('contract PDF')"); pg.wait_for_timeout(300)
    check('help result opens that answer',pg.evaluate("curPage==='help'&&helpOpen==='contractpdf'"))
    # hash route
    pg.goto(URL+'#help'); pg.wait_for_timeout(2500)
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs)
    if errs: print(errs[:5])
    b.close()
print('phase-h: %d passed, %d failed'%(ok,len(bad)))
for x in bad: print('FAIL',x)
