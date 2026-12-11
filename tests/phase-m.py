# Phase M: first live save. Edits someone made on the built-in copy before the
# live copy existed must not be lost when the live copy first appears.
# Supabase is stubbed, nothing touches the live database.
import sys,os,json;sys.path.insert(0,os.path.dirname(__file__))
from common import *
SG='http://127.0.0.1:8765/state-guide.html'
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=15000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
with sync_playwright() as p:
    b,_,_=launch(p)
    ctx=b.new_context();pg0=ctx.new_page();pg0.goto(SG);waitfor(pg0,"window.sgDebug")
    baked=pg0.evaluate("JSON.parse(document.getElementById('guide-data').textContent)");pg0.close();ctx.close()
    def run(draft,label):
        ctx=b.new_context();pg=ctx.new_page();errs=[]
        pg.on('pageerror',lambda e: errs.append(str(e)))
        live=json.loads(json.dumps(baked));live['savedAt']='2026-12-11T09:00:00Z';live['stamps']={'NSW':{'at':'x','by':'y'}}
        def guide(route):
            route.fulfill(status=200,content_type='application/json',body=json.dumps([{'data':live,'version':1,'saved_at':'2026-12-11T09:00:00Z','saved_by':'first@example.com'}]))
        pg.route('**/rest/v1/sg_guide?*',guide)
        pg.route('**/rest/v1/sg_guide_ping*',lambda r:r.fulfill(status=200,content_type='application/json',body='[]'))
        pg.route('**/realtime/v1/websocket*',lambda r:r.abort())
        pg.add_init_script("localStorage.setItem('tn-state-guide',%s)"%json.dumps(json.dumps({'base':baked['savedAt'],'data':draft})))
        pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='live'")
        pg.wait_for_timeout(300)
        r=pg.evaluate("[localStorage.getItem('tn-state-guide'),localStorage.getItem('tn-state-guide-older')]")
        ctx.close();return r,errs
    d=json.loads(json.dumps(baked));d['glossary']=(d.get('glossary') or [])+[{'term':'ZZTEST unsaved','def':'x'}]
    r,errs=run(d,'changed')
    check('Unsaved edits on built-in copy kept as older edits',(r[1] or '').find('ZZTEST unsaved')>=0)
    check('Old draft cleared from current',r[0] is None)
    check('No page errors (changed)',not errs,errs)
    r,errs=run(json.loads(json.dumps(baked)),'same')
    check('Draft matching the live copy is not flagged as older edits',r[1] is None,r[1] and r[1][:80])
    check('No page errors (same)',not errs,errs)
    b.close()
fails=[n for n,ok in R if not ok]
print('%d/%d passed'%(len(R)-len(fails),len(R)))
sys.exit(1 if fails else 0)
