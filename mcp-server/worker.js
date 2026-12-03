/**
 * 청변 콘텐츠 발행 MCP 서버 (Cloudflare Worker)
 * ChatGPT(원격 MCP 커넥터) ⇄ 이 서버 ⇄ GitHub(기존 v1.1 발행 파이프라인)
 *
 * - 전송: MCP Streamable HTTP(무상태 JSON 응답) — POST {BASE}/mcp/{MCP_SECRET}
 * - 초안 저장: Workers KV (발행 전 콘텐츠는 공개 저장소에 올라가지 않음)
 * - 발행 로직: 승인 시 intake 패키지를 GitHub에 커밋하고 content-intake 워크플로를
 *   호출 → 기존 tools/publish_case.py(검증·중복·ID·빌드·배포 중단 체계) 그대로 실행
 * - 보안: 비밀 경로 + 서버측 GITHUB_TOKEN(secret) + 전 호출 감사 로그(KV)
 *   삭제 도구 없음 · 수정은 pending_review 상태에서만 · 승인 문자열 명시 요구
 *
 * env: MCP_SECRET(비밀 경로), GITHUB_TOKEN(fine-grained PAT, repo contents+actions RW)
 * KV binding: CB_KV
 */
const REPO = 'thakdryghl7-hub/law-firm-website';
const SITE = 'https://cheongbyeon.co.kr';
const FIELDS = ['family', 'school', 'criminal', 'civil', 'admin'];
const BLOG_URL_RE = /^https:\/\/blog\.naver\.com\/cheong_byeon\/\d+$/;
const PII = [
  [/\b\d{6}\s?-\s?[1-4]\d{6}\b/, '주민등록번호 형식'],
  [/20\d{2}\s?(?:가단|가합|가소|드단|드합|너|느단|느합|고단|고합|고정|노|도|므|재|즈단|즈합|카단|카합|초임|초보|형제)\s?\d+/, '사건번호 형식'],
];
const REQ_DETAIL = ['summary_line', 'issues', 'overview', 'assistance', 'result', 'implications'];
const CATS = {
  family: ['divorce', 'wira', 'custody', 'inherit', 'etc'],
  school: ['committee', 'defense', 'appeal', 'civil', 'evidence', 'criminal'],
  criminal: ['invest', 'leniency', 'trial', 'victim', 'traffic', 'sex'],
  civil: ['lease', 'estate', 'money', 'damages', 'preserve', 'biz'],
  admin: ['discipline', 'work', 'industrial'],
};

/* ───────── GitHub API ───────── */
async function gh(env, path, init = {}) {
  const r = await fetch('https://api.github.com' + path, {
    ...init,
    headers: {
      'Authorization': 'Bearer ' + env.GITHUB_TOKEN,
      'Accept': 'application/vnd.github+json',
      'User-Agent': 'cheongbyeon-mcp/1.0',
      'X-GitHub-Api-Version': '2022-11-28',
      ...(init.headers || {}),
    },
  });
  if (!r.ok && r.status !== 404) throw new Error(`GitHub ${path} → ${r.status}: ${(await r.text()).slice(0, 300)}`);
  return r;
}
async function ghJson(env, path, init) { const r = await gh(env, path, init); return r.status === 404 ? null : r.json(); }
async function rawFile(env, path, ref) {
  ref = ref || env.TARGET_REF || 'main';
  const r = await gh(env, `/repos/${REPO}/contents/${encodeURIComponent(path).replace(/%2F/g, '/')}?ref=${ref}`,
    { headers: { Accept: 'application/vnd.github.raw+json' } });
  return r.status === 404 ? null : r.text();
}

