"""Independent precise keyboard visibility check of the pinned corrected candidate."""
import asyncio,json,sys
from pathlib import Path
sys.path.insert(0,str(Path('.github/qa').resolve()))
import real_asset_qa as supplied
OUT=Path('focus-evidence')
JS=r'''() => {
 const e=document.activeElement;if(!e||e===document.body)return {body:true};
 const rects=[...e.getClientRects()].filter(r=>r.width>0&&r.height>0).map(r=>{
   const left=Math.max(0,r.left),right=Math.min(innerWidth,r.right),top=Math.max(0,r.top),bottom=Math.min(innerHeight,r.bottom);
   const hit=right>left&&bottom>top?document.elementFromPoint((left+right)/2,(top+bottom)/2):null;
   return {x:r.x,y:r.y,width:r.width,height:r.height,uncovered:!!hit&&(hit===e||e.contains(hit)),cover:hit?{tag:hit.tagName,id:hit.id,class:typeof hit.className==='string'?hit.className:''}:null};
 });
 return {node:[...document.querySelectorAll('*')].indexOf(e),tag:e.tagName,id:e.id,label:(e.innerText||e.getAttribute('aria-label')||e.getAttribute('name')||'').slice(0,100),href:e.getAttribute('href'),rects,uncovered:rects.some(r=>r.uncovered),hiddenAncestor:!!e.closest('[hidden],[inert]'),outline:getComputedStyle(e).outlineStyle};
}'''
SETTLE=r'''async()=>{let last=scrollY,stable=0;for(let i=0;i<30;i++){await new Promise(requestAnimationFrame);if(Math.abs(scrollY-last)<.25)stable++;else stable=0;if(stable>=3)return;last=scrollY;}}'''
async def main():
 from playwright.async_api import async_playwright
 OUT.mkdir(exist_ok=False);results=[];records={'blocked':[],'fontResponses':[],'pageErrors':[]}
 try:
  async with async_playwright() as p:
   browser=await p.chromium.launch(headless=True)
   try:
    for width in [390,768,1440]:
     for path in ['/','/bookings']:
      c,page=await supplied.context_for(browser,'http://127.0.0.1:4174',width,records)
      try:
       await page.goto('http://127.0.0.1:4174'+path,wait_until='load');await supplied.settle(page);await supplied.decline_optional_tracking(page)
       key='home' if path=='/' else 'booking';await page.screenshot(path=str(OUT/f'{key}-{width}.png'),animations='disabled')
       row={'path':path,'width':width,'steps':[],'completedCycle':False,'menuEscapeFocus':None};results.append(row)
       first=None
       for i in range(180):
        await page.keyboard.press('Tab');await page.evaluate(SETTLE);s=await page.evaluate(JS);row['steps'].append(s)
        if first is None and not s.get('body'):first=s['node']
        elif len(row['steps'])>2 and not s.get('body') and s['node']==first:row['completedCycle']=True;break
        if not s.get('body') and (not s['uncovered'] or s['hiddenAncestor']):
         await page.screenshot(path=str(OUT/f'flag-{key}-{width}-{i}.png'),animations='disabled')
       menu=page.locator('.menu-toggle')
       if await menu.is_visible():
        await menu.click();await page.locator('.primary-nav a').first.focus();await page.keyboard.press('Escape')
        row['menuEscapeFocus']=await menu.evaluate('(e)=>document.activeElement===e')
       if path=='/':row['interactions']=await supplied.qa.home_interactions(page,6) if width<1200 else []
      finally:await c.close()
   finally:await browser.close()
 finally:
  (OUT/'results.json').write_text(json.dumps({'rows':results,'network':records,'method':'Individual text rectangles; wait for scroll to settle; decline optional tracking; no lead submissions'},indent=2))
  print(json.dumps([{'path':r['path'],'width':r['width'],'completedCycle':r['completedCycle'],'flags':sum(not s.get('body') and (not s['uncovered'] or s['hiddenAncestor']) for s in r['steps']),'menuEscapeFocus':r['menuEscapeFocus']} for r in results]),flush=True)
if __name__=='__main__':asyncio.run(main())
