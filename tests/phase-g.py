# Phase G: State Guide "live and living". Versions list, view and restore,
# realtime pickup (standalone and inside the CRM tab), autosave and per-state
# "last updated". The database and realtime socket are stubbed, so no real
# account or live content is touched. (The real realtime join was checked by
# hand against Supabase on 11 Dec 2026.)
import sys,os,json,copy;sys.path.insert(0,os.path.dirname(__file__))
from common import *
SG='http://127.0.0.1:8765/state-guide.html'
R=[]
def check(name,cond,extra=''):
    R.append((name,bool(cond)));print(('PASS ' if cond else 'FAIL ')+name+(' | '+str(extra) if extra else ''))
def waitfor(pg,js,t=10000):
    try:pg.wait_for_function(js,timeout=t);return True
    except Exception:return False
def status(pg):return pg.evaluate("document.getElementById('sgLive').textContent")
def toastt(pg):return pg.evaluate("document.getElementById('toast').textContent")
SESSION=json.dumps({'access_token':'zztest-token','refresh_token':'r','expires_at':4102444800,'user':{'email':'zztest@example.com'}})

class Fake:
    """Stub Supabase: sg_guide row, history, ping and the realtime socket."""
    def __init__(s,base,v=5):
        s.data=copy.deepcopy(base);s.v=v;s.by='other@example.com';s.at='2026-12-11T03:00:00+00:00'
        s.changes={'states':{'QLD':['faqs','regions']},'other':['glossary']};s.note=None
        s.data['stamps']={'QLD':{'at':'2026-12-09T01:00:00+00:00','by':'other@example.com'}}
        s.hist=[{'id':101,'version':4,'saved_at':'2026-12-10T02:00:00+00:00','saved_by':'old@example.com','changes':{'states':{'WA':['placements']},'other':[]},'note':None,'data':s.mark(base,'ZZTEST v4')},
                {'id':100,'version':3,'saved_at':'2026-12-09T02:00:00+00:00','saved_by':'old@example.com','changes':None,'note':None,'data':s.mark(base,'ZZTEST v3')}]
        s.patches=[];s.gets=0;s.histgets=[];s.conflict=False;s.ws=None;s.joined=0
    def mark(s,base,term):
        d=copy.deepcopy(base);d['glossary']=(d.get('glossary') or [])+[{'term':term,'def':'x'}];return d
    def row(s):return {'data':s.data,'version':s.v,'saved_at':s.at,'saved_by':s.by,'changes':s.changes,'note':s.note}
    def guide(s,route):
        req=route.request
        if req.method=='GET':
            s.gets+=1;route.fulfill(status=200,content_type='application/json',body=json.dumps([s.row()]))
        elif req.method=='PATCH':
            body=json.loads(req.post_data);s.patches.append({'url':req.url,'body':body,'auth':req.headers.get('authorization')})
            if s.conflict or ('version=eq.%d'%s.v) not in req.url:route.fulfill(status=200,content_type='application/json',body='[]');return
            s.hist.insert(0,{'id':200+s.v,'version':s.v,'saved_at':s.at,'saved_by':s.by,'changes':s.changes,'note':s.note,'data':s.data})
            s.v+=1;s.data=body['data'];s.data['stamps']={'QLD':{'at':'2026-12-11T05:00:00+00:00','by':'zztest@example.com'}}
            s.by='zztest@example.com';s.at='2026-12-11T05:00:00+00:00';s.note=body.get('note');s.changes={'states':{'QLD':['faqs']},'other':[]}
            route.fulfill(status=200,content_type='application/json',body=json.dumps([s.row()]))
        else:route.fulfill(status=400,body='{}')
    def history(s,route):
        u=route.request.url;s.histgets.append((u,route.request.headers.get('authorization')))
        if 'id=eq.' in u and 'guide_id' not in u:
            hid=int(u.split('id=eq.')[1].split('&')[0]);rows=[h for h in s.hist if h['id']==hid]
        else:rows=[{k:v for k,v in h.items() if k!='data'} for h in s.hist]
        route.fulfill(status=200,content_type='application/json',body=json.dumps(rows))
    def ping(s,route):
        route.fulfill(status=200,content_type='application/json',body=json.dumps([{'version':s.v,'saved_at':s.at,'saved_by':s.by}]))
    def sock(s,ws):
        s.ws=ws
        def onmsg(m):
            j=json.loads(m)
            if isinstance(j,list):  # the CRM's own realtime client (vsn 2): just say ok
                if j[3]=='phx_join' or j[3]=='heartbeat':ws.send(json.dumps([j[0],j[1],j[2],'phx_reply',{'status':'ok','response':{}}]))
                return
            if j.get('event')=='phx_join':
                s.joined+=1;ws.send(json.dumps({'event':'phx_reply','topic':j['topic'],'ref':j['ref'],'payload':{'status':'ok','response':{}}}))
        ws.on_message(onmsg)
    def push(s):
        s.ws.send(json.dumps({'event':'postgres_changes','topic':'realtime:sg-main','ref':None,'payload':{'data':{'type':'UPDATE','table':'sg_guide_ping','record':{'id':'main','version':s.v,'saved_at':s.at,'saved_by':s.by}}}}))
    def someone_saves(s,term):
        s.hist.insert(0,{'id':300+s.v,'version':s.v,'saved_at':s.at,'saved_by':s.by,'changes':s.changes,'note':None,'data':s.data})
        s.data=s.mark(s.data,term);s.v+=1;s.by='other@example.com';s.at='2026-12-11T06:00:00+00:00'
    def attach(s,target):
        target.route('**/rest/v1/sg_guide?*',s.guide);target.route('**/rest/v1/sg_guide_history*',s.history)
        target.route('**/rest/v1/sg_guide_ping*',s.ping);target.route_web_socket('**/realtime/v1/websocket*',s.sock)