/* 여러 파일을 한 커밋으로 추가 (blob→tree→commit→ref) */
async function commitFiles(env, ref, message, files) {
  const head = await ghJson(env, `/repos/${REPO}/git/ref/heads/${ref}`);
  if (!head) throw new Error(`브랜치 없음: ${ref}`);
  const baseCommit = await ghJson(env, `/repos/${REPO}/git/commits/${head.object.sha}`);
  const tree = [];
  for (const f of files) {
    const blob = await ghJson(env, `/repos/${REPO}/git/blobs`, {
      method: 'POST',
      body: JSON.stringify(f.base64 ? { content: f.base64, encoding: 'base64' } : { content: f.content, encoding: 'utf-8' }),
    });
    tree.push({ path: f.path, mode: '100644', type: 'blob', sha: blob.sha });
  }
  const newTree = await ghJson(env, `/repos/${REPO}/git/trees`, {
    method: 'POST', body: JSON.stringify({ base_tree: baseCommit.tree.sha, tree }),
  });
  const commit = await ghJson(env, `/repos/${REPO}/git/commits`, {
    method: 'POST', body: JSON.stringify({ message, tree: newTree.sha, parents: [head.object.sha] }),
  });
  await ghJson(env, `/repos/${REPO}/git/refs/heads/${ref}`, {
    method: 'PATCH', body: JSON.stringify({ sha: commit.sha }),
  });
  return commit.sha;
}

/* ───────── 검증 ───────── */
function norm(t) { return String(t || '').toLowerCase().replace(/[\s\W]+/g, ''); }
function piiScan(text) {
  const hits = [];
  for (const [re, label] of PII) {
    const g = new RegExp(re.source, 'g');
    let m;
    while ((m = g.exec(text))) {
      const ctx = text.slice(Math.max(0, m.index - 20), m.index);
      if (label === '사건번호 형식' && /대법원|대판|헌법재판소|헌재|전원합의체/.test(ctx)) continue;
      hits.push(`${label}: "${m[0].slice(0, 30)}"`);
    }
  }
  return hits;
}
function validatePkg(p) {
  const errs = [];
  if (!FIELDS.includes(p.field)) errs.push(`field는 ${FIELDS.join('|')} 중 하나여야 함`);
  if (!p.lawyer) errs.push('lawyer 누락');
  const c = p.case || {};
  for (const k of ['title', 'badge', 'type_label', 'summary']) if (!c[k]) errs.push(`case.${k} 누락`);
  for (const k of REQ_DETAIL) if (!(c.detail || {})[k]) errs.push(`case.detail.${k} 누락`);
  for (const k of ['title', 'description', 'image_alt']) if (!(c.seo || {})[k]) errs.push(`case.seo.${k} 누락`);
  if (!Array.isArray(c.filter_categories) || !c.filter_categories.length) errs.push('case.filter_categories 누락');
  else if (CATS[p.field]) for (const k of c.filter_categories) if (!CATS[p.field].includes(k)) errs.push(`허용되지 않는 filter key: ${k}`);
  if (!p.source_post_title) errs.push('source_post_title 누락 (블로그 발행 감지 매칭 키)');
  if (p.blog_url && !BLOG_URL_RE.test(p.blog_url)) errs.push('blog_url 형식 오류');
  errs.push(...piiScan(JSON.stringify(p.case) + '\n' + (p.blog_md || '')).map(h => '개인정보 의심 — ' + h));
  return errs;
}
async function dedupCheck(env, p) {
  const probs = [];
  for (const f of FIELDS) {
    const txt = await rawFile(env, `content/success-${f}-cases.json`);
    if (!txt) continue;
    for (const c of JSON.parse(txt).cases) {
      if (norm(c.title) === norm(p.case.title)) probs.push(`제목 동일: ${c.id}`);
      if (p.source_post_title && norm(c.source_post_title) === norm(p.source_post_title)) probs.push(`원본 게시물 동일: ${c.id}`);
      if (p.blog_url && c.blog_url === p.blog_url) probs.push(`블로그 URL 동일: ${c.id}`);
    }
  }
  return probs;
}

