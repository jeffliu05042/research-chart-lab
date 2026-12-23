// Public case, monthly chart download and contact navigation, all requests isolated.
'use strict';
const {chromium}=require('playwright');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const base='https://jeffliu05042.github.io/research-chart-lab/';
const source=path=>readFileSync(join(__dirname,'..',path));
(async()=>{
 const browser=await chromium.launch();
 try{
  for(const width of [320,390,780,1280]){
   const context=await browser.newContext({viewport:{width,height:835},permissions:['clipboard-read','clipboard-write']});
   const problems=[],events=[];
   await context.route('**/*',route=>{
    const req=route.request(), url=req.url();
    if(url.startsWith(base+'?'))return route.fulfill({contentType:'text/html',body:source('index.html')});
    if(url===base+'samples/steel-inventory-yoy.png')return route.fulfill({contentType:'image/png',body:source('samples/steel-inventory-yoy.png')});
    if(url==='https://huatudlc.online/chart-lab/v1/event'){
     events.push(JSON.parse(req.postData()).action);
     return route.fulfill({status:204,headers:{'Access-Control-Allow-Origin':new URL(base).origin}});
    }
    problems.push(url);return route.abort();
   });
   const page=await context.newPage();
   page.setDefaultTimeout(4000);
   page.on('pageerror',err=>problems.push(err.message));
   await page.goto(base+'?src=zhihu#ai');
   await page.waitForFunction(()=>document.getElementById('proof').naturalWidth===2220);
   assert.ok(await page.isVisible('#case-study'));
   assert.equal(await page.isVisible('#worksheet'),false);
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.match(await page.locator('a[download]').first().getAttribute('href'),/steel-inventory-demo.xlsx$/);
   await page.click('#copy-prompt');
   await page.getByText('已复制',{exact:true}).waitFor();
   assert.match(await page.evaluate(()=>navigator.clipboard.readText()),/模拟 Excel/);
   await page.click('#case-study .bridge');await page.locator('#worksheet').waitFor();
   assert.ok(await page.isVisible('#q-spot'));
   await page.click('#second');
   assert.equal(await page.innerText('#stock .kpi b'),'398');
   await page.click('#ai-tab');await page.locator('#case-study').waitFor();
   await page.click('.ask-tab');
   assert.ok(await page.isVisible('#case-study'));
   assert.equal(await page.locator('#ask a').first().getAttribute('href'),'https://www.zhihu.com/pin/2117284113803695465');
   assert.equal(await page.locator('#kit').getAttribute('href'),'https://github.com/jeffliu05042/research-chart-lab/releases/download/v1.2.1/Dashboard-Graph-Starter.zip');
   assert.deepEqual(problems,[]);
   assert.deepEqual(events,['visit','demo']);
   if(process.env.CASE_SCREENSHOT&&width===1280){
    await page.click('#ai-tab');await page.evaluate(()=>window.scrollTo(0,0));
    await page.screenshot({path:process.env.CASE_SCREENSHOT});
   }
   console.log('PASS chart, copy, worksheet, channel reply, '+width+'px');
   if(width===390){
    for(const [src,prefix,weekly,monthly] of [
     ['zhihu','https://www.zhihu.com/pin/','2116916974240514713','2117284113803695465'],
     ['x','https://x.com/jeffl0504/status/','2133463801207099810','2133830945396633783'],
     ['xueqiu','https://www.xueqiu.com/3159564493/','421381673','421531433']
    ]){
     for(const ai of [true,false]){
      await page.goto(base+'?src='+src+(ai?'#ai':''));
      await page.click(ai?'#weekly-tab':'#ai-tab');
      await page.click('.ask-tab');
      assert.deepEqual(await page.locator('#ask a').evaluateAll(links=>links.map(link=>link.href)),
       [prefix+(ai?monthly:weekly),'https://github.com/jeffliu05042/research-chart-lab/issues/1']);
     }
    }
    await page.goto(base+'?src=github#ai');
    assert.equal(await page.locator('#ask a').count(),1);
    assert.deepEqual(problems,[]);
    console.log('PASS 6 discussion paths and GitHub fallback');
   }
   await context.close();
  }
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
