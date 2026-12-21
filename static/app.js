'use strict';
// State lives in this tab. Uploaded documents are never stored in sessionStorage.
const $ = s => document.querySelector(s);
const icons = {
  layout: 'M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z',
  chat: 'M20 12a8.5 8.5 0 1 0-15.5 4.7L3 21l4.5-1.5A8.5 8.5 0 0 0 20 12ZM8 10h8m-8 4h5',
  clock: 'M3 4v5h5M3.4 9A9 9 0 1 1 4 16M12 7v5l3 2',
  help: 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0ZM9.4 9a2.6 2.6 0 1 1 4 2.2c-1 .6-1.4 1-1.4 2.4M12 17h.01',
  plus: 'M12 5v14M5 12h14',
  x: 'm6 6 12 12M18 6 6 18',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  back: 'M20 12H4m7-7-7 7 7 7',
  next: 'm9 5 7 7-7 7',
  reset: 'M3 5v6h6M3 11a9 9 0 1 1 3 8',
  pen: 'm5 16-1 4 4-1L20 7l-3-3zM14 7l3 3M12 20h8',
  list: 'M10 6h11M10 12h11M10 18h11M3 5l1.5 1.5L7 4M3 11l1.5 1.5L7 10M3 17l1.5 1.5L7 16',
  file: 'M14 2.5H6A1.5 1.5 0 0 0 4.5 4v16A1.5 1.5 0 0 0 6 21.5h12a1.5 1.5 0 0 0 1.5-1.5V8L14 2.5ZM14 3v5h5M8.5 12h7m-7 4h5',
  layers: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  sliders: 'M3 7h8m4 0h6M3 17h3m4 0h11M15 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM10 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
  shield: 'm12 2 8 3v6c0 6-5 9-8 11-3-2-8-5-8-11V5l8-3ZM8.5 12l2.5 2.5 4.5-5',
  spark: 'M10 4c1 6 2 8 8 9-6 1-7 2-8 9-1-7-2-8-8-9 6-1 7-3 8-9ZM19 2v6m-3-3h6',
  check: 'm5 12 4.5 4.5L19 7',
  book: 'M12 6C8 3 5 4 2 4v15c3 0 6-1 10 2 4-3 7-2 10-2V4c-3 0-6-1-10 2ZM12 6v15',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  trash: 'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  send: 'M3 11 21 3l-7 18-3-7-8-3ZM11 14 21 3',
  samples: 'M20 6c0 4-16 4-16 0s16-4 16 0Zm0 0v12c0 4-16 4-16 0V6m0 6c0 4 16 4 16 0',
  metrics: 'M4 4v16h17M9 15v-4m5 4V5m5 10V9',
  failures: 'm10.6 4-8 14A1.5 1.5 0 0 0 4 20h16a1.5 1.5 0 0 0 1.4-2l-8-14a1.6 1.6 0 0 0-2.8 0ZM12 9v4m0 3h.01',
  github: 'M10 13a4.5 4.5 0 0 0 6 .5l4-4A4.5 4.5 0 0 0 14 3l-2 2M14 11a4.5 4.5 0 0 0-6-.5l-4 4a4.5 4.5 0 0 0 6 6.5l2-2',
  prompts: 'M3 5h18v14H3zM7 9l3 3-3 3m6 0h4',
  example: 'M10 3h4m-4 0v6l-6 10q0 2 2 2h12q2 0 2-2L14 9V3M8 14h8'
};

