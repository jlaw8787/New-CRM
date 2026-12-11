# Phase F: State Guide live copy. Real reads and the real "no sign-in, no
# save" rule against Supabase; sign-in and saves are simulated with network
# stubs so no real account or live content is touched.
import sys,os,json;sys.path.insert(0,os.path.dirname(__file__))
from common import *
SG='http://127.0.0.1:8765/state-guide.html'
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=15000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
def status(pg):return pg.evaluate("document.getElementById('sgLive').textContent")
def fresh(b):
    ctx=b.new_context(viewport={'width':1300,'height':900});pg=ctx.new_page();logs=[]
    pg.on('pageerror',lambda e: logs.append('PAGEERROR: '+str(e)))
    return ctx,pg,logs
with sync_playwright() as p:
    b,_,_=launch(p)
    # ---- 1. real read
    ctx,pg,logs=fresh(b);pg.goto(SG)
    check('Page loads with built-in copy straight away',waitfor(pg,"window.sgDebug&&sgDebug.getData().states&&Object.keys(sgDebug.getData().states).length>=7"))
    waitfor(pg,"sgDebug.live.state!=='loading'",15000)
    real=pg.evaluate("sgDebug.live.state")
    check('Live copy request answered (live or not live yet)',real in ('live','empty'),real)
    check('Footer shows live status',('Live copy' in status(pg)) or ('Not live yet' in status(pg)),status(pg))
    # ---- 2. real rule: no sign-in, no save
    w=pg.evaluate("""(async()=>{var h={'apikey':'sb_publishable_B7jaibnoJh3MlSqPhCMqFQ_tNYnUj_r','Authorization':'Bearer sb_publishable_B7jaibnoJh3MlSqPhCMqFQ_tNYnUj_r','Content-Type':'application/json','Prefer':'return=representation'};
      var a=await fetch('https://skxiumrqinvpauwkljwn.supabase.co/rest/v1/sg_guide',{method:'POST',headers:h,body:JSON.stringify({id:'zztest',data:{}})});
      var b=await fetch('https://skxiumrqinvpauwkljwn.supabase.co/rest/v1/sg_guide?id=eq.main',{method:'PATCH',headers:h,body:JSON.stringify({data:{}})});
      var bj=await b.json().catch(()=>null);
      var c=await fetch('https://skxiumrqinvpauwkljwn.supabase.co/rest/v1/sg_guide_history?select=id',{headers:h});var cj=await c.json().catch(()=>null);
      return [a.status,b.status,Array.isArray(bj)?bj.length:-1,Array.isArray(cj)?cj.length:-1];})()""")
    check('Insert without sign-in refused',w[0] in (401,403),w)
    check('Update without sign-in changes nothing',w[2]<=0,w)
    check('History hidden without sign-in',w[3]<=0,w)
    ctx.close()
    # ---- 3. offline falls back to the built-in copy
    ctx,pg,logs=fresh(b)
    pg.route('**/rest/v1/sg_guide*',lambda r:r.abort())
    pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='offline'")
    check('Offline status shown when live copy unreachable','Offline copy' in status(pg),status(pg))
    check('Built-in copy still shows when offline',pg.evaluate("document.querySelectorAll('#states path, #states g').length>0 && !!document.getElementById('panel').textContent.trim()"))
    pg.evaluate("sgDebug.setEditing(true)")
    check('Can still edit in this browser when offline',pg.evaluate("document.body.classList.contains('editing')"))
    pg.evaluate("sgDebug.setEditing(false)");pg.wait_for_timeout(400)
    check('Done editing offline keeps edits in browser',"can't be reached" in pg.evaluate("document.getElementById('toast').textContent"))
    ctx.close()
    # ---- 4. stubbed live copy, sign-in and save
    ctx,pg,logs=fresh(b)
    base=None;calls=[]
    def guide(route):
        req=route.request;calls.append((req.method,req.url))
        if req.method=='GET':
            d=json.loads(json.dumps(state['data']));
            route.fulfill(status=200,content_type='application/json',body=json.dumps([{'data':d,'version':state['v'],'saved_at':'2026-12-11T03:00:00Z','saved_by':'someone@example.com'}]))
        elif req.method=='PATCH':
            state['patch']=json.loads(req.post_data);state['auth']=req.headers.get('authorization')
            if state.get('conflict'):route.fulfill(status=200,content_type='application/json',body='[]')
            else:
                state['v']+=1;state['data']=state['patch']['data']
                route.fulfill(status=200,content_type='application/json',body=json.dumps([{'data':state['data'],'version':state['v'],'saved_at':'2026-12-11T04:00:00Z','saved_by':'zztest@example.com'}]))
        else:route.fulfill(status=400,body='{}')
    def token(route):
        state['login']=json.loads(route.request.post_data or '{}')
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'access_token':'zztest-token','refresh_token':'r','expires_at':4102444800,'user':{'email':'zztest@example.com'}}))
    # take the built-in copy, mark it so we can tell the live copy is used
    pg0=ctx.new_page();pg0.goto(SG);waitfor(pg0,"window.sgDebug");baked=pg0.evaluate("JSON.parse(document.getElementById('guide-data').textContent)");pg0.close()
    baked['glossary']=(baked.get('glossary') or [])+[{'term':'ZZTEST live term','def':'from live copy'}]
    state={'data':baked,'v':3}
    pg.route('**/rest/v1/sg_guide*',guide);pg.route('**/auth/v1/token*',token)
    pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='live'")
    check('Live copy replaces built-in copy',pg.evaluate("JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST live term')"))
    check('Footer shows who saved and when','someone@example.com' in status(pg),status(pg))
    pg.click('#editBtn')
    check('Admin edit asks for sign-in first',pg.evaluate("!document.getElementById('authSheet').hidden&&!document.body.classList.contains('editing')"))
    pg.fill('#authEmail','zztest@example.com');pg.fill('#authPw','not-a-real-password');pg.click('#authGo')
    check('Sign-in opens edit mode',waitfor(pg,"document.body.classList.contains('editing')&&document.getElementById('authSheet').hidden"))
    check('Sign-in sent email and password',state.get('login',{}).get('email')=='zztest@example.com')
    pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST added in edit',def:'x'})")
    pg.click('#editBtn')
    check('Done editing saves to live copy',waitfor(pg,"sgDebug.live.version===4"))
    check('Save sent the signed-in token',state.get('auth')=='Bearer zztest-token',state.get('auth'))
    check('Save targets the loaded version only',any(m=='PATCH' and 'version=eq.3' in u for m,u in calls))
    check('Saved content includes the edit','ZZTEST added in edit' in json.dumps(state['patch']))
    check('Footer updates after save','zztest@example.com' in status(pg),status(pg))
    check('Browser draft cleared after save',pg.evaluate("localStorage.getItem('tn-state-guide')===null"))
    # ---- conflict: someone saved first
    state['conflict']=True
    pg.click('#editBtn');pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST mine',def:'x'})");pg.click('#editBtn')
    check('Conflict does not overwrite',waitfor(pg,"document.getElementById('toast').textContent.includes('newer copy')"))
    check('My edits kept as older edits',pg.evaluate("(localStorage.getItem('tn-state-guide-older')||'').includes('ZZTEST mine')"))
    ctx.close()
    # ---- 5. reuses a Captain Contract sign-in on the same site
    ctx,pg,logs2=fresh(b)
    state={'data':baked,'v':7}
    pg.route('**/rest/v1/sg_guide*',guide)
    pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='live'")
    pg.evaluate("localStorage.setItem('sb-skxiumrqinvpauwkljwn-auth-token',JSON.stringify({access_token:'crm-token',refresh_token:'r',expires_at:4102444800}))")
    pg.click('#editBtn')
    check('Captain Contract sign-in reused (no sign-in box)',pg.evaluate("document.body.classList.contains('editing')&&document.getElementById('authSheet').hidden"))
    pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST crm token',def:'x'})")
    pg.click('#editBtn');waitfor(pg,"sgDebug.live.version===8")
    check('Save uses the Captain Contract token',state.get('auth')=='Bearer crm-token',state.get('auth'))
    errs=[l for l in logs+logs2 if 'PAGEERROR' in l]
    check('No JS errors',not errs,errs[:3])
    ctx.close()
    # ---- 6. first save creates the live copy
    ctx,pg,logs3=fresh(b);posted={}
    def g2(route):
        req=route.request
        if req.method=='GET':route.fulfill(status=200,content_type='application/json',body='[]')
        elif req.method=='POST':
            posted['body']=json.loads(req.post_data);posted['auth']=req.headers.get('authorization')
            route.fulfill(status=201,content_type='application/json',body=json.dumps([{'data':posted['body']['data'],'version':1,'saved_at':'2026-12-11T05:00:00Z','saved_by':'zztest@example.com'}]))
        else:route.fulfill(status=400,body='{}')
    pg.route('**/rest/v1/sg_guide*',g2);pg.route('**/auth/v1/token*',token)
    pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='empty'")
    pg.click('#editBtn');pg.click('#editBtn')
    check('First save asks for sign-in',waitfor(pg,"!document.getElementById('authSheet').hidden"))
    pg.fill('#authEmail','zztest@example.com');pg.fill('#authPw','x');pg.click('#authGo')
    check('First save creates live copy',waitfor(pg,"sgDebug.live.state==='live'&&sgDebug.live.version===1"))
    check('Created as the main guide with full content',posted.get('body',{}).get('id')=='main' and len(json.dumps(posted['body']['data']))>100000)
    check('No JS errors (first save)',not [l for l in logs3 if 'PAGEERROR' in l])
    ctx.close()
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    b.close()
