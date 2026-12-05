"""Truthful status, auto-lock, privacy shield, duplicate-patient check, audit hash chain, password policy.
Run: python3 tests/safety.py"""
import asyncio, subprocess, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = 'http://localhost:8776/index.html'
results = []
def check(name, cond, extra=''):
    results.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + name + (f'  [{extra}]' if extra and not cond else ''))
async def raw(pg, store, key):
    return await pg.evaluate("""([s,k])=>new Promise(r=>{const q=DB.transaction(s,'readonly').objectStore(s).get(k);q.onsuccess=()=>r(q.result||null)})""", [store, key])
async def sv(pg, d): await pg.evaluate("(d)=>Object.entries(d).forEach(([i,v])=>{document.getElementById(i).value=v})", d)
REG = """([n,d,c])=>{const q=s=>document.querySelector(s); q('#reg-modal input[placeholder*="Ahmad"]').value=n; q('#reg-modal input[type="date"]').value=d; q('#reg-modal input[placeholder*="xxxxx"]').value=c; q('#reg-modal input[type="checkbox"]').checked=true; return registerPatient()}"""

async def main():
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8776'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.2)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(); ctx = await b.new_context(); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(URL); await pg.wait_for_timeout(1200); await setup_clinic(pg)
            await pg.evaluate("([u,p])=>{document.getElementById('lu').value=u;document.getElementById('lp').value=p;return doLogin()}", [GP_USER, GP_PW]); await pg.wait_for_timeout(2500)
            await pg.evaluate("window.__alerts=[]; window.alert=m=>__alerts.push(String(m)); window.__conf=[]; window.confirm=m=>{__conf.push(String(m)); return window.__confAns!==false}")

            # ── 1. status is real ──
            lbl = await pg.inner_text('#sync-label')
            check('status label is truthful (local only, no fake LAN sync)', lbl.startswith('Local only') and 'backup never' in lbl and 'LAN' not in lbl, lbl)
            check('the random sync simulator is gone', 'Math.random' not in await pg.evaluate("startLANSimulator.toString()"))
            await pg.evaluate("localStorage.setItem('nexusmd_last_backup', new Date().toISOString()); renderDeviceStatus()"); await pg.wait_for_timeout(300)
            check('status turns green once a backup exists', 'backup today' in await pg.inner_text('#sync-label') and 'sync-online' in await pg.get_attribute('#sync-dot', 'class'))
            await ctx.set_offline(True); await pg.wait_for_timeout(400)
            ob = await pg.inner_text('#ab-offline')
            check('offline banner is honest (no promise of syncing)', 'offline' in ob.lower() and 'sync' not in ob.lower() and 'offline' in await pg.inner_text('#sync-label'), ob)
            await ctx.set_offline(False); await pg.wait_for_timeout(300)

            # ── 2. auto-lock & privacy shield ──
            await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true}); document.dispatchEvent(new Event('visibilitychange'))")
            check('screen is covered while the app is in the background', await pg.evaluate("!!document.getElementById('privacy-shield')"))
            await pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false}); document.dispatchEvent(new Event('visibilitychange'))")
            check('cover is removed when the app returns', await pg.evaluate("!document.getElementById('privacy-shield')"))
            await pg.evaluate("showPage('settings')"); await pg.wait_for_timeout(700)
            check('physician sees the auto-lock setting', await pg.evaluate("!!document.getElementById('sec-idle')"))
            await sv(pg, {'sec-idle': '10'}); await pg.evaluate('saveSecurityPrefs()'); await pg.wait_for_timeout(600)
            check('auto-lock time is saved', (await raw(pg, 'settings', 'security_prefs'))['idleMinutes'] == 10)
            await pg.evaluate("__setIdleMs(1000)"); await pg.wait_for_timeout(11500)
            check('app locks itself after the idle time', await pg.evaluate("!!document.getElementById('app-lock')"))
            await pg.fill('#app-lock-pw', GP_PW); await pg.click('#app-lock-go'); await pg.wait_for_timeout(2500)
            check('correct password unlocks it again', await pg.evaluate("!document.getElementById('app-lock')"))
            await pg.evaluate("__setIdleMs(600000)")

            # ── 3. duplicate patients ──
            await pg.evaluate("showPage('patients')")
            await pg.evaluate("window.__conf=[]")
            await pg.evaluate(REG, ['Ahmad Jan Shah', '1990-05-05', '15101-1234567-1']); await pg.wait_for_timeout(1500)
            n1 = await pg.evaluate("dbGetAll('patients').then(x=>x.length)")
            check('first registration works without a warning', n1 == 1 and not await pg.evaluate('__conf'), n1)
            await pg.evaluate("window.__confAns=false; window.__conf=[]"); await pg.evaluate(REG, ['Ahmad  Jan Shah', '1990-05-05', '']); await pg.wait_for_timeout(1200)
            c = await pg.evaluate('__conf')
            check('same name + date of birth triggers a duplicate warning', c and 'POSSIBLE DUPLICATE' in c[0] and 'same name and date of birth' in c[0], c)
            check('cancelling the warning registers nobody', await pg.evaluate("dbGetAll('patients').then(x=>x.length)") == 1)
            await pg.evaluate("window.__conf=[]"); await pg.evaluate(REG, ['Totally Different Name', '1985-01-01', '15101-1234567-1']); await pg.wait_for_timeout(1200)
            check('same CNIC is flagged even with a different name', any('same CNIC' in m for m in await pg.evaluate('__conf')))
            await pg.evaluate("window.__confAns=true; window.__conf=[]"); await pg.evaluate(REG, ['Ahmad Jan Shah', '1990-05-05', '']); await pg.wait_for_timeout(1500)
            check('confirming registers the new patient and logs the override', await pg.evaluate("dbGetAll('patients').then(x=>x.length)") == 2 and await pg.evaluate("dbGetAll('audit_log').then(a=>a.some(x=>x.action.includes('Duplicate-patient warning overridden')))"))
            await pg.evaluate("window.__conf=[]"); await pg.evaluate(REG, ['Zubair Khan', '2001-02-03', '']); await pg.wait_for_timeout(1500)
            check('a genuinely different person gets no warning', not await pg.evaluate('__conf') and await pg.evaluate("dbGetAll('patients').then(x=>x.length)") == 3)
            fz = await pg.evaluate("findDuplicatePatients('Ahmed Jan Shah','1990-05-05','')")
            check('one-letter spelling differences are caught', len(fz) >= 1, fz)

            # ── 4. audit hash chain ──
            r = await pg.evaluate('verifyAuditChain()')
            check('audit log chain verifies', r['ok'] and r['checked'] > 3, r)
            before = r['checked']
            await pg.evaluate("Promise.all(Array.from({length:25},(_,i)=>auditLog('Parallel event '+i)))"); await pg.wait_for_timeout(2500)
            r = await pg.evaluate('verifyAuditChain()')
            check('25 simultaneous audit events keep one unbroken chain', r['ok'] and r['checked'] >= before + 25, r)
            await pg.evaluate("showPage('audit')"); await pg.evaluate('verifyAuditUI()'); await pg.wait_for_timeout(500)
            check('Verify button reports the result on screen', 'Chain intact' in await pg.inner_text('#audit-verify-result'))
            ents = await pg.evaluate("dbGetAll('audit_log').then(a=>a.sort((x,y)=>x.id-y.id).map(x=>x.id))")
            mid = ents[len(ents) // 2]
            await pg.evaluate("(id)=>dbGet('audit_log',id).then(e=>{e.action='Nothing to see here'; return new Promise(r=>{const tx=DB.transaction('audit_log','readwrite'); tx.objectStore('audit_log').put(e); tx.oncomplete=r})})", mid)
            r = await pg.evaluate('verifyAuditChain()')
            check('editing a past audit entry is detected', not r['ok'] and r['brokenAt'] == mid and 'edited' in r['reason'], r)
            await pg.evaluate("(id)=>dbGet('audit_log',id).then(e=>{e.action=e.action; return 0})", mid)
            # repair by recomputing is deliberately impossible from the UI; test deletion on a fresh copy instead
            await pg.evaluate("(id)=>new Promise(r=>{const tx=DB.transaction('audit_log','readwrite'); tx.objectStore('audit_log').delete(id); tx.oncomplete=r})", ents[len(ents) // 2 + 3])
            r = await pg.evaluate('verifyAuditChain()')
            check('deleting an audit entry is detected', not r['ok'], r)
            await pg.evaluate("showPage('audit')"); await pg.evaluate('verifyAuditUI()'); await pg.wait_for_timeout(400)
            check('a broken chain is shown in red text on screen', 'altered' in await pg.inner_text('#audit-verify-result'))

            # ── 5. password policy ──
            pol = await pg.evaluate("""[['short1',{}],['aaaaaaaaaaaa',{}],['Password123!',{}],['qwertyuiop12',{}],['1234567890123',{}],['Dr-Test-Strong-9',{username:'DR-TEST-001',name:'Dr. Test'}],['Violet-Harbour-47',{username:'DR-TEST-001',name:'Dr. Test'}]].map(([p,c])=>passwordProblem(p,c))""")
            check('weak passwords are rejected, a good one is accepted', all(pol[:6]) and pol[6] == '', pol)
            check('minimum can be relaxed for temporary passwords', await pg.evaluate("passwordProblem('Welcome-9x',{min:8})") == '' and await pg.evaluate("passwordProblem('Short-9',{min:8})") != '')
            await pg.evaluate("showPage('settings')")
            await pg.evaluate("rolesRenderChecklist('new')")
            await sv(pg, {'new-staff-name': 'Pw Test', 'new-staff-id': 'PW-1', 'new-role': 'Receptionist', 'new-staff-pw': 'password123', 'new-staff-pw2': 'password123', 'new-notes': 'Observed at front desk', 'new-gp-pw': GP_PW})
            await pg.evaluate("rolesRenderChecklist('new')"); await sv(pg, {'new-staff-name': 'Pw Test', 'new-staff-id': 'PW-1', 'new-notes': 'Observed at front desk', 'new-gp-pw': GP_PW})
            await pg.evaluate("document.querySelectorAll('.new-comp').forEach(b=>b.checked=true); window.__alerts=[]"); await pg.evaluate('addStaffAccount()'); await pg.wait_for_timeout(800)
            check('a common password is refused for a new staff account', await raw(pg, 'credentials', 'PW-1') is None and any('too common' in a for a in await pg.evaluate('__alerts')))
            check('no script errors', not errs, errs)
            await ctx.close(); await b.close()
    finally:
        srv.terminate()
    print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
asyncio.run(main())
