// Capture an unaltered paragraph plus its context. No login state. The companion
// verifies paint, visibility and line breaks before any highlight is drawn.
'use strict';
const fs=require('node:fs'), path=require('node:path'), crypto=require('node:crypto');
const {chromium}=require('playwright');
const roots=require('../roots.json');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
async function run(){
  const [url,selector,phrase,out,archive]=process.argv.slice(2);
  if(!out || !phrase?.trim() || !selector) throw Error('screen.cjs URL CSS选择器 唯一短语 新目录 [本地公开网页存档]');
  const address=new URL(url);
  if(!['http:','https:'].includes(address.protocol)||address.username||address.password) throw Error('只接受无凭据的公开网页');
  const target=path.resolve(out), lib=path.resolve(process.env.KV_COMPANION||roots.companion);
  if(fs.existsSync(target))throw Error('目录已存在，请用新版本名，防止误用旧截图');
  const {capture}=require(path.join(lib,'tools','evidence.cjs'));
  const browser=await chromium.launch({headless:true});
  try{
    const page=await browser.newPage({viewport:{width:Number(process.env.EV_WIDTH||1440),height:1050},deviceScaleFactor:Number(process.env.EV_SCALE||2),acceptDownloads:false,serviceWorkers:'block'});
    // Render an already acquired public document offline. Preserve its exact bytes
    // and prevent scripts, subrequests and redirects. Do not simulate a live page.
    let bytes;
    if(archive){
      bytes=fs.readFileSync(archive);
      await page.route('**/*',route=>{
        const req=route.request();
        if(req.url()===address.href && req.resourceType()==='document')
          return route.fulfill({body:bytes,contentType:'text/html; charset=utf-8',headers:{'content-security-policy':"default-src 'none'; style-src 'unsafe-inline'; img-src data:"}});
        return route.abort();
      });
    }
    const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:52000});
    if(!response?.ok())throw Error('HTTP '+response?.status());
    const loc=page.locator(selector).filter({hasText:phrase});
    await loc.first().waitFor({state:'attached',timeout:18000});
    if(await loc.count()!==1)throw Error('定位不唯一，请缩小选择器');
    await loc.evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
    await page.evaluate(()=>document.fonts.ready);
    const {image,meta}=await capture(page,selector,phrase);
    const context=await page.screenshot({animations:'disabled'});
    const bounds=await loc.boundingBox();
    if(!bounds || page.url()!==meta.source || !image.equals(await loc.screenshot({animations:'disabled'})))throw Error('网页内容变动，请重新定位');
    const record={...meta,mode:archive?'archived-html-inline-only':'live',archiveSha256:bytes&&hash(bytes),requested:url,captured:new Date().toISOString(),selector,viewport:page.viewportSize(),bounds,
      image:'excerpt.png',sha256:hash(image),context:'context.png',contextSha256:hash(context)};
    fs.mkdirSync(path.dirname(target),{recursive:true});
    fs.mkdirSync(target);
    fs.writeFileSync(path.join(target,'excerpt.png'),image);
    fs.writeFileSync(path.join(target,'context.png'),context);
    fs.writeFileSync(path.join(target,'proof.json'),JSON.stringify(record,null,2));
    console.log(JSON.stringify(record));
  } finally {await browser.close()}
}
run().catch(err=>{console.error(err.message);process.exitCode=1});
