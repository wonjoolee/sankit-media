// 사용: node pipeline/render.js <kit.html 경로> <출력폴더>
// kit.html 안의 #s1..#sN 카드를 01.jpg..NN.jpg(1080x1350)로 저장. 2026-12-06: 5장 고정이라
// 6장짜리 글의 마지막 카드가 조용히 사라졌다. 있는 만큼 찍는다(인스타 캐러셀은 20장까지).
const {chromium}=require('playwright');const path=require('path');const fs=require('fs');
const [html,out]=process.argv.slice(2);(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file://'+path.resolve(html));await p.waitForLoadState('networkidle');fs.mkdirSync(out,{recursive:true});
const n=await p.locator('.card').count();
for(let i=1;i<=n;i++){await p.locator('#s'+i).screenshot({path:`${out}/${String(i).padStart(2,'0')}.png`});}
console.log('cards',n);
await b.close();})();