/* ───────── 초안(KV) ───────── */
async function putDraft(env, d) { await env.CB_KV.put('draft:' + d.id, JSON.stringify(d)); }
async function getDraft(env, id) { const v = await env.CB_KV.get('draft:' + id); return v ? JSON.parse(v) : null; }
async function audit(env, entry) {
  const key = 'audit:' + new Date().toISOString() + ':' + Math.random().toString(36).slice(2, 8);
  await env.CB_KV.put(key, JSON.stringify({ ...entry, at: new Date().toISOString() }), { expirationTtl: 60 * 60 * 24 * 365 });
}

/* ───────── 이미지 반입 ───────── */
async function fetchImage(img) {
  if (img.base64) {
    const bytes = Uint8Array.from(atob(img.base64.replace(/^data:[^,]+,/, '')), ch => ch.charCodeAt(0));
    if (bytes.length > 8 * 1024 * 1024) throw new Error('이미지 8MB 초과');
    return { name: img.name || 'image.jpg', base64: img.base64.replace(/^data:[^,]+,/, '') };
  }
  if (img.url) {
    const r = await fetch(img.url, { headers: { 'User-Agent': 'cheongbyeon-mcp/1.0', 'Referer': 'https://blog.naver.com/' } });
    if (!r.ok) throw new Error(`이미지 다운로드 실패(${r.status}): ${img.url}`);
    const buf = new Uint8Array(await r.arrayBuffer());
    if (buf.length > 8 * 1024 * 1024) throw new Error('이미지 8MB 초과');
    let b64 = ''; const CH = 0x8000;
    for (let i = 0; i < buf.length; i += CH) b64 += String.fromCharCode.apply(null, buf.subarray(i, i + CH));
    const ext = (r.headers.get('content-type') || '').includes('png') ? '.png' : '.jpg';
    return { name: img.name || ('image' + ext), base64: btoa(b64) };
  }
  throw new Error('이미지는 {url} 또는 {base64,name} 형식');
}

