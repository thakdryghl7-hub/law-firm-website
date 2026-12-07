import { chromium } from '/opt/node22/lib/node_modules/playwright/index.mjs';
const b = await chromium.launch();
const pg = await b.newPage({ viewport:{width:1360,height:950}, deviceScaleFactor:2.953125 });
await pg.goto('file://'+process.cwd()+'/book.html');
await pg.waitForTimeout(900);
for (let i=1;i<=12;i++){
  await pg.locator('#p'+i).scrollIntoViewIfNeeded();
  await pg.locator('#p'+i).screenshot({ path:`render/p${String(i).padStart(2,'0')}.png` });
}
await b.close(); console.log('done');