with sync_playwright() as p:
    b,_,_=launch(p)
    ctx0=b.new_context();pg0=ctx0.new_page();pg0.goto(SG);waitfor(pg0,"window.sgDebug")
    BASE=pg0.evaluate("JSON.parse(document.getElementById('guide-data').textContent)");ctx0.close()
    logs=[]
    def fresh(f,signed=True):
        ctx=b.new_context(viewport={'width':1300,'height':900});pg=ctx.new_page()
        pg.on('pageerror',lambda e: logs.append('PAGEERROR: '+str(e)))
        f.attach(pg)
        if signed:ctx.add_init_script("localStorage.setItem('sg-auth',%s)"%json.dumps(SESSION))
        pg.goto(SG);waitfor(pg,"window.sgDebug&&sgDebug.live.state==='live'")
        return ctx,pg

    # ---------- 1. readers: realtime and last updated
    f=Fake(BASE);ctx,pg=fresh(f,signed=False)
    check('Realtime joins on page load',waitfor(pg,"sgDebug.rt.up")and f.joined==1)
    pg.evaluate("document.querySelector('[data-state=\"QLD\"], #chips [data-c=\"QLD\"]') ? 0 : 0")
    pg.evaluate("(function(){var b=[].find.call(document.querySelectorAll('#chips button'),function(x){return /QLD|Queensland/.test(x.textContent)});b.click();})()")
    waitfor(pg,"!!document.querySelector('#panel .body')")
    upd=pg.evaluate("(document.querySelector('.supd')||{}).textContent||''")
    check('State shows last updated date to readers','Updated 9 Dec 2026' in upd,upd)
    check('Readers do not see who updated','@' not in upd,upd)
    pg.evaluate("(function(){var b=[].find.call(document.querySelectorAll('#chips button'),function(x){return /WA|Western/.test(x.textContent)});b.click();})()")
    check('State never changed shows no date',waitfor(pg,"!document.querySelector('.supd')",3000))
    g0=f.gets;pg.evaluate("sgDebug.onPing({id:'main',version:%d})"%f.v);pg.wait_for_timeout(500)
    check('Ping for the version already showing is ignored',f.gets==g0,(g0,f.gets))
    f.someone_saves('ZZTEST realtime term');f.push()
    check('Someone else saves: page picks it up without reload',waitfor(pg,"JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST realtime term')"))
    check('Footer shows the new saver','other@example.com' in status(pg),status(pg))
    check('Reader told it updated','latest copy' in toastt(pg),toastt(pg))
    # polling backup when realtime is down
    pg.evaluate("sgDebug.rt.up=false");f.someone_saves('ZZTEST polled term');pg.evaluate("sgDebug.poll()")
    check('Backup check picks up a save when realtime is down',waitfor(pg,"JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST polled term')"))
    ctx.close()

    # ---------- 2. autosave
    f=Fake(BASE);ctx,pg=fresh(f)
    pg.evaluate("sgDebug.setAuto(400,3000)")
    pg.click('#editBtn')
    check('Edit opens with a signed-in session',pg.evaluate("document.body.classList.contains('editing')"))
    check('Edit bar says changes go live as you type','few seconds' in pg.evaluate("document.querySelector('.editbar').textContent"))
    pg.wait_for_timeout(2000)
    check('No autosave when nothing changed',len(f.patches)==0,len(f.patches))
    pg.evaluate("(function(){sgDebug.getData().glossary.push({term:'ZZTEST auto 1',def:'x'});})()")
    check('Autosave sends the change while still editing',waitfor(pg,"sgDebug.live.version===6",6000) and pg.evaluate("document.body.classList.contains('editing')"))
    p1=f.patches[0]
    check('Autosave checks the version it loaded','version=eq.5' in p1['url'],p1['url'])
    check('Autosave uses the signed-in token',p1['auth']=='Bearer zztest-token')
    check('Autosave includes the edit','ZZTEST auto 1' in json.dumps(p1['body']['data']))
    check('Autosave tags the edit session',bool(p1['body'].get('edit_session')))
    check('Edit bar shows all changes live',waitfor(pg,"document.getElementById('sgAuto').textContent.includes('All changes live')"),pg.evaluate("document.getElementById('sgAuto').textContent"))
    pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST auto 2',def:'x'})")
    waitfor(pg,"sgDebug.live.version===7",6000)
    check('Second autosave keeps the same edit session',len(f.patches)==2 and f.patches[1]['body']['edit_session']==p1['body']['edit_session'])
    n=len(f.patches);pg.click('#editBtn');pg.wait_for_timeout(600)
    check('Done editing with nothing new sends no extra save',len(f.patches)==n,len(f.patches))
    check('Done editing says changes are live','are live' in toastt(pg),toastt(pg))
    pg.click('#editBtn');pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST auto 3',def:'x'})");waitfor(pg,"sgDebug.live.version===8",6000)
    check('New edit session after Done and back in',f.patches[-1]['body']['edit_session']!=p1['body']['edit_session'])
    # someone else saves mid-edit
    f.someone_saves('ZZTEST theirs');f.push()
    check('Mid-edit: notice shown',waitfor(pg,"!document.getElementById('sgNewer').hidden"))
    check('Mid-edit: content not swapped',not pg.evaluate("JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST theirs')"))
    check('Mid-edit: notice names who saved','other@example.com' in pg.evaluate("document.getElementById('sgNewer').textContent"))
    n=len(f.patches);pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST mine unsaved',def:'x'})");pg.wait_for_timeout(2500)
    check('Mid-edit: autosave paused, nothing overwritten',len(f.patches)==n,len(f.patches))
    check('Edit bar says autosave paused','paused' in pg.evaluate("document.getElementById('sgAuto').textContent"))
    pg.click('#sgTakeTheirs')
    check('Load their copy swaps their content in',waitfor(pg,"JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST theirs')"))
    check('My unsaved edits kept as older edits',pg.evaluate("(localStorage.getItem('tn-state-guide-older')||'').includes('ZZTEST mine unsaved')"))
    check('Still editing after loading theirs',pg.evaluate("document.body.classList.contains('editing')&&document.getElementById('sgNewer').hidden"))
    # save mine over theirs
    f.someone_saves('ZZTEST theirs 2');f.push();waitfor(pg,"!document.getElementById('sgNewer').hidden")
    pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST mine wins',def:'x'})")
    pg.click('#sgKeepMine')
    check('Save mine over theirs saves against their version',waitfor(pg,"document.getElementById('sgNewer').hidden&&sgDebug.live.by!==1",6000) and ('version=eq.%d'%(f.v-1)) in f.patches[-1]['url'] and 'ZZTEST mine wins' in json.dumps(f.patches[-1]['body']),f.patches[-1]['url'])
    # autosave hits a conflict without realtime
    f.conflict=True;pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST conflict',def:'x'})")
    check('Autosave conflict shows the notice instead of overwriting',waitfor(pg,"!document.getElementById('sgNewer').hidden",8000))
    check('Autosave conflict keeps my edits on screen',pg.evaluate("JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST conflict')"))
    f.conflict=False
    ctx.close()

    # ---------- 3. previous versions: list, view, restore
    f=Fake(BASE);ctx,pg=fresh(f)
    pg.click('#editBtn');pg.click('#verBtn')
    check('Versions list opens',waitfor(pg,"document.querySelectorAll('#verBody .ver').length===3"))
    txt=pg.evaluate("document.getElementById('verBody').innerText")
    check('Versions list loads with the signed-in token',any('guide_id=eq.main' in u and a=='Bearer zztest-token' for u,a in f.histgets))
    check('Versions list does not download every full copy',all('data' not in u.split('select=')[1].split('&')[0].split(',') for u,a in f.histgets if 'guide_id' in u))
    check('Current version marked live now','Live now' in txt)
    check('Shows who saved each version','old@example.com' in txt and 'other@example.com' in txt)
    check('Shows what changed (states and sections)','QLD FAQs, regions' in txt,txt[:300])
    check('Shows other sections changed','glossary' in txt)
    check('Oldest version says first live copy','First live copy' in txt)
    check('Current version has no restore button',pg.evaluate("!document.querySelector('.ver.cur [data-vrestore]')"))
    pg.evaluate("sgDebug.getData().glossary.push({term:'ZZTEST before view',def:'x'})")
    pg.click('[data-vview="101"]')
    check('View shows that version on the page',waitfor(pg,"JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST v4')"))
    check('Unsaved edits saved before viewing',any('ZZTEST before view' in json.dumps(x['body']) for x in f.patches))
    check('View banner says it is not live',"not live" in pg.evaluate("document.getElementById('sgView').textContent"))
    check('Editing paused while viewing',pg.evaluate("!document.body.classList.contains('editing')&&document.body.classList.contains('viewing')"))
    n=len(f.patches);pg.wait_for_timeout(2000)
    check('No autosave while viewing',len(f.patches)==n)
    pg.click('#sgViewBack')
    check('Back returns to the live copy and editing',waitfor(pg,"document.body.classList.contains('editing')&&!JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST v4')&&JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST before view')"))
    pg.click('#verBtn');waitfor(pg,"document.querySelectorAll('#verBody .ver').length>=3")
    pg.click('[data-vview="100"]');waitfor(pg,"!document.getElementById('sgView').hidden")
    v0=f.v;pg.click('#sgViewRestore')
    check('Restore from view saves it as a new version',waitfor(pg,"sgDebug.live.version===%d"%(v0+1)))
    last=f.patches[-1]
    check('Restore sends that version content','ZZTEST v3' in json.dumps(last['body']['data']))
    check('Restore checks the current version',('version=eq.%d'%v0) in last['url'])
    check('Restore leaves a note','Restored version 3' in (last['body'].get('note') or ''),last['body'].get('note'))
    check('After restore, page shows it and editing carries on',pg.evaluate("JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST v3')&&document.body.classList.contains('editing')&&document.getElementById('sgView').hidden"))
    check('Restore toast','Restored' in toastt(pg),toastt(pg))
    # one-click restore from the list
    pg.click('#verBtn');waitfor(pg,"document.querySelectorAll('#verBody [data-vrestore=\"101\"]').length===1")
    v0=f.v;pg.click('[data-vrestore="101"]')
    check('One-click restore from the list',waitfor(pg,"sgDebug.live.version===%d"%(v0+1)) and 'ZZTEST v4' in json.dumps(f.patches[-1]['body']['data']))
    check('List refreshes with the restore note',waitfor(pg,"document.getElementById('verBody').textContent.includes('Restored version 4')"))
    # restore blocked by someone else's save
    f.conflict=True;pg.click('[data-vrestore="100"]')
    check('Restore never overwrites a newer save',waitfor(pg,"document.getElementById('toast').textContent.includes('Not restored')"))
    f.conflict=False
    pg.click('#verX')
    check('Editor sees who last changed a state',pg.evaluate("(function(){var b=[].find.call(document.querySelectorAll('#chips button'),function(x){return /QLD|Queensland/.test(x.textContent)});b.click();return (document.querySelector('.supd')||{}).textContent||'';})()").find('by zztest@example.com')>-1)
    ctx.close()

    # ---------- 4. inside the CRM State Guide tab
    f=Fake(BASE);ctx=b.new_context(viewport={'width':1400,'height':900});pg=ctx.new_page()
    pg.on('pageerror',lambda e: logs.append('CRM PAGEERROR: '+str(e)));f.attach(ctx)
    login(pg);pg.evaluate("nav('stateguide')")
    fr=None
    for _ in range(40):
        fr=next((x for x in pg.frames if x.url.endswith('state-guide.html')),None)
        if fr and fr.evaluate("!!(window.sgDebug&&sgDebug.rt.up)"):break
        pg.wait_for_timeout(500)
    check('Guide inside the CRM tab joins realtime',fr is not None and fr.evaluate("sgDebug.rt.up"))
    f.someone_saves('ZZTEST crm tab term');f.push()
    ok=False
    for _ in range(20):
        if fr.evaluate("JSON.stringify(sgDebug.getData().glossary).includes('ZZTEST crm tab term')"):ok=True;break
        pg.wait_for_timeout(500)
    check('CRM tab picks up a save without reload',ok)
    ctx.close()

    errs=[l for l in logs if 'PAGEERROR' in l]
    check('No JS errors',not errs,errs[:3])
    print('\n%d/%d passed'%(sum(1 for _,ok in R if ok),len(R)))
    b.close()