function icon(name) {
  return '<svg aria-hidden="true" viewBox="0 0 24 24" class="ico"><path d="' + icons[name] + '"/></svg>'
}
const esc = v => String(v ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#39;');
const btn = (cmd, text, ic, cls = 'link', val = '') => `<button class="${cls}" data-do="${cmd}" data-val="${esc(val)}">${ic?icon(ic):''}${esc(text)}</button>`;
const ib = (cmd, ic, label, val = '') => `<button class="icon" title="${label}" aria-label="${label}" data-do="${cmd}" data-val="${val}">${icon(ic)}</button>`;
document.querySelectorAll('[data-icon]').forEach(b => b.insertAdjacentHTML('afterbegin', icon(b.dataset.icon)));
let sources = [],
  rules = [],
  report = null,
  initial, page = 'home',
  uploadType, questions = [],
  result, filter = 'all',
  records = [],
  busy = false;
try {
  records = JSON.parse(sessionStorage.getItem('cm-reports') || '[]')
} catch {}

function save() {
  try {
    sessionStorage.setItem('cm-reports', JSON.stringify(records))
  } catch {
    toast('浏览器存储不可用，本页刷新后记录将消失。')
  }
}
const title = {
  pass: '通过',
  fail: '未通过',
  review: '待确认',
  all: '全部'
};
const ruleIcon = {
  references: 'book',
  ai: 'shield',
  semantic: 'spark'
};
const meaning = {
  ai: '已填写',
  github: '封面与附录一致',
  semantic: 'AI 语义分析'
};
const limit = r => r.unit ? `≥ ${r.threshold} ${r.unit}` : meaning[r.id];
const main = $('#main'),
  dialog = $('#dialog');
let timer;

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => t.hidden = true, 3500)
}
async function request(path, body) {
  const res = await fetch('/api/' + path, body ? {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(body)
  } : {});
  if (!res.headers.get('content-type')?.includes('json')) throw Error('请检查工作台服务是否正常运行。');
  const d = await res.json();
  if (!res.ok) throw Error(d.error || '请求失败');
  return d
}
async function task(note, fn) {
  if (busy) return;
  busy = true;
  $('#progress').textContent = note;
  $('#loading').hidden = false;
  try {
    await fn()
  } catch (e) {
    toast(e instanceof TypeError ? '连接失败，请检查本地服务。' : e.message);
    console.error(e)
  } finally {
    busy = false;
    $('#loading').hidden = true
  }
}

function modal(label, html, footer = '') {
  dialog.innerHTML = `<div class="modalhead"><h2>${esc(label)}</h2>${ib('close','x','关闭')}</div><div class="modalbody">${html}</div>${footer?'<div class="modalfoot">'+footer+'</div>':''}`;
  if (!dialog.open) dialog.showModal();
}
dialog.addEventListener('click', e => {
  if (e.target === dialog) {
    const r = dialog.getBoundingClientRect();
    if (e.x < r.left || e.x > r.right || e.y < r.top || e.y > r.bottom) dialog.close()
  }
});
const fileSize = n => n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(.1, n / 1024).toFixed(1) + ' KB';

function fileCard(f, i) {
  const ext = f.name.split('.').pop().toLowerCase();
  return `<div class="filecard"><button class="preview" data-do="preview" data-val="${i}">
 <span class="doc ${ext==='pdf'?'pdf':ext==='docx'?'word':'txt'}">${ext==='docx'?'W':ext==='pdf'?'P':'T'}</span>
 <span class="filename"><strong>${esc(f.name)}</strong><small>${fileSize(f.size)} <em>·</em> ${f.text.length.toLocaleString()} 字符</small></span>
 </button><span class="parsed">${icon('check')}已解析</span>${ib('remove','x','移除文件',i)}</div>`
}

function sourceText(p, n = '') {
  return `<blockquote>${esc(p.text)}<small>${n?('['+n+'] '):''}${esc(p.source)} · 正文第 ${p.line} 行</small></blockquote>`
}

