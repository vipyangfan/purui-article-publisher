// feishu_kb_sync.js —— 抓飞书「广州普瑞内容知识库」到 data/feishu-kb/_raw
// 依赖：本机 Chrome（默认 C:/Program Files/Google/Chrome/Application/chrome.exe）+ Node 22+（内置 WebSocket）
// 用法：node scripts/feishu_kb_sync.js
//       CHROME_PATH="..." node scripts/feishu_kb_sync.js   # 自定义 Chrome 路径（macOS / Linux）
// 说明：只读公开分享链接，不登录、不写飞书；「价格表」目录按院方口径跳过。
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
// Minimal CDP helper: node cdp.js <url-or-js-file> ...
// Usage:
//   node cdp.js goto <url> <ms>           -> navigate, wait, print title
//   node cdp.js eval <url> <js-file> <ms> -> navigate, wait, eval file content (returns JSON)

const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = parseInt(process.env.CDP_PORT||'9333',10);
const PROFILE = path.join(os.tmpdir(), 'purui-feishu-cdp-profile-' + PORT);

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

function httpJson(method, p) {
  return new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port: PORT, path: p, method }, res => {
      let d = ''; res.on('data', c => d += c); res.on('end', () => { try { resolve(JSON.parse(d)); } catch (e) { reject(new Error(d)); } });
    });
    req.on('error', reject); req.end();
  });
}

async function ensureChrome() {
  try { return await httpJson('GET', '/json/version'); } catch (e) {}
  spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    `--remote-debugging-port=${PORT}`, `--user-data-dir=${PROFILE}`, '--window-size=1280,1600', 'about:blank'],
    { detached: true, stdio: 'ignore' }).unref();
  for (let i = 0; i < 40; i++) { await sleep(500); try { return await httpJson('GET', '/json/version'); } catch (e) {} }
  throw new Error('chrome not up');
}

class Cdp {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); }
  connect() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = () => resolve(this);
      this.ws.onerror = e => reject(new Error('ws error'));
      this.ws.onmessage = ev => {
        const m = JSON.parse(ev.data);
        if (m.id && this.pending.has(m.id)) { const p = this.pending.get(m.id); this.pending.delete(m.id); p(m); }
      };
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise(res => { this.pending.set(id, res); this.ws.send(JSON.stringify({ id, method, params })); });
  }
  async close() { try { this.ws.close(); } catch (e) {} }
}

async function withPage(url, waitMs, fn) {
  await ensureChrome();
  const target = await httpJson('PUT', '/json/new?about:blank');
  const cdp = await new Cdp(target.webSocketDebuggerUrl).connect();
  try {
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Page.navigate', { url });
    await sleep(waitMs);
    const r = await fn(cdp);
    return r;
  } finally {
    await cdp.close();
    try { await httpJson('GET', '/json/close/' + target.id); } catch (e) {}
  }
}

async function evaluate(cdp, expr, awaitPromise = true) {
  const r = await cdp.send('Runtime.evaluate', { expression: expr, awaitPromise, returnByValue: true });
  if (r.result && r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 500));
  return r.result.result.value;
}



const LIST_JS = `(async()=>{
  const sc=document.querySelector('.bear-web-x-container')||document.scrollingElement;
  const seen=new Map();
  const grab=()=>{
    document.querySelectorAll('a[href*="/drive/folder/"],a[href*="/docx/"],a[href*="/file/"],a[href*="/sheets/"],a[href*="/wiki/"]').forEach(a=>{
      if(!a.closest('[class*="file-list-item"],[class*="list-item"],[class*="file-item"],[class*="folder-item"]')) return;
      const href=a.getAttribute('href')||'';
      const first=(a.innerText||'').split(String.fromCharCode(10))[0].replace(/\s+/g,' ').trim();
      if(!first) return;
      const u=href.startsWith('http')?href:'https://dqqslxaq2y.feishu.cn'+(href.startsWith('/')?href:'/'+href);
      if(!seen.has(u)) seen.set(u,first);
    });
  };
  grab();
  for(let i=0;i<80;i++){
    sc.scrollTop = sc.scrollTop + 500;
    await new Promise(r=>setTimeout(r,220));
    grab();
    if(sc.scrollTop + sc.clientHeight >= sc.scrollHeight-3) { await new Promise(r=>setTimeout(r,500)); grab(); if(sc.scrollTop+sc.clientHeight>=sc.scrollHeight-3) break; }
  }
  return [...seen.entries()].map(([href,name])=>({href,name}));
})()`;

