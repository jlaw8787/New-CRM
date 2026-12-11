import os
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8765/index.html'
def launch(p):
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,
        proxy={'server':os.environ.get('HTTPS_PROXY','http://127.0.0.1:34321'),'bypass':'127.0.0.1,localhost'},
        args=['--no-sandbox'])
    pg=b.new_page(viewport={'width':1400,'height':900})
    # Tests read live data. Never let the date sweep write to it.
    pg.add_init_script("window.CC_NO_SWEEP=true;")
    logs=[]
    pg.on('console',lambda m: logs.append(m.type+': '+m.text))
    pg.on('pageerror',lambda e: logs.append('PAGEERROR: '+str(e)))
    return b,pg,logs
def login(pg,role='ops'):
    pg.goto(URL)
    pg.wait_for_function("typeof users!=='undefined' && users.length>0 && !!document.getElementById('l-sel')",timeout=60000)
    uid=pg.evaluate("(function(){var u=users.find(function(x){return x.role===%r;})||users[0];return u.id;})()"%role)
    pg.evaluate("(function(id){var u=users.find(function(x){return x.id===id;});completeLogin(u);})(%d)"%uid)
    pg.wait_for_timeout(1500)
    return uid
def toast(pg):
    return pg.evaluate("(function(){var t=document.getElementById('toast');return t.style.display!=='none'?t.textContent:''})()")