function ruleRow(r, i) {
  return `<button class="rule ${r.enabled?'':'off'}" data-do="rule" data-val="${i}">
 <span class="ruleicon">${icon(ruleIcon[r.id]||r.id)}</span><span>${esc(r.title)}</span>
 <small class="${r.unit?'num':''}">${!r.enabled?(r.conflict?'有冲突':'已关闭'):limit(r)}</small>${icon('next')}</button>`
}
// Workspace and secondary views. Escape any text from users or the model.
function home() {
  const n = rules.filter(r => r.enabled).length;
  return `<section class="hero"><div><h1>作业自检工作台</h1><p>对照课程要求，检查报告中的缺漏与不一致。</p>
 ${btn('demo','体验示例报告','example','demo')}</div></section>
 <div class="columns">
 <section class="card inputs"><div class="sectionhead"><h2>${icon('layers')}审查材料</h2>${btn('reset','重置','reset','muted')}</div>
 <div class="lineup"><h3><b>1</b>作业要求</h3>${btn('source','添加文件','plus')}</div>
 <div class="filebox" data-drop="source">${sources.map(fileCard).join('') || '<button class="placeholder" data-do="source">点击添加或拖入任务书、报告模板</button>'}</div>
 <div class="lineup"><h3><b>2</b>待审查报告</h3>${btn('paste',report?'编辑文本':'粘贴文本','pen')}</div>
 ${report?`<div class="filebox filled" data-drop="report">${fileCard(report,-1)}
 <div class="lineup"><small>${report.demo?'虚构示例，仅供体验':'点击文件名预览正文'}</small>${btn('report','更换文件','reset')}</div></div>`:
 `<button class="upload" data-drop="report" data-do="report"><img src="/upload.svg" alt=""><span><strong>点击上传</strong> 或将报告拖到这里</span><small>支持 DOCX、PDF、TXT、MD，单个文件不超过 8 MB</small></button>`}
 <button class="primary run" data-do="run">${icon('spark')}开始智能审查${icon('arrow')}</button>
 </section>
 <section class="card rules"><div class="sectionhead"><h2>${icon('list')}检查清单<samp>${n}</samp></h2>${btn('edit','调整清单','sliders','muted')}</div>
 <div class="rulelist">${rules.map(ruleRow).join('')||'<div class="empty">尚未匹配到支持的检查项。<br>请添加包含数量要求的任务书或报告模板。</div>'}</div>
 <div class="hint">${icon('book')}<span>${rules.some(r=>r.conflict&&!r.enabled)?'存在冲突，请调整清单确认数量':'点击检查项查看要求原文'}</span>${btn('ask','要求问答','chat')}</div></section>
 </div><footer>${icon('shield')}文档仅在本机处理，审查记录仅保留在当前标签页。</footer>`
}

function topbar(name, actions = '') {
  return `<div class="pagehead"><h1>${esc(name)}</h1><div class="actions">${actions}</div></div>`
}

function ask() {
  return topbar('要求问答', btn('clearChat', '清空对话', 'trash', 'muted')) + `
 <div class="card chatbox"><div class="chathead">${icon('book')} 基于 ${sources.length} 份要求文件回答 <small>仅检索课程要求，不读取待审查报告</small></div>
 <div id="messages">${!questions.length?`<div class="welcome">${icon('spark')}<h2>想了解哪项作业要求？</h2>
 <p>回答会附上要求原文，方便你核对。</p><div class="quick">${['评测样本至少要多少条？','参考文献有什么要求？','作业什么时候截止？'].map(q=>btn('quick',q,'','outline',q)).join('')}</div></div>`:
 questions.map(t=>`<div class="question">${esc(t.q)}</div><div class="answer"><strong>${icon('spark')}${t.generated?'本地模型回答':'原文检索'}</strong><p>${esc(t.text)}</p>
 ${t.sources.length?`<details><summary>查看 ${t.sources.length} 条原文依据</summary>${t.sources.map((p,i)=>sourceText(p,i+1)).join('')}</details>`:''}</div>`).join('')}</div>
 <form id="askForm"><input id="q" aria-label="你的问题" maxlength="450" autocomplete="off" required placeholder="输入你想了解的作业要求…"><button class="primary" aria-label="发送问题">${icon('send')}发送</button></form></div>`
}

function historyPage() {
  return topbar('审查记录', records.length ? btn('clearHistory', '清空记录', 'trash', 'muted') : '') + `
 <section class="card history"><p>当前标签页最近的 10 次审查 · 关闭标签页后清除</p>
 ${records.map((r,i)=>`<button data-do="record" data-val="${i}" class="hrow">${icon('file')}<span>${esc(r.name)}<small>${esc(r.date)}</small></span><span>${r.items.filter(it=>it.status==='pass').length} / ${r.items.length} 项通过</span>${icon('next')}</button>`).join('')||'<div class="empty">还没有审查记录。<br>'+btn('home','前往工作台','arrow')+'</div>'}</section>`
}