const SCAN_JS = `(async()=>{
  const sc=document.querySelector('.bear-web-x-container')||document.scrollingElement;
  const blocks=new Map();   // id -> {type, text}
  const tables=new Map();   // tableBlockId -> {rows: Map(rowIndex -> [cells])}
  const tableEls=new Map();
  const norm=s=>(s||'').replace(/\\u200b/g,'').replace(/\\u00a0/g,' ').replace(/[ \\t]+/g,' ').trim();
  const CONTAINER=['page','table','table_cell','callout','quote_container','grid','grid_column','view','view_block'];
  const scan=()=>{
    document.querySelectorAll('[data-block-type="table"]').forEach(tb=>{
      const tid=tb.getAttribute('data-block-id');
      if(!tables.has(tid)) tables.set(tid,{rows:new Map()});
      const store=tables.get(tid);
      tb.querySelectorAll('table tr[data-index]').forEach(tr=>{
        const idx=tr.getAttribute('data-index');
        const cells=[...tr.querySelectorAll('td[data-block-type="table_cell"]')].map(td=>norm(td.innerText));
        const prev=store.rows.get(idx);
        if(!prev || cells.join('|').length > prev.join('|').length) store.rows.set(idx, cells);
      });
    });
    document.querySelectorAll('[data-block-type]').forEach(el=>{
      const t=el.getAttribute('data-block-type');
      if(CONTAINER.includes(t)) return;
      const parentBlock=el.parentElement && el.parentElement.closest('[data-block-type]');
      if(parentBlock && !(parentBlock.getAttribute('data-block-type')==='page')) return;
      const id=el.getAttribute('data-block-id');
      if(!id) return;
      const text=norm(el.innerText);
      const prev=blocks.get(id);
      if(!prev || text.length>prev.text.length) blocks.set(id,{type:t,text});
      blocks.get(id).type=t;
    });
  };
  scan();
  for(let i=0;i<400;i++){
    sc.scrollTop = sc.scrollTop + 420;
    await new Promise(r=>setTimeout(r,200));
    scan();
    if(sc.scrollTop + sc.clientHeight >= sc.scrollHeight-3){
      await new Promise(r=>setTimeout(r,500)); scan();
      if(sc.scrollTop + sc.clientHeight >= sc.scrollHeight-3) break;
    }
  }
  const b=[]; for(const [id,v] of blocks) b.push({id:+id,type:v.type,text:v.text});
  const t=[]; for(const [id,v] of tables){ const rows=[]; for(const [i,cells] of v.rows) rows.push({i:+i,cells}); rows.sort((x,y)=>x.i-y.i); t.push({id:+id,rows}); }
  return {title:document.title, blocks:b, tables:t};
})()`;




// ---------------- 主流程 ----------------
const ROOT_FOLDER = 'https://dqqslxaq2y.feishu.cn/drive/folder/ODCWfX6vAlyCCUdXQIXcXEg3nYf';
const SKIP_TOKENS = ['IB6KfR9amlFAUMd2HvhcHXF3n0e'];   // 价格表：不抓
const HERE = __dirname;
const KB = path.join(HERE, '..', 'data', 'feishu-kb');
const RAW = path.join(KB, '_raw');
if (!fs.existsSync(RAW)) fs.mkdirSync(RAW, { recursive: true });

