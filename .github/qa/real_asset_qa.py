"""Extend the supplied local-only QA harness with original fonts and repeated lab samples.

No intake, analytics, external navigation, lead submission, or deployment access.
"""
import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path('qa-input')
OUT = Path('real-asset-evidence')
spec = importlib.util.spec_from_file_location('pbe_existing_qa', ROOT/'run_browser_qa.py')
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
WIDTHS = qa.WIDTHS
PAGES = ['/', '/services.html', '/service-areas.html', '/areas/farragut.html',
         '/guides/electrical-outlet-repair-knoxville.html', '/help-center.html',
         '/projects.html', '/reviews.html', '/bookings']
MORE = r'''() => {
 const visible=e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'};
 const box=e=>{let r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}};
 const arrows=[...document.querySelectorAll('a span[aria-hidden="true"]')].filter(e=>e.textContent.includes('↗')&&visible(e)).map(e=>({text:e.textContent,parent:e.closest('a').innerText,href:e.closest('a').getAttribute('href'),box:box(e),font:getComputedStyle(e).fontFamily}));
 const footerLinks=[...document.querySelectorAll('footer .pbe-social-nav a,footer .pbe-profile-nav a')].map(e=>({text:e.textContent,href:e.getAttribute('href'),box:box(e),visible:visible(e)}));
 return {fontsReady:document.fonts.status,manropeAvailable:document.fonts.check('16px Manrope'),serifAvailable:document.fonts.check('16px "DM Serif Display"'),arrows,footerLinks,longTasks:window.__pbeLongTasks||[]};
}'''

def allowed_font(url):
    p=urlsplit(url)
    return p.scheme=='https' and ((p.hostname=='fonts.googleapis.com' and p.path=='/css2')
                                 or (p.hostname=='fonts.gstatic.com' and p.path.startswith('/s/')))

async def context_for(browser, origin, width, records):
    c=await browser.new_context(viewport={'width':width,'height':850 if width<768 else 900},
                               device_scale_factor=1,service_workers='block',reduced_motion='reduce')
    async def restrict(route):
        r=route.request
        if qa.permitted(r.url,r.method,origin) or (r.method=='GET' and allowed_font(r.url)):
            await route.continue_()
        else:
            records['blocked'].append({'method':r.method,'host':urlsplit(r.url).hostname,'path':urlsplit(r.url).path})
            await route.abort()
    await c.route('**/*',restrict)
    await c.add_init_script('('+qa.INIT+')()')
    await c.add_init_script("window.__pbeLongTasks=[];try{new PerformanceObserver(l=>l.getEntries().forEach(e=>window.__pbeLongTasks.push({startTime:e.startTime,duration:e.duration}))).observe({type:'longtask',buffered:true});}catch{}")
    page=await c.new_page()
    page.set_default_timeout(10000)
    page.on('pageerror',lambda e:records['pageErrors'].append(str(e)))
    page.on('response',lambda r:records['fontResponses'].append({'url':r.url,'status':r.status}) if allowed_font(r.url) else None)
    return c,page

async def settle(page):
    await page.evaluate('async()=>{await document.fonts.ready;for(const i of document.images)i.loading="eager";await Promise.allSettled([...document.images].map(i=>i.decode()));}')
    await page.wait_for_timeout(300)

async def decline_optional_tracking(page):
    button=page.get_by_role('button',name='Decline optional tracking',exact=True)
    if await button.count() and await button.is_visible():
        await button.click()

async def platform_fonts(page):
    cdp=await page.context.new_cdp_session(page)
    try:
        await cdp.send('DOM.enable');await cdp.send('CSS.enable')
        doc=await cdp.send('DOM.getDocument')
        result={}
        for selector in ['.nav-cta span','.hero-actions .btn-lime span']:
            node=await cdp.send('DOM.querySelector',{'nodeId':doc['root']['nodeId'],'selector':selector})
            if node.get('nodeId'):
                result[selector]=await cdp.send('CSS.getPlatformFontsForNode',{'nodeId':node['nodeId']})
        return result
    finally:
        await cdp.detach()

async def keyboard_walk(page):
    """Tab through controls without activating links or submitting anything."""
    sequence=[]
    for step in range(160):
        await page.keyboard.press('Tab')
        state=await page.evaluate('''() => {
          const e=document.activeElement;if(!e||e===document.body)return {body:true};
          const s=getComputedStyle(e),r=e.getBoundingClientRect();
          const top=document.elementFromPoint(Math.max(0,Math.min(innerWidth-1,r.x+r.width/2)),Math.max(0,Math.min(innerHeight-1,r.y+r.height/2)));
          return {tag:e.tagName,id:e.id,label:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('name')||'').slice(0,90),href:e.getAttribute('href'),visible:r.width>0&&r.height>0&&s.visibility!=='hidden',outline:s.outlineStyle,outlineWidth:s.outlineWidth,centerUncovered:top===e||e.contains(top),x:r.x,y:r.y,width:r.width,height:r.height};
        }''')
        sequence.append(state)
        if len(sequence)>2 and state==sequence[0]:
            return {'completedCycle':True,'steps':sequence}
    return {'completedCycle':False,'steps':sequence}