/* ───────── MCP 도구 정의 ───────── */
const IMG_SCHEMA = {
  type: 'array', minItems: 1,
  description: '공개용 비식별 이미지. {url:"https://…"}(서버가 다운로드) 또는 {base64:"…",name:"1.jpg"}. 첫 번째가 대표 증빙 이미지',
  items: { type: 'object', properties: { url: { type: 'string' }, base64: { type: 'string' }, name: { type: 'string' } } },
};
const PKG_SCHEMA = {
  type: 'object',
  description: '콘텐츠 패키지 (표준 규격 v1.1의 package.json과 동일 — get_content_spec 참조)',
  properties: {
    field: { type: 'string', enum: FIELDS },
    lawyer: { type: 'string', enum: ['김성찬', '김수민'] },
    source_post_title: { type: 'string', description: '네이버에 게시할 글 제목 그대로 (RSS 매칭 키)' },
    blog_url: { type: ['string', 'null'] },
    topic_ids: { type: 'array', items: { type: 'string' } },
    center_feature: { type: 'boolean' },
    case: { type: 'object', description: '성공사례 원고(title/badge/type_label/filter_categories/summary/detail/seo)' },
  },
  required: ['field', 'lawyer', 'source_post_title', 'case'],
};
const TOOLS = [
  { name: 'get_content_spec', description: '최신 콘텐츠 패키지 표준 규격(v1.1) 전문을 반환한다. 패키지 작성 전 반드시 확인.', inputSchema: { type: 'object', properties: {} } },
  { name: 'validate_content_package', description: '등록 전 사전 검증 — 필수 필드·filter 키·개인정보 패턴·기존 사례와의 중복을 검사한다.', inputSchema: { type: 'object', properties: { package: PKG_SCHEMA, blog_md: { type: 'string' } }, required: ['package'] } },
  { name: 'register_content_package', description: '신규 콘텐츠 등록(검수 대기). 홈페이지에는 공개되지 않으며 담당변호사 승인 전까지 수정 가능.', inputSchema: { type: 'object', properties: { package: PKG_SCHEMA, blog_md: { type: 'string', description: '네이버 블로그 최종 원고(마크다운)' }, images: IMG_SCHEMA }, required: ['package', 'blog_md', 'images'] } },
  { name: 'update_content_package', description: '검수 대기(pending_review) 상태의 초안 수정. 승인 이후에는 수정 불가.', inputSchema: { type: 'object', properties: { draft_id: { type: 'string' }, package: PKG_SCHEMA, blog_md: { type: 'string' }, images: IMG_SCHEMA }, required: ['draft_id'] } },
  { name: 'preview_content', description: '초안의 홈페이지 발행 예정 원고(사례 본문·SEO·이미지 목록)를 확인한다.', inputSchema: { type: 'object', properties: { draft_id: { type: 'string' } }, required: ['draft_id'] } },
  { name: 'approve_content', description: '담당변호사 승인. confirm에 정확히 "승인"을 입력해야 하며, 개인정보 비식별 검수 완료(pii_cleared) 선언을 포함한다. 승인 시 발행 파이프라인에 등록되어 awaiting_blog(블로그 발행 대기) 상태가 된다.', inputSchema: { type: 'object', properties: { draft_id: { type: 'string' }, confirm: { type: 'string', description: '정확히 "승인" 입력' }, pii_cleared: { type: 'boolean', description: '비식별 검수 완료 여부 — true 필수' } }, required: ['draft_id', 'confirm', 'pii_cleared'] } },
  { name: 'link_blog_post', description: '네이버 블로그 발행 URL을 직접 등록해 RSS 감지를 기다리지 않고 즉시 홈페이지 발행을 트리거한다.', inputSchema: { type: 'object', properties: { case_id: { type: 'string', description: '예: school-14' }, blog_url: { type: 'string' } }, required: ['case_id', 'blog_url'] } },
  { name: 'get_content_status', description: '초안 ID 또는 사례 ID로 등록·검수·발행 상태를 조회한다.', inputSchema: { type: 'object', properties: { id: { type: 'string', description: 'draft-… 또는 family-21 등' } }, required: ['id'] } },
  { name: 'get_publish_result', description: '홈페이지 발행 결과(사례 ID·공개 URL·블로그 링크·상태)를 확인한다.', inputSchema: { type: 'object', properties: { id: { type: 'string' } }, required: ['id'] } },
  { name: 'list_content_packages', description: '등록된 초안 목록과 최근 발행 이력을 조회한다.', inputSchema: { type: 'object', properties: {} } },
];

/* ───────── 도구 구현 ───────── */
async function findCase(env, caseId) {
  const f = caseId.split('-')[0];
  if (!FIELDS.includes(f)) return null;
  const txt = await rawFile(env, `content/success-${f}-cases.json`);
  if (!txt) return null;
  return JSON.parse(txt).cases.find(c => c.id === caseId) || null;
}