function assemble(r) {
  const items = [];
  for (const b of r.blocks) {
    const flat = (b.text || '').split(String.fromCharCode(10)).join(' ').replace(/\s+/g, ' ').trim();
    if (b.type === 'heading1') items.push({ id: b.id, md: '## ' + flat });
    else if (b.type === 'heading2') items.push({ id: b.id, md: '### ' + flat });
    else if (b.type === 'heading3') items.push({ id: b.id, md: '#### ' + flat });
    else if (b.type === 'bullet') items.push({ id: b.id, md: '- ' + flat.replace(/^[•·●▪]\s*/, '') });
    else if (b.type === 'ordered') items.push({ id: b.id, md: '1. ' + flat.replace(/^\d+[.、]\s*/, '') });
    else if (flat) items.push({ id: b.id, md: flat });
  }
  for (const t of r.tables) {
    const rows = t.rows.map(x => '| ' + x.cells.map(c => c.replace(/\|/g, '\\|').split(String.fromCharCode(10)).join(' ')).join(' | ') + ' |');
    const width = t.rows[0] ? t.rows[0].cells.length : 1;
    const sep = '| ' + Array(width).fill('---').join(' | ') + ' |';
    const md = rows.length ? [rows[0], sep, ...rows.slice(1)].join(String.fromCharCode(10)) : '';
    if (md) items.push({ id: t.id, md: String.fromCharCode(10) + md + String.fromCharCode(10) });
  }
  items.sort((a, b) => a.id - b.id);
  return items.map(x => x.md).join(String.fromCharCode(10) + String.fromCharCode(10));
}

(async () => {
  await ensureChrome();
  const target = await httpJson('PUT', '/json/new?about:blank');
  const cdp = await new Cdp(target.webSocketDebuggerUrl).connect();
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');

  // 1) 枚举目录树
  const nodes = [];
  const visited = new Set();
  const queue = [{ url: ROOT_FOLDER, path: '', name: '广州普瑞内容知识库' }];
  while (queue.length) {
    const f = queue.shift();
    if (visited.has(f.url)) continue;
    visited.add(f.url);
    await cdp.send('Page.navigate', { url: f.url });
    await sleep(3800);
    const links = (await evaluate(cdp, LIST_JS)) || [];
    for (const l of links) {
      const t = l.href.includes('/drive/folder/') ? 'folder' : l.href.includes('/docx/') ? 'docx' : l.href.includes('/file/') ? 'file' : 'other';
      const token = l.href.split('/').filter(Boolean).pop();
      const url = l.href.startsWith('http') ? l.href : 'https://dqqslxaq2y.feishu.cn' + l.href;
      if (SKIP_TOKENS.includes(token)) { console.log('[skip]', l.name); continue; }
      const p = (f.path ? f.path + '/' : '') + l.name;
      nodes.push({ path: p, type: t, name: l.name, url, token });
      if (t === 'folder') queue.push({ url, path: p, name: l.name });
    }
    console.log('[dir]', f.path || '/', links.length);
  }
  // 侧栏「最近访问」里会混进个人空间节点（如「李兴淼/豆包」），不是知识库内容，剔掉
  const SIDEBAR_NOISE = /^(李兴淼|豆包)(\/|$)/;
  const clean = nodes.filter(n => !SIDEBAR_NOISE.test(n.path));
  fs.writeFileSync(path.join(RAW, 'tree.json'), JSON.stringify(clean, null, 1), 'utf8');
  console.log('tree items', clean.length, 'docx', clean.filter(x => x.type === 'docx').length, 'file', clean.filter(x => x.type === 'file').length);

  // 2) 抓每篇 docx
  let docs = clean.filter(x => x.type === 'docx');
  if (process.env.KB_SMOKE) docs = docs.slice(0, 1);   // 冒烟测试：只抓 1 篇
  let i = 0;
  for (const doc of docs) {
    i++;
    const save = path.join(RAW, doc.token + '.json');
    if (fs.existsSync(save)) { console.log(i, '[cached]', doc.name); continue; }
    try {
      await cdp.send('Page.navigate', { url: doc.url });
      await sleep(4200);
      const r = await evaluate(cdp, SCAN_JS);
      const md = assemble(r);
      const title = (r.title || '').replace(/ - 飞书云文档$/, '');
      fs.writeFileSync(save, JSON.stringify({ path: doc.path, name: doc.name, url: doc.url, token: doc.token, title, md, stats: { blocks: r.blocks.length, tables: r.tables.length, chars: md.length } }, null, 1), 'utf8');
      console.log(i + '/' + docs.length, 'ok', title, md.length, 'chars');
    } catch (e) {
      console.log(i + '/' + docs.length, 'FAIL', doc.name, String(e.message).slice(0, 120));
      await sleep(1500);
    }
  }
  console.log('ALL DONE -> 接着跑 python scripts/feishu_kb_build.py && python scripts/feishu_kb_rosters.py');
  try { await httpJson('GET', '/json/close/' + target.id); } catch (e) {}
  process.exit(0);
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
