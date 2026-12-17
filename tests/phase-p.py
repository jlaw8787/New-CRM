# Phase P: page tidy. Long lists capped with Show more / Show all, section
# cards fold and remember, Collapse all, search still reaches capped rows.
import sys,os
sys.path.insert(0,os.path.dirname(__file__))
from common import *
res=[]
def check(name,cond,extra=''):
    res.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' '+str(extra) if extra else ''))
def login_as(pg,name):
    pg.goto(URL)
    pg.wait_for_function("typeof users!=='undefined' && users.length>0 && !!document.getElementById('l-sel')",timeout=60000)
    pg.wait_for_timeout(500)
    pg.evaluate("(function(n){completeLogin(users.find(function(x){return x.name===n;}));})(%r)"%name)
    pg.wait_for_timeout(1500)
VIS="(function(sel){return Array.prototype.filter.call(document.querySelectorAll(sel),function(r){return r.offsetParent!==null;}).length;})(%r)"
with sync_playwright() as p:
    b,pg,logs=launch(p)
    login_as(pg,'Josh Dermody')
    pg.evaluate("localStorage.removeItem('cc_pg_fold')")
    # Candidates list
    pg.evaluate("VCon=null;nav('candidates')");pg.wait_for_timeout(1000)
    total=pg.evaluate("document.querySelectorAll('#page table tbody tr').length")
    check('candidates shows 30',pg.evaluate(VIS%'#page table tbody tr')==30,total)
    pg.locator(".pg-more button:has-text('more')").first.click();pg.wait_for_timeout(300)
    check('show more adds 30',pg.evaluate(VIS%'#page table tbody tr')==60)
    pg.locator(".pg-more button:has-text('Show all')").first.click();pg.wait_for_timeout(300)
    check('show all',pg.evaluate(VIS%'#page table tbody tr')==total)
    pg.locator(".pg-more button:has-text('Show less')").first.click();pg.wait_for_timeout(300)
    check('show less',pg.evaluate(VIS%'#page table tbody tr')==30)
    last=pg.evaluate("candidates[candidates.length-1].name")
    inp=pg.locator("#page input[placeholder*='Search name']")
    inp.click();inp.type(last.split()[0][:4],delay=60);pg.wait_for_timeout(600)
    check('typing keeps focus',pg.evaluate("document.activeElement&&document.activeElement.tagName")=='INPUT')
    inp.fill(last);pg.wait_for_timeout(700)
    check('search finds a row past the cut-off',pg.evaluate("Array.prototype.some.call(document.querySelectorAll('#page table tbody tr'),function(r){return r.offsetParent!==null&&r.textContent.indexOf(%r)>=0;})"%last))
    pg.evaluate("srchQ='';nav('dashboard')");pg.wait_for_timeout(1000)
    # Dashboard folding
    n=pg.evaluate("document.querySelectorAll('#page [data-pgf]').length")
    check('dashboard sections foldable',n>=4,n)
    pg.locator("#page .card-hd:has-text('Stale Submissions')").click(position={'x':30,'y':10});pg.wait_for_timeout(200)
    check('section folds',pg.evaluate("Array.prototype.some.call(document.querySelectorAll('#page .pg-closed'),function(c){return c.textContent.indexOf('Stale Submissions')>=0;})"))
    pg.evaluate("nav('home')");pg.wait_for_timeout(500);pg.evaluate("nav('dashboard')");pg.wait_for_timeout(900)
    check('fold remembered',pg.evaluate("Array.prototype.some.call(document.querySelectorAll('#page .pg-closed'),function(c){return c.textContent.indexOf('Stale Submissions')>=0;})"))
    pg.click('#pg-fold-all');pg.wait_for_timeout(200)
    check('collapse all',pg.evaluate("Array.prototype.every.call(document.querySelectorAll('#page [data-pgf]'),function(c){return c.classList.contains('pg-closed');})"))
    pg.click('#pg-fold-all');pg.wait_for_timeout(200)
    check('expand all',pg.evaluate("document.querySelectorAll('#page .pg-closed').length")==0)
    # a filter inside a header does not fold its card
    sel=pg.locator("#page .card-hd select").first
    if sel.count():
        sel.click();pg.keyboard.press('Escape');pg.wait_for_timeout(200)
        check('header control does not fold',pg.evaluate("document.querySelectorAll('#page .pg-closed').length")==0)
    # Alerts
    pg.evaluate("nav('alerts')");pg.wait_for_timeout(1200)
    check('alerts capped',pg.evaluate("document.querySelectorAll('#page .pg-more').length")>=3)
    # Contracts and job board
    pg.evaluate("nav('contracts')");pg.wait_for_timeout(1000)
    check('contracts show 15',pg.evaluate(VIS%'#page > .card.clickable')==15)
    pg.evaluate("nav('jobboard')");pg.wait_for_timeout(1000)
    check('job board shows 12',pg.evaluate(VIS%'#page .jb-list > div:not(.pg-more)')==12)
    # Rate reference starts folded
    pg.evaluate("nav('rateref')");pg.wait_for_timeout(900)
    check('rate reference starts folded',pg.evaluate("document.querySelectorAll('#page .pg-closed').length")>=5)
    # Candidate page untouched by page tidy
    pg.evaluate("openCandPage(133)");pg.wait_for_timeout(900)
    check('candidate page skipped',pg.evaluate("document.querySelectorAll('#page [data-pgf],#page .pg-more').length")==0)
    pg.evaluate("localStorage.removeItem('cc_pg_fold')")
    errs=[l for l in logs if 'PAGEERROR' in l]
    check('no page errors',not errs,errs[:3])
    b.close()
print('%d/%d passed'%(sum(1 for r in res if r[1]),len(res)))