async def main():
    from playwright.async_api import async_playwright
    OUT.mkdir(exist_ok=False)
    axe=Path(sys.argv[1]).read_text()
    all_results={'mode':'Exact public assets; original Google fonts allowed; all other external requests blocked; laboratory data only',
                 'fieldCoreWebVitals':None,'renders':[],'accessibility':[],'interactions':[],'keyboard':[],'performance':[],'network':{}}
    try:
        async with async_playwright() as p:
            browser=await p.chromium.launch(headless=True)
            try:
                all_results['chromiumVersion']=browser.version
                for label,origin in [('baseline','http://127.0.0.1:4173'),('candidate','http://127.0.0.1:4174')]:
                    records={'blocked':[],'fontResponses':[],'pageErrors':[]};all_results['network'][label]=records
                    c,page=await context_for(browser,origin,390,records)
                    try:
                        for path in PAGES:
                            for width in WIDTHS if path=='/' else [390,768,1440]:
                                await page.set_viewport_size({'width':width,'height':850 if width<768 else 900})
                                response=await page.goto(origin+path,wait_until='load');await settle(page)
                                await decline_optional_tracking(page)
                                key=(path.strip('/') or 'home').replace('/','-').replace('.html','')
                                directory=OUT/label;directory.mkdir(exist_ok=True)
                                screenshot=directory/f'{key}-{width}.png'
                                await page.screenshot(path=str(screenshot),full_page=True,animations='disabled')
                                row={'release':label,'path':path,'width':width,'status':response.status,'screenshot':str(screenshot.relative_to(OUT)),
                                     'layout':await page.evaluate(qa.MEASURE),'details':await page.evaluate(MORE)}
                                if path=='/' and width in [390,1440]:
                                    row['arrowPlatformFonts']=await platform_fonts(page)
                                    for name,selector in [('footer','footer'),('hero-cta','.hero-actions .btn-lime')]:
                                        await page.locator(selector).first.screenshot(path=str(directory/f'{name}-{width}.png'),animations='disabled')
                                    await page.locator('footer').scroll_into_view_if_needed()
                                    await page.evaluate("() => {const f=document.querySelector('footer'),h=document.querySelector('.site-header');window.scrollTo(0,f.getBoundingClientRect().top+scrollY-(h?.getBoundingClientRect().height||0)-20);}")
                                    await page.screenshot(path=str(directory/f'footer-visible-{width}.png'),animations='disabled')
                                all_results['renders'].append(row)
                                if width in [390,1440] and path in ['/','/services.html','/help-center.html','/bookings']:
                                    await page.add_script_tag(content=axe)
                                    audit=await page.evaluate('async()=>await axe.run()')
                                    file=directory/f'axe-{key}-{width}.json';file.write_text(json.dumps(audit,indent=2))
                                    all_results['accessibility'].append({'release':label,'path':path,'width':width,'violations':len(audit['violations']),'file':str(file.relative_to(OUT))})
                        await page.set_viewport_size({'width':390,'height':850})
                        await page.goto(origin+'/',wait_until='load');await settle(page)
                        all_results['interactions'].append({'release':label,'tests':await qa.home_interactions(page,5 if label=='baseline' else 6)})
                        for path in ['/','/bookings']:
                            await page.goto(origin+path,wait_until='load');await settle(page)
                            await decline_optional_tracking(page)
                            all_results['keyboard'].append({'release':label,'path':path,'width':390,'walk':await keyboard_walk(page)})
                    finally:
                        await c.close()
                for width in [390,1440]:
                    for trial in range(3):
                        for label,origin in [('baseline','http://127.0.0.1:4173'),('candidate','http://127.0.0.1:4174')]:
                            records={'blocked':[],'fontResponses':[],'pageErrors':[]}
                            c,page=await context_for(browser,origin,width,records)
                            try:
                                session=await c.new_cdp_session(page)
                                await session.send('Network.enable')
                                await session.send('Network.setCacheDisabled',{'cacheDisabled':True})
                                if width==390:
                                    await session.send('Emulation.setCPUThrottlingRate',{'rate':4})
                                    await session.send('Network.emulateNetworkConditions',{'offline':False,'latency':150,'downloadThroughput':200000,'uploadThroughput':93750})
                                await page.goto(origin+'/',wait_until='load',timeout=90000)
                                await page.evaluate('async()=>await document.fonts.ready')
                                await page.wait_for_timeout(3000)
                                all_results['performance'].append({'release':label,'width':width,'trial':trial+1,'profile':'cold context; cache disabled; 4x CPU, 150ms latency, 1.6Mbps' if width==390 else 'cold context; cache disabled; unthrottled desktop',
                                    'sampleWindow':'three seconds after load/fonts ready','metrics':await page.evaluate(qa.MEASURE),'details':await page.evaluate(MORE),'network':records})
                            finally:
                                await c.close()
            finally:
                await browser.close()
    finally:
        (OUT/'results.json').write_text(json.dumps(all_results,indent=2))
        print('Actual real-asset renders:',len(all_results['renders']),'accessibility audits:',len(all_results['accessibility']),'lab samples:',len(all_results['performance']),flush=True)

if __name__=='__main__':
    asyncio.run(main())
