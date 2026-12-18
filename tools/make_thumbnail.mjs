#!/usr/bin/env node
/** 청변 블로그 썸네일 생성기 — 표준 템플릿(A안 하단 네이비 밴드, 2026-12 확정).
 *
 * 사용:
 *   node tools/make_thumbnail.mjs 출력.png \
 *     --title "첫 줄<br><em>강조 구간</em>,<br>마지막 줄" \
 *     [--kicker "인천 학폭변호사"] [--sub "법률사무소 청변 · 학교폭력 전담센터"] \
 *     [--photo tools/thumbnail/profile-kim-logo.jpg]
 *
 * - --title 은 <br> 줄바꿈, <em>…</em> 하늘색 강조 (2~3줄 권장)
 * - 결과: 2000×2000 PNG (네이버 대표 이미지 1:1)
 * - 폰트: Pretendard — 캐시 없으면 npm 레지스트리에서 1회 다운로드
 */
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const HERE = path.dirname(fileURLToPath(import.meta.url));
const TPL = path.join(HERE, 'thumbnail', 'template.html');
const CACHE = path.join(HERE, 'thumbnail', '.fontcache');

function arg(name, dflt) {
  const i = process.argv.indexOf('--' + name);
  return i > -1 ? process.argv[i + 1] : dflt;
}
function ensureFonts() {
  const d = path.join(CACHE, 'package', 'dist', 'web', 'variable');
  if (fs.existsSync(d) && fs.readdirSync(d).some(f => f.endsWith('.css'))) return d;
  console.log('· Pretendard 폰트 캐시 생성(npm, 1회)');
  fs.mkdirSync(CACHE, { recursive: true });
  execFileSync('npm', ['pack', 'pretendard@1.3.9', '--pack-destination', CACHE], { stdio: 'pipe' });
  const tgz = fs.readdirSync(CACHE).find(f => f.endsWith('.tgz'));
  execFileSync('tar', ['-xzf', path.join(CACHE, tgz), '-C', CACHE]);
  return d;
}
const out = process.argv[2];
const title = arg('title');
if (!out || !title) { console.error('사용법: node tools/make_thumbnail.mjs 출력.png --title "…"'); process.exit(1); }
const fontdir = ensureFonts();
let html = fs.readFileSync(TPL, 'utf8')
  .replaceAll('{{PHOTO}}', 'file://' + path.resolve(arg('photo', path.join(HERE, 'thumbnail', 'profile-kim-logo.jpg'))))
  .replaceAll('{{KICKER}}', arg('kicker', '인천 학폭변호사'))
  .replaceAll('{{TITLE}}', title)
  .replaceAll('{{SUB}}', arg('sub', '법률사무소 청변 · 학교폭력 전담센터'));
const tmp = path.join(os.tmpdir(), 'cb-thumb-' + Date.now() + '.html');
fs.writeFileSync(tmp, html);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1050, height: 1050 }, deviceScaleFactor: 2 });
await ctx.route('https://cdn.jsdelivr.net/**', r => {
  const name = decodeURIComponent(r.request().url()).split('web/variable/').pop().split('?')[0];
  const f = path.join(fontdir, name);
  if (fs.existsSync(f)) r.fulfill({ contentType: f.endsWith('.css') ? 'text/css' : 'font/woff2', body: fs.readFileSync(f) });
  else r.abort();
});
const page = await ctx.newPage();
await page.goto('file://' + tmp);
await page.waitForTimeout(1000);
await page.locator('#thumb').screenshot({ path: out });
await browser.close();
fs.unlinkSync(tmp);
console.log('✔ 썸네일 생성:', out);