function summary() {
  const counts = {
    pass: 0,
    fail: 0,
    review: 0,
    all: result.items.length
  };
  result.items.forEach(r => counts[r.status]++);
  return topbar('审查结果', btn('home', '返回工作台', 'back', 'outline') + btn('export', '导出结果', 'download', 'primary')) +
    `<section class="card"><div class="reportname"><div><h2>${icon('file')}${esc(result.name)}</h2>
 <p>${esc(result.date)}　·　${result.seconds} 秒　·　${result.usage.input+result.usage.output} tokens</p></div>
 <div class="totals">${['pass','fail','review'].map(k=>`<div class="${k}"><strong>${counts[k]}</strong>${title[k]}</div>`).join('')}</div></div>
 <div class="filters">${['all','fail','review','pass'].map(k=>btn('filter',title[k]+' '+counts[k],'',filter===k?'selected':'',k)).join('')}</div>
 ${result.items.filter(r=>filter==='all'||filter===r.status).sort((a,b)=>['fail','review','pass'].indexOf(a.status)-['fail','review','pass'].indexOf(b.status)).map(r=>`<details class="finding" ${r.status==='pass'?'':'open'}><summary><span class="pill ${r.status}">${title[r.status]}</span><strong>${esc(r.title)}</strong><span class="summarylim">${limit(r)}</span>${icon('next')}</summary>
 <div class="desc"><p>${esc(r.detail)}</p>${r.advice?'<p class="advice">建议　'+esc(r.advice)+'</p>':''}
 ${r.evidence?'<h4>报告片段</h4><blockquote>'+esc(r.evidence)+'</blockquote>':''}
 <details><summary>要求依据与检查方式</summary><p>${r.id==='semantic'?(r.called?'模型调用了 search_report 检索工具':'关键词检索，未使用模型工具调用'):'本地规则检查'}${r.edited?' · 使用手动确认的数量':''}</p>${r.sources.map(p=>sourceText(p)).join('')}</details></div></details>`).join('')||'<div class="empty">此分类没有检查项。</div>'}
 <p class="fineprint">仅覆盖所选项目，无法核实实验真实性、仓库访问权限或现场演示情况。请结合原文复核。</p></section>`
}

function draw(next = page) {
  page = next;
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.do === (page === 'result' ? 'home' : page)));
  main.innerHTML = ({
    home,
    history: historyPage,
    result: summary,
    ask
  })[page]();
  if (page === 'ask') {
    $('#messages').scrollTop = $('#messages').scrollHeight;
    $('#q').focus()
  }
}
// Updating course documents invalidates both manual adjustments and earlier answers.
function reset() {
  sources = [...initial.sources];
  rules = structuredClone(initial.rules);
  questions = [];
  report = null;
  draw('home')
}
async function replaceSources(next) {
  if (next.length > 5) throw Error('最多添加 5 份要求文件。');
  const r = await request('rules', {
    sources: next
  });
  sources = next;
  rules = r;
  questions = [];
  draw();
}
async function upload(list, type) {
  if (!list.length) return;
  await task('正在解析文档', async () => {
    if (type === 'report' && list.length !== 1) throw Error('每次只能检查一份报告。');
    if (type === 'source' && sources.length + list.length > 5) throw Error('最多添加 5 份要求文件。');
    const added = [];
    for (const f of list) {
      if (f.size > 8388608) throw Error('文件过大，请选择不超过 8 MB 的文件。');
      const url = await new Promise((ok, fail) => {
        const rd = new FileReader();
        rd.onload = () => ok(rd.result);
        rd.onerror = () => fail(Error('文件读取失败'));
        rd.readAsDataURL(f)
      });
      added.push(await request('file', {
        name: f.name,
        content: url.split(',')[1]
      }))
    }
    if (type === 'source') await replaceSources([...sources, ...added]);
    else {
      report = added[0];
      draw()
    }
  })
}

function editRules() {
  const rows = rules.map((r, i) => `<div class="editrow"><label><input type="checkbox" id="c${i}" ${r.enabled?'checked':''}>${esc(r.title)}${r.conflict?'（数量有冲突）':''}</label>
 ${r.unit?`<span>至少 <input aria-label="${r.title}" id="n${i}" type="number" min="1" max="99999" value="${r.threshold}"> ${r.unit}</span>`:''}</div>`).join('');
  modal('调整检查清单', '<p>按任务书确认最低数量。更改要求文件后会重新提取。</p>' + rows, btn('close', '取消', '', 'outline') + btn('apply', '应用', '', 'primary'))
}