async function callTool(env, name, a) {
  switch (name) {
    case 'get_content_spec': {
      const spec = await rawFile(env, 'docs/CONTENT-SPEC.md');
      return spec || '규격 문서를 찾을 수 없습니다.';
    }
    case 'validate_content_package': {
      const errs = validatePkg(a.package);
      if (a.blog_md) errs.push(...piiScan(a.blog_md).map(h => 'blog.md 개인정보 의심 — ' + h));
      const dups = await dedupCheck(env, a.package);
      return (errs.length || dups.length)
        ? `검증 실패\n${[...errs, ...dups.map(d => '중복 의심 — ' + d)].map(e => '- ' + e).join('\n')}`
        : '✔ 검증 통과 — register_content_package로 등록할 수 있습니다.';
    }
    case 'register_content_package': {
      const errs = validatePkg(a.package);
      errs.push(...piiScan(a.blog_md || '').map(h => 'blog.md 개인정보 의심 — ' + h));
      const dups = await dedupCheck(env, a.package);
      if (errs.length || dups.length) return `등록 거부\n${[...errs, ...dups.map(d => '중복 — ' + d)].map(e => '- ' + e).join('\n')}`;
      const images = [];
      for (const img of a.images) images.push(await fetchImage(img));
      const id = 'draft-' + new Date().toISOString().slice(0, 10).replace(/-/g, '') + '-' + Math.random().toString(36).slice(2, 7);
      const draft = { id, status: 'pending_review', created: new Date().toISOString(), package: a.package, blog_md: a.blog_md, images };
      await putDraft(env, draft);
      await audit(env, { tool: name, draft: id, title: a.package.case.title });
      return `✔ 등록 완료: ${id} (pending_review — 홈페이지 미노출)\n` +
        `제목: ${a.package.case.title}\n이미지 ${images.length}장\n` +
        `담당변호사 검수 후 approve_content(draft_id:"${id}", confirm:"승인", pii_cleared:true)로 승인하세요.`;
    }
    case 'update_content_package': {
      const d = await getDraft(env, a.draft_id);
      if (!d) return '초안 없음: ' + a.draft_id;
      if (d.status !== 'pending_review') return `수정 불가 — 현재 상태 ${d.status} (승인 이후에는 수정할 수 없습니다)`;
      if (a.package) {
        const errs = validatePkg(a.package);
        if (errs.length) return '수정 거부\n' + errs.map(e => '- ' + e).join('\n');
        d.package = a.package;
      }
      if (a.blog_md !== undefined) {
        const h = piiScan(a.blog_md);
        if (h.length) return '수정 거부\n' + h.map(e => '- 개인정보 의심 — ' + e).join('\n');
        d.blog_md = a.blog_md;
      }
      if (a.images) { d.images = []; for (const img of a.images) d.images.push(await fetchImage(img)); }
      d.updated = new Date().toISOString();
      await putDraft(env, d);
      await audit(env, { tool: name, draft: d.id });
      return `✔ 수정 완료: ${d.id}`;
    }
    case 'preview_content': {
      const d = await getDraft(env, a.draft_id);
      if (!d) return '초안 없음: ' + a.draft_id;
      return JSON.stringify({
        draft_id: d.id, status: d.status, field: d.package.field, lawyer: d.package.lawyer,
        source_post_title: d.package.source_post_title, center_feature: !!d.package.center_feature,
        case: d.package.case, images: d.images.map((i, n) => `${n + 1}. ${i.name} (${Math.round(i.base64.length * 3 / 4 / 1024)}KB)${n === 0 ? ' ← 대표' : ''}`),
        blog_md_preview: (d.blog_md || '').slice(0, 800),
      }, null, 2);
    }
    case 'approve_content': {
      const d = await getDraft(env, a.draft_id);
      if (!d) return '초안 없음: ' + a.draft_id;
      if (d.status !== 'pending_review') return `승인 불가 — 현재 상태 ${d.status}`;
      if (a.confirm !== '승인') return '승인하려면 confirm에 정확히 "승인"을 입력하세요.';
      if (a.pii_cleared !== true) return '개인정보 비식별 검수 완료(pii_cleared:true) 없이 승인할 수 없습니다.';
      const slug = d.id.replace('draft-', 'pkg-');
      const pkgJson = { ...d.package, pii_cleared: true, case: { ...d.package.case, review_status: 'pending_review' } };
      const files = [
        { path: `intake/${slug}/package.json`, content: JSON.stringify(pkgJson, null, 2) + '\n' },
        { path: `intake/${slug}/blog.md`, content: d.blog_md || '' },
        ...d.images.map((im, n) => ({ path: `intake/${slug}/images/${String(n + 1).padStart(2, '0')}-${im.name.replace(/[^\w.\-]/g, '_')}`, base64: im.base64 })),
      ];
      const ref = env.TARGET_REF || 'main';
      const sha = await commitFiles(env, ref, `콘텐츠 패키지 승인 반입: ${slug} (${d.package.case.title}) [mcp]`, files);
      const disp = await gh(env, `/repos/${REPO}/actions/workflows/content-intake.yml/dispatches`, {
        method: 'POST', body: JSON.stringify({ ref, inputs: { package: slug } }),
      });
      if (disp.status !== 204) throw new Error('파이프라인 호출 실패: ' + disp.status);
      d.status = 'approved_processing'; d.slug = slug; d.approved = new Date().toISOString();
      await putDraft(env, d);
      await audit(env, { tool: name, draft: d.id, slug, commit: sha, lawyer: d.package.lawyer });
      return `✔ 승인 완료 — 발행 파이프라인 실행 중 (커밋 ${sha.slice(0, 7)})\n` +
        `1~2분 후 get_content_status(id:"${d.id}")로 사건 ID와 awaiting_blog 전환을 확인하세요.\n` +
        `이후 네이버 블로그에 "${d.package.source_post_title}" 제목 그대로 게시하면 10분 내 자동 발행됩니다.`;
    }
    case 'link_blog_post': {
      if (!BLOG_URL_RE.test(a.blog_url)) return 'blog_url 형식 오류 (https://blog.naver.com/cheong_byeon/<글번호>)';
      const c = await findCase(env, a.case_id);
      if (!c) return '사례 없음: ' + a.case_id;
      if (c.review_status !== 'awaiting_blog' && !c.blog_url) {
        if (c.review_status === 'pending_review') return '아직 검수 승인 전입니다 — approve_content 먼저.';
      }
      const disp = await gh(env, `/repos/${REPO}/actions/workflows/blog-rss.yml/dispatches`, {
        method: 'POST', body: JSON.stringify({ ref: env.TARGET_REF || 'main', inputs: { case_id: a.case_id, blog_url: a.blog_url } }),
      });
      if (disp.status !== 204) throw new Error('발행 워크플로 호출 실패: ' + disp.status);
      await audit(env, { tool: name, case_id: a.case_id, blog_url: a.blog_url });
      return `✔ 즉시 발행 파이프라인 실행 — 1~3분 후 get_publish_result(id:"${a.case_id}")로 확인하세요.`;
    }
    case 'get_content_status': {
      if (a.id.startsWith('draft-')) {
        const d = await getDraft(env, a.id);
        if (!d) return '초안 없음: ' + a.id;
        let extra = '';
        if (d.slug) {
          const log = await rawFile(env, 'content/publish-log.json');
          const entry = log ? (JSON.parse(log).log || []).filter(e => e.package === d.slug).pop() : null;
          if (entry) extra = `\n파이프라인 결과: 사건 ID ${entry.id} · 상태 ${entry.action}` +
            `\n(사례 조회: get_publish_result(id:"${entry.id}"))`;
          else if (d.status === 'approved_processing') extra = '\n파이프라인 처리 중 — 잠시 후 다시 조회하세요.';
        }
        return `${d.id}: ${d.status} · ${d.package.case.title}${extra}`;
      }
      const c = await findCase(env, a.id);
      if (!c) return '사례 없음: ' + a.id;
      return `${c.id}: ${c.review_status}` +
        (c.review_status === 'awaiting_blog' ? ` — 블로그 발행 대기 (게시 제목: "${c.source_post_title || c.title}")` : '') +
        (c.blog_url ? `\n블로그: ${c.blog_url}` : '');
    }
    case 'get_publish_result': {
      let caseId = a.id;
      if (a.id.startsWith('draft-')) {
        const d = await getDraft(env, a.id);
        if (!d || !d.slug) return '초안이 아직 파이프라인에 등록되지 않았습니다.';
        const log = await rawFile(env, 'content/publish-log.json');
        const entry = log ? (JSON.parse(log).log || []).filter(e => e.package === d.slug).pop() : null;
        if (!entry) return '파이프라인 처리 중 — 잠시 후 다시 조회하세요.';
        caseId = entry.id;
      }
      const c = await findCase(env, caseId);
      if (!c) return '사례 없음: ' + caseId;
      const pub = ['approved', 'published', 'copy_completed', 'copy_completed_source_limited'].includes(c.review_status);
      return JSON.stringify({
        case_id: c.id, status: c.review_status,
        homepage_url: pub ? `${SITE}/cases/${c.id}.html` : '(미발행 — 블로그 발행 대기)',
        list_url: `${SITE}/success-${c.id.split('-')[0]}.html`,
        blog_url: c.blog_url || null,
        center_feature: !!c.center_feature,
      }, null, 2);
    }
    case 'list_content_packages': {
      const list = await env.CB_KV.list({ prefix: 'draft:' });
      const drafts = [];
      for (const k of list.keys.slice(0, 30)) {
        const d = JSON.parse(await env.CB_KV.get(k.name));
        drafts.push(`${d.id} · ${d.status} · ${d.package.case.title}`);
      }
      const log = await rawFile(env, 'content/publish-log.json');
      const recent = log ? (JSON.parse(log).log || []).slice(-10).map(e => `${e.at || ''} ${e.id || e.field || ''} ${e.action}`) : [];
      return `■ 초안 (${drafts.length})\n${drafts.join('\n') || '없음'}\n\n■ 최근 발행 이력\n${recent.join('\n') || '없음'}`;
    }
    default:
      throw new Error('알 수 없는 도구: ' + name);
  }
}

