# Usability round: urgent badge, alert actions, slim tiles, labelled filters,
# Job Board rows, candidate profile strip, quieter candidate list.
import sys,os; sys.path.insert(0,os.path.dirname(__file__))
from common import *
ok=0;bad=[]
def check(name,cond):
    global ok
    if cond: ok+=1
    else: bad.append(name)
with sync_playwright() as p:
    b,pg,logs=launch(p); login(pg,os.environ.get('ROLE','consultant'))
    # 1 urgent badge and alert actions
    check('full width banner hidden',not pg.is_visible('#abar'))
    reds=pg.evaluate("getAutos(vc()).filter(function(a){return !snzOk(a.id||'')&&a.level==='red'}).length")
    if reds:
        check('urgent badge shows count',pg.inner_text('#tb-urgent')==('%d urgent'%reds))
        pg.click('#tb-urgent'); pg.wait_for_timeout(400)
        check('urgent badge opens alerts',pg.evaluate('curPage')=='alerts')
    else:
        check('urgent badge hidden with none',not pg.is_visible('#tb-urgent'))
    pg.evaluate("nav('alerts')"); pg.wait_for_timeout(500)
    exp=pg.locator("[id^='al-']",has_text='EXPIRED').first
    if exp.count():
        check('expired item has Chase',exp.locator('button',has_text='Chase').count()==1)
        check('expired item has Upload new',exp.locator('button',has_text='Upload new').count()==1)
        check('expired item has no Mark Verified',exp.locator('button',has_text='Mark Verified').count()==0)
        exp.locator('button',has_text='Upload new').click(); pg.wait_for_timeout(500)
        check('Upload new opens compliance',pg.evaluate("curPage==='candidateprofile'&&cpTab==='compliance'"))
    # 2 tiles
    pg.evaluate("nav('submissions')"); pg.wait_for_timeout(400)
    check('submissions tiles all clickable',pg.locator('#page .dcv2-tile.dcv2-static').count()==0)
    check('no Accepted rate tile',pg.locator('#page .dcv2-tile',has_text='Accepted rate').count()==0)
    pg.locator('#page .dcv2-tile',has_text='Promoting').click(); pg.wait_for_timeout(300)
    check('tile filters status',pg.evaluate("subFiltStatus")=='Promoting')
    check('tile shows active',pg.locator('#page .dcv2-tile.dcv2-active',has_text='Promoting').count()==1)
    shown=pg.evaluate("Array.from(document.querySelectorAll('#page .sub-st-sel')).map(function(s){return s.value})")
    check('list shows only Promoting',len(shown)>0 and all(x=='Promoting' for x in shown))
    # 5 labelled filters
    lbls=pg.evaluate("Array.from(document.querySelectorAll('#page .flt-lbl')).map(function(e){return e.textContent})")
    check('submission filters labelled',lbls[:3]==['Status','Consultant','Facility'])
    pg.evaluate("setSubFilt('st','All')"); pg.wait_for_timeout(200)
    check('All statuses wording',pg.locator("#page option",has_text='All statuses').count()==1)
    pg.evaluate("nav('facilities')"); pg.wait_for_timeout(400)
    check('facility filters labelled',pg.evaluate("Array.from(document.querySelectorAll('#page .flt-lbl')).map(function(e){return e.textContent}).join(',')").startswith('State,Type'))
    pg.evaluate("nav('home')"); pg.wait_for_timeout(400)
    check('home tiles still clickable',pg.locator('#page .dcv2-tile.dcv2-static').count()==0)
    # 3 Job Board
    pg.evaluate("nav('jobboard')"); pg.wait_for_timeout(600)
    rows=pg.locator('.jb-row')
    check('job rows render',rows.count()>0)
    hts=pg.evaluate("Array.from(document.querySelectorAll('.jb-row')).slice(0,5).map(function(e){return e.getBoundingClientRect().height})")
    check('job rows compact (under 70px)',all(h<70 for h in hts))
    first=rows.first
    check('See matches on row',first.locator('button',has_text='See matches').count()==1)
    first.locator('button',has_text='See matches').click(); pg.wait_for_timeout(400)
    check('See matches opens detail',pg.locator('.jb-detail').count()==1)
    first=pg.locator('.jb-row').first
    sub=first.locator('button.btn-p',has_text='Submit')
    if sub.count():
        sub.click(); pg.wait_for_timeout(600)
        check('Submit on row opens submit flow',pg.evaluate("typeof sfCandId!=='undefined'&&!!sfCandId"))
        pg.evaluate("typeof closeSF==='function'&&closeSF()"); pg.wait_for_timeout(200)
    # 4 profile strip
    cid=pg.evaluate("vc()[0].id")
    pg.evaluate("openCandPage(%d)"%cid); pg.wait_for_timeout(500)
    check('glance strip shows',pg.locator('.glance-strip').count()==1)
    check('topbar Submit removed',pg.locator('#tb-r',has_text='Submit').count()==0)
    check('one Submit in header',pg.locator('#page button',has_text='+ Submit').count()==1)
    tabs_y=pg.evaluate("document.querySelector('.cp-tabbar').getBoundingClientRect().top")
    check('tabs in first screen (top < 450px)',tabs_y<450)
    pg.click('.gs-click'); pg.wait_for_timeout(300)
    check('strip compliance opens tab',pg.evaluate("cpTab")=='compliance')
    pg.locator('.gs-na button',has_text='Add').first.click() if pg.locator('.gs-na button',has_text='Add').count() else pg.locator('.gs-na button[title="Edit next action"]').click()
    pg.wait_for_timeout(300)
    check('next action editor opens',pg.locator('#cpna-action').count()==1)
    pg.evaluate("cpNAEditing=false;renderCandPage()")
    # 6 quieter list
    pg.evaluate("VCon=null;nav('candidates')"); pg.wait_for_timeout(500)
    check('Never shown as Not yet',pg.locator('#page td',has_text='Never').count()==0)
    add=pg.locator('#page .na-add').first
    if add.count():
        check('+ Add hidden until hover',pg.evaluate("getComputedStyle(document.querySelector('#page .na-add')).opacity")=='0')
        add.locator('xpath=ancestor::tr').hover(); pg.wait_for_timeout(250)
        check('+ Add shows on hover',pg.evaluate("getComputedStyle(document.querySelector('#page tr:hover .na-add')||document.body).opacity")=='1')
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs)
    if errs: print(errs[:5])
    b.close()
print('phase-i: %d passed, %d failed'%(ok,len(bad)))
for x in bad: print('FAIL',x)
