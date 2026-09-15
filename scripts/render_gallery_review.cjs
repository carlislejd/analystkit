const {chromium}=require('playwright');
const fs=require('fs');const path=require('path');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const page=await browser.newPage({viewport:{width:1728,height:1152}});
 await page.goto('file://'+root+'/outputs/qr_refined_review/index.html');
 const sizes=JSON.parse(fs.readFileSync(root+'/outputs/qr_refined_review/gallery.json','utf8'));
 await page.evaluate((sizes)=>{
   document.querySelector('body > h1').remove();document.querySelector('body > p').remove();
   const sections=[...document.querySelectorAll('section')];
   sections.forEach((section,i)=>{
     const title=section.querySelector('h2');const size=title.textContent;const entry=sizes.find(r=>r.size===size);
     const top=document.createElement('header');top.innerHTML='<div class="brand">ANALYSTKIT <span>DESIGN REVIEW</span></div><div class="count">'+String(i+1).padStart(2,'0')+' / '+sections.length+'</div>';section.prepend(top);
     const description=document.createElement('p');description.className='description';description.textContent=(entry.report_size?'Report canvas':'Compatibility canvas')+' · '+entry.width_pt+' × '+entry.height_pt+' pt · '+entry.font_size_pt+' pt type · Vertical bar, area, line, and horizontal bar';title.after(description);
     section.querySelectorAll('a').forEach(a=>a.remove());
     section.querySelectorAll('img').forEach(img=>{img.style.width=entry.width+'px';});
     const foot=document.createElement('footer');foot.innerHTML='<span>Synthetic sample data · QR refined specification · 15 September 2026</span><span>Vector charts · Titles and legends belong in the document</span>';section.append(foot);
   });
 },sizes);
 await page.addStyleTag({content:`
 @page {size:19in 12in;margin:0}
 *{box-sizing:border-box}html,body{margin:0;background:#fff;color:#111921;font-family:Arial,sans-serif}
 section{width:19in;height:12in;margin:0;padding:44px 48px 32px;break-after:page;display:flex;flex-direction:column}
 section:last-child{break-after:auto}header{display:flex;justify-content:space-between;border-bottom:1px solid #C8C9CB;padding-bottom:20px}
 .brand{font-size:19px;font-weight:bold;letter-spacing:1px}.brand span{font-size:12px;font-weight:normal;margin-left:16px;letter-spacing:2px}.count{font-size:13px}
 h2{font-size:36px;margin:30px 0 8px;font-weight:500}.description{font-size:16px;margin:0;color:#6C6C71}
 .row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:30px;flex:1;align-items:center;padding:26px 0}
 article{padding:0;background:white;min-width:0}h3{font-size:18px;font-weight:500;margin:0 0 26px;border-bottom:1px solid #eee;padding-bottom:12px}
 img{display:block;max-width:100%;height:auto;max-height:360px;object-fit:contain;object-position:left top}
 footer{display:flex;justify-content:space-between;border-top:1px solid #C8C9CB;padding-top:16px;font-size:12px;color:#6C6C71}
 `});
 await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()));});
 fs.mkdirSync(path.join(root,'output/pdf'),{recursive:true});
 await page.pdf({path:root+'/output/pdf/AnalystKit_QR_Refined_Review.pdf',printBackground:true,preferCSSPageSize:true});
 await browser.close();console.log('Created five-page vector PDF');
})().catch(e=>{console.error(e);process.exit(1)});