/* ───────── MCP JSON-RPC (Streamable HTTP, 무상태) ───────── */
function rpcResult(id, result) { return { jsonrpc: '2.0', id, result }; }
function rpcError(id, code, message) { return { jsonrpc: '2.0', id, error: { code, message } }; }

async function handleRpc(env, msg) {
  const { id, method, params } = msg;
  switch (method) {
    case 'initialize':
      return rpcResult(id, {
        protocolVersion: params?.protocolVersion || '2025-03-26',
        capabilities: { tools: {} },
        serverInfo: { name: 'cheongbyeon-publisher', version: '1.1.0' },
        instructions: '법률사무소 청변 콘텐츠 발행 시스템. 패키지 작성 전 get_content_spec으로 규격(v1.1)을 확인하세요. 승인(approve_content)은 담당변호사의 명시적 지시가 있을 때만 호출합니다.',
      });
    case 'notifications/initialized':
    case 'initialized':
      return null;
    case 'ping':
      return rpcResult(id, {});
    case 'tools/list':
      return rpcResult(id, { tools: TOOLS });
    case 'tools/call': {
      try {
        const text = await callTool(env, params.name, params.arguments || {});
        return rpcResult(id, { content: [{ type: 'text', text }], isError: false });
      } catch (e) {
        return rpcResult(id, { content: [{ type: 'text', text: '오류: ' + e.message }], isError: true });
      }
    }
    default:
      return rpcError(id, -32601, 'method not found: ' + method);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health') return new Response('ok');
    if (url.pathname !== `/mcp/${env.MCP_SECRET}`) {
      return new Response('not found', { status: 404 });
    }
    if (request.method === 'GET') {
      // SSE 스트림을 요구하는 클라이언트에는 405 → JSON 모드로 재시도하게 함
      return new Response('method not allowed', { status: 405, headers: { Allow: 'POST' } });
    }
    if (request.method !== 'POST') return new Response('method not allowed', { status: 405 });
    let body;
    try { body = await request.json(); } catch { return new Response(JSON.stringify(rpcError(null, -32700, 'parse error')), { status: 400 }); }
    const msgs = Array.isArray(body) ? body : [body];
    const out = [];
    for (const m of msgs) {
      const r = await handleRpc(env, m);
      if (r !== null && m.id !== undefined) out.push(r);
    }
    if (!out.length) return new Response(null, { status: 202 });
    return new Response(JSON.stringify(Array.isArray(body) ? out : out[0]), {
      headers: { 'Content-Type': 'application/json' },
    });
  },
};