function download() {
  const lines = ['CheckMate 作业审查结果', result.name, result.date, '仅检查选定项目，原文与模型判断请自行核验。', '用时 ' + result.seconds + ' 秒，输入 ' + result.usage.input + ' tokens，输出 ' + result.usage.output + ' tokens'];
  if (result.usage.output) lines.push('模型 ' + result.model);
  for (const r of result.items) {
    lines.push('', title[r.status] + '　' + r.title + '（' + limit(r) + '）' + (r.edited ? '  手动设定' : ''), r.detail);
    if (r.advice) lines.push('建议　' + r.advice);
    if (r.evidence) lines.push('报告片段　' + r.evidence);
    r.sources.forEach(p => lines.push(p.source + ' 第 ' + p.line + ' 行　' + p.text))
  }
  const a = document.createElement('a');
  a.download = 'CheckMate_审查结果.txt';
  a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.join('\n')], {
    type: 'text/plain;charset=utf-8'
  }));
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

function askQuestion(q) {
  if (!sources.length) return toast('请先在工作台添加要求文件。');
  if (!q.trim()) return;
  task('正在检索要求原文', async () => {
    const response = await request('ask', {
      sources,
      question: q,
      previous: questions.at(-1)?.q || ''
    });
    questions.push({
      ...response,
      q
    });
    draw('ask')
  })
}

function status(online) {
  initial.online = online;
  const b = $('#status');
  b.classList.toggle('online', online);
  b.innerHTML = '<i></i>' + (online ? (initial.model.startsWith('qwen3:4b') ? 'Qwen3 4B · 本地' : '本地模型在线') : '本地规则模式')
}

function review() {
  if (!report) return toast('请先上传待审查报告，或体验示例报告。');
  const choices = Object.fromEntries(rules.filter(r => r.enabled).map(r => [r.id, r.threshold]));
  if (!Object.keys(choices).length) return toast('请添加要求文件并启用检查项。');
  task('正在核对报告与要求', async () => {
    const data = await request('audit', {
      sources,
      report: report.text,
      choices
    });
    result = {
      ...data,
      date: new Date().toLocaleString('zh-CN', {
        hour12: false
      }),
      name: report.name
    };
    records.unshift(result);
    records = records.slice(0, 10);
    save();
    filter = 'all';
    draw('result');
    window.scrollTo(0, 0)
  })
}

