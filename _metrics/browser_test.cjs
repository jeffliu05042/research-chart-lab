// Install Playwright outside the public Pages tree. No network traffic leaves this test.
'use strict';
const { chromium }=require('playwright');
const { spawn, execFileSync }=require('node:child_process');
const { readFileSync, mkdtempSync, rmSync }=require('node:fs');
const { tmpdir }=require('node:os');
const { join }=require('node:path');
const { once }=require('node:events');
const assert=require('node:assert/strict');
const temp=mkdtempSync(join(tmpdir(),'lab-test-'));
const html=readFileSync(join(__dirname,'..','index.html'),'utf8');
const pageUrl='https://jeffliu05042.github.io/research-chart-lab/';
const target='https://huatudlc.online/chart-lab/v1/event';
const py=process.env.PYTHON || 'python3';
const runner=join(__dirname,'collector.py'), db=join(temp,'db.sqlite');
const aggregate=()=>JSON.parse(execFileSync(py,['-B',runner,'report','--db',db],{encoding:'utf8'}));
const stub=spawn(py,['-B','-u','-c',[
  'import sys, collector as c',
  's=c.LoopbackServer(("127.0.0.1",0),c.Collector)',
  's.last_prune=None',
  's.db=c.connect(sys.argv[1])',
  'print(s.server_port)',
  's.serve_forever()'
].join('\n'),db],{cwd:__dirname,stdio:['ignore','pipe','inherit']});
const clean=s=>s.trim().split('\n').map(l=>l.split('\t').map(n=>Number(n).toFixed(2)).join('，')).join('\n');
const errors=[], seen=[], apiFailures=[];
let block=false;
async function run(browser,port){
  const ctx=await browser.newContext({viewport:{width:390,height:860},serviceWorkers:'block'});
  await ctx.route('**/*',async route=>{
    const req=route.request();
    if(req.url().startsWith(pageUrl))return route.fulfill({contentType:'text/html',body:html});
    if(req.url().startsWith('https://github.com/jeffliu05042/research-chart-lab/issues/1'))return route.fulfill({body:'test'});
    if(req.url()!==target){errors.push('Unexpected: '+req.url());return route.abort()}
    if(block)return route.abort();
    try{
      const h=req.headers(),body=req.postData(), ev=JSON.parse(body);
      assert.equal(req.method(),'POST');
      assert.equal(h.origin,new URL(pageUrl).origin);
      assert.equal(h.referer,undefined);
      assert.equal(h.cookie,undefined);
      assert.equal(/98765|54421|private|secret|https|[\t\n]/.test(body),false);
      assert.deepEqual(Object.keys(ev).sort(),['action','channel','id']);
      assert.match(ev.id,/^[a-f0-9]{32}$/);
      const resp=await fetch('http://127.0.0.1:'+port+new URL(target).pathname,{
        method:'POST',headers:{Origin:h.origin,'Content-Type':h['content-type']},body
      });
      assert.equal(resp.status,204);
      assert.equal(resp.headers.get('access-control-allow-origin'),h.origin);
      seen.push(ev);return route.fulfill({status:204,headers:{'access-control-allow-origin':h.origin}});
    }catch(e){errors.push(String(e));return route.abort()}
  });
  const page=await ctx.newPage();page.setDefaultTimeout(4000);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error'&&!block)apiFailures.push(m.text().slice(0,120))});
  const ready=async fn=>{
    for(let i=0;i<90&&!fn();i++){
      if(errors.length)throw Error(errors.join(';'));
      await new Promise(resolve=>setTimeout(resolve,30));
    }
    assert.ok(fn(),JSON.stringify({actions:seen.map(e=>e.action),apiFailures,errors}));
  };
  await page.goto(pageUrl+'?src=x&extra=secret',{referer:'https://www.zhihu.com/pin/private'});
  await ready(()=>seen.length===1);
  const firstId=seen[0].id;
  assert.equal(seen[0].channel,'x');
  await page.click('#second');await page.click('#first');await page.click('#second');
  await page.click('#try summary');
  await ready(()=>seen.length===3);
  assert.deepEqual(seen.map(e=>e.action).sort(),['demo','opened','visit']);
  const sample=await page.inputValue('#paste');
  for(const v of [sample,clean(sample),'1 2 3','not a table',sample.replace('422','-1'),Array(10).fill('1,,2,3').join('\n')]){
    await page.fill('#paste',v);await page.click('#apply');
  }
  await page.waitForLoadState('networkidle');
  assert.equal(seen.length,3);
  await page.fill('#paste',sample.replace('422','98765.01'));
  await page.click('#apply');await page.click('#apply');
  await ready(()=>seen.some(e=>e.action==='used'));
  assert.equal(seen.length,4);
  const opened=ctx.waitForEvent('page');
  await page.click('.cta a[href*="github.com"]');
  await (await opened).close();
  await ready(()=>seen.some(e=>e.action==='cta'));
  await page.reload();await ready(()=>seen.length>=6);
  assert.equal(seen.at(-1).id,firstId);
  assert.deepEqual(aggregate().periods[0].total,{visitors:1,demo:1,opened:1,used:1,cta:1});
  await page.goto(pageUrl,{referer:'https://www.xueqiu.com/3159564493/421381673'});
  await ready(()=>seen.some(e=>e.channel==='xueqiu'));
  await page.goto(pageUrl+'?src=qa');
  await ready(()=>seen.some(e=>e.channel==='qa'));
  let report=aggregate();
  assert.equal(report.qa_today.visitors,1);
  assert.equal(report.periods[0].total.visitors,1);
  assert.equal(report.periods[0].channels.reduce((n,row)=>n+row.visitors,0),2);
  const cases=[
    ['?utm_source=zhihu','https://t.co/link','zhihu'],
    ['?src=UNKNOWN','https://github.com/ruanyf/weekly/issues/15182#abc','weekly'],
    ['','https://github.com/Barca0412/Introduction-to-Quantitative-Finance/issues/96','quant'],
    ['','https://github.com/','github'],['','https://t.co/','x'],
    ['','https://link.zhihu.com/?next=secret','zhihu'],
    ['','https://xueqiu.com.example.org','other'],['','', 'direct'],
    ['','https://www.outbring.lol/','outbring'],['?src=7hcn','','7hcn']
  ];
  for(const tag of ['x','zhihu','xueqiu','outbring','weekly','quant','github','7hcn','sspai','jisilu','wechat','qa']){
    cases.push(['?src='+tag,'https://test.invalid/',tag]);
  }
  for(const [query,ref,channel] of cases){
    assert.equal(await page.evaluate(([url,ref])=>channelOf(url,ref),[pageUrl+query,ref]),channel);
  }
  const before=seen.length;
  await page.click('#tracking');await page.reload();await page.click('#second');await page.waitForLoadState('networkidle');
  assert.equal(seen.length,before);
  await page.click('#tracking');await ready(()=>seen.length>before);
  assert.notEqual(seen.at(-1).id,firstId);
  await page.waitForLoadState('networkidle');
  assert.deepEqual(apiFailures,[]);
  block=true;
  await page.goto(pageUrl+'?src=weekly');await page.click('#try summary');
  await page.fill('#paste',sample.replace('422','54421'));await page.click('#apply');
  assert.match(await page.textContent('#result'),/已在本页计算/);
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  await page.waitForLoadState('networkidle');
  block=false;
  await page.evaluate(()=>window.dispatchEvent(new Event('online')));
  await ready(()=>seen.some(e=>e.channel==='weekly'&&e.action==='used'));
  await page.waitForLoadState('networkidle');
  assert.equal(aggregate().periods[0].channels.find(row=>row.channel==='weekly').used,1);
  const old=seen.length;
  await page.addInitScript(()=>Object.defineProperty(navigator,'globalPrivacyControl',{value:true}));
  await page.reload();await page.click('#second');await page.waitForLoadState('networkidle');assert.equal(seen.length,old);
  assert.deepEqual(errors,[]);
  console.log('PASS: real browser → isolated HTTP → temporary SQLite → report, 22 source cases, privacy & failures');
  await ctx.close();
}
(async()=>{
  let browser;
  try{
    const [buf]=await once(stub.stdout,'data');
    browser=await chromium.launch({headless:true});
    await run(browser,Number(buf.toString().trim()));
  }finally{
    if(browser)await browser.close();
    if(stub.exitCode===null){const done=once(stub,'exit');stub.kill();await done}
    rmSync(temp,{recursive:true,force:true});
  }
})().catch(e=>{console.error(e);process.exitCode=1});
