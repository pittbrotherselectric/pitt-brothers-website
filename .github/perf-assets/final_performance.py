"""Repeated laboratory samples of the exact final public candidate; no deployment."""
import asyncio,json,sys
from pathlib import Path
sys.path.insert(0,str(Path('.github/qa').resolve()))
import real_asset_qa as qa
OUT=Path('final-performance-evidence')
async def main():
 from playwright.async_api import async_playwright
 OUT.mkdir(exist_ok=False);results={'mode':'Laboratory only; exact local public assets; original fonts; analytics and intake blocked','samples':[],'fieldCoreWebVitals':None}
 try:
  async with async_playwright() as p:
   browser=await p.chromium.launch(headless=True)
   try:
    results['chromiumVersion']=browser.version
    for width in [390,1440]:
     for trial in range(3):
      records={'blocked':[],'fontResponses':[],'pageErrors':[]}
      c,page=await qa.context_for(browser,'http://127.0.0.1:4174',width,records)
      try:
       session=await c.new_cdp_session(page);await session.send('Network.enable');await session.send('Network.setCacheDisabled',{'cacheDisabled':True})
       if width==390:
        await session.send('Emulation.setCPUThrottlingRate',{'rate':4})
        await session.send('Network.emulateNetworkConditions',{'offline':False,'latency':150,'downloadThroughput':200000,'uploadThroughput':93750})
       trace=width==390 and trial==0
       if trace:await c.tracing.start(screenshots=True,snapshots=True,sources=False)
       await page.goto('http://127.0.0.1:4174/',wait_until='load',timeout=90000);await page.evaluate('async()=>await document.fonts.ready');await page.wait_for_timeout(3000)
       results['samples'].append({'width':width,'trial':trial+1,'profile':'cold context; cache disabled; 4x CPU, 150ms latency, 1.6Mbps' if width==390 else 'cold context; cache disabled; unthrottled desktop','metrics':await page.evaluate(qa.qa.MEASURE),'details':await page.evaluate(qa.MORE),'network':records})
       if trace:await c.tracing.stop(path=str(OUT/'mobile-load-trace.zip'))
      finally:await c.close()
   finally:await browser.close()
 finally:
  (OUT/'results.json').write_text(json.dumps(results,indent=2));print('Actual final-source laboratory samples:',len(results['samples']),flush=True)
if __name__=='__main__':asyncio.run(main())