function action(cmd, v) {
  if (!initial || busy) return;
  switch (cmd) {
    case 'ask':
    case 'home':
    case 'history':
      draw(cmd);
      window.scrollTo(0, 0);
      break;
    case 'close':
      dialog.close();
      break;
    case 'help':
      modal('使用帮助', `<h3>1　确认课程要求</h3><p>添加任务书、报告模板，或直接使用当前课程材料。点击右侧检查项查看出处。系统只提取支持的 8 类要求，其他要求请人工核对。</p><h3>2　上传报告</h3><p>支持 DOCX、文本型 PDF、TXT、MD，最多 8 MB 和 8 万字符。扫描件需先识别文字。点击文件名可检查解析内容，行号指解析后的正文。</p><h3>3　审查与复核</h3><p>系统按编号统计文献、失败案例和提示词。模型辅助判断技术取舍，无法确认时请人工复核。修改文件后可重新检查。</p><p>文件在本机处理，刷新后需重新选择。当前标签页最多保留 10 次审查结果，含证据片段，可随时清空。</p>`);
      break;
    case 'model':
      task('检查本地模型', async () => {
        status((await request('status')).online);
        modal('模型与工具', `<h3>${esc(initial.model)}</h3><p>${initial.online?'Ollama 已连接。模型用于要求问答和技术选型分析。':'Ollama 不可用。请在本机启动 Ollama 并确认已安装上述模型，然后点击状态重新检测。'}</p><p>基础检查由独立的本地工具完成。模型不可用时仍可检索原文，语义检查会标为待确认。</p>`)
      });
      break;
    case 'reset':
    case 'clearHistory':
    case 'clearChat':
    case 'replaceDemo': {
      const words = {
        reset: '恢复默认要求并移除当前报告和要求问答？',
        clearHistory: '清除当前标签页的全部审查记录？',
        clearChat: '清空本次问答？',
        replaceDemo: '使用示例替换当前报告？'
      };
      modal('请确认', '<p>' + words[cmd] + '</p>', btn('close', '取消', '', 'outline') + btn('confirm', '确认', '', 'primary', cmd));
      break
    }
    case 'confirm':
      dialog.close();
      if (v === 'reset') reset();
      else if (v === 'clearHistory') {
        records = [];
        save();
        draw()
      } else if (v === 'replaceDemo') {
        report = null;
        action('demo')
      } else {
        questions = [];
        draw()
      }
      break;
    case 'demo':
      if (report && !report.demo) return action('replaceDemo');
      report = {
        name: '校园活动检索助手 · 示例.txt',
        text: initial.example,
        size: new Blob([initial.example]).size,
        demo: true
      };
      draw();
      toast('已载入虚构示例，点击「开始智能审查」体验。');
      break;
    case 'report':
    case 'source':
      uploadType = cmd;
      $('#files').multiple = cmd === 'source';
      $('#files').value = '';
      $('#files').click();
      break;
    case 'remove':
      if (+v === -1) {
        report = null;
        draw()
      } else task('正在更新清单', () => replaceSources(sources.filter((s, i) => i !== +v)));
      break;
    case 'preview': {
      const f = +v === -1 ? report : sources[+v];
      modal(f.name, '<pre>' + esc(f.text) + '</pre>');
      break
    }
    case 'paste':
      modal('报告正文', '<textarea id="paste" maxlength="80000" aria-label="报告正文" placeholder="把报告内容粘贴到这里…">' + esc(report?.text || '') + '</textarea>', btn('close', '取消', '', 'outline') + btn('applyText', '使用这份文本', '', 'primary'));
      $('#paste').focus();
      break;
    case 'applyText': {
      const text = $('#paste').value.trim();
      if (!text) {
        $('#paste').focus();
        break
      }
      report = {
        name: report?.demo ? '编辑后的示例.txt' : '报告正文.txt',
        text,
        size: new Blob([text]).size,
        demo: !!report?.demo
      };
      dialog.close();
      draw();
      break
    }
    case 'rule': {
      const r = rules[+v];
      modal(r.title, `<h3>${r.conflict?'检测到要求冲突，请人工核对数量。':esc(limit(r))}</h3><p>${esc(r.question||'以下摘自作业要求文件。')}</p>${r.sources.map(p=>sourceText(p)).join('')}`, btn('edit', '调整清单', 'sliders', 'primary'));
      break
    }
    case 'edit':
      if (!rules.length) return toast('尚未提取到可调整的要求。');
      editRules();
      break;
    case 'apply': {
      if (!rules.some((r, i) => $('#c' + i).checked)) return modal('至少启用一项检查', '<p>请选择需要审查的内容。</p>', btn('edit', '重新选择', '', 'primary'));
      for (let i = 0; i < rules.length; i++) {
        const n = $('#n' + i);
        if (n && (!n.value || !n.reportValidity())) {
          n.focus();
          return
        }
      }
      rules.forEach((r, i) => {
        r.enabled = $('#c' + i).checked;
        if (r.unit) r.threshold = +$('#n' + i).value
      });
      dialog.close();
      draw();
      break
    }
    case 'run':
      review();
      break;
    case 'quick':
      askQuestion(v);
      break;
    case 'export':
      download();
      break;
    case 'record':
      result = records[+v];
      filter = 'all';
      draw('result');
      break;
    case 'filter':
      filter = v;
      draw('result');
      break;
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('[data-do]');
  if (b) action(b.dataset.do, b.dataset.val)
});
$('#files').onchange = e => upload(Array.from(e.target.files), uploadType);
main.onsubmit = e => {
  e.preventDefault();
  askQuestion($('#q').value)
};
for (const name of ['dragover', 'dragleave', 'drop']) document.addEventListener(name, e => {
  e.preventDefault();
  const el = e.target.closest('[data-drop]');
  if (!el) return;
  el.classList.toggle('drag', name === 'dragover');
  if (name === 'drop') upload(Array.from(e.dataTransfer.files), el.dataset.drop)
});
request('init').then(d => {
  initial = d;
  status(d.online);
  reset()
}).catch(() => {
  main.innerHTML = '<p>未能连接工作台服务，请启动服务后刷新。</p>'
});
