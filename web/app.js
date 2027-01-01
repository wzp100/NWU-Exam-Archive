const $ = selector => document.querySelector(selector)
const repo = 'https://github.com/wzp100/NWU-Exam-Archive'
const gitee = 'https://gitee.com/tiantian999/nwu-exam-archive'
const title = document.title
const paths = {
  up:'M6 18 18 6M6 6h12v12', plus:'M5 12h14M12 5v14',
  github:'<path fill="currentColor" stroke="none" d="M12 .6A11.7 11.7 0 0 0 8.3 23.4c.6.1.8-.25.8-.57v-2.2c-3.3.73-4-1.4-4-1.4-.53-1.4-1.3-1.7-1.3-1.7-1.07-.73.09-.73.09-.73 1.2.09 1.83 1.24 1.83 1.24 1.07 1.83 2.8 1.3 3.45 1 .11-.78.42-1.3.76-1.6-2.6-.29-5.33-1.3-5.33-5.8 0-1.3.46-2.35 1.2-3.16-.11-.3-.5-1.5.12-3.1 0 0 .98-.31 3.22 1.21a11 11 0 0 1 5.85 0c2.24-1.52 3.22-1.2 3.22-1.2.64 1.6.24 2.8.12 3.1a4.6 4.6 0 0 1 1.21 3.15c0 4.52-2.75 5.5-5.36 5.8.43.36.8 1.08.8 2.18v3.21c0 .32.22.68.82.57A11.7 11.7 0 0 0 12 .6Z"/>',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
  reset:'M3 10a9 9 0 1 1 2 8M3 4v6h6',sort:'M3 5h12M3 11h9M3 17h6M18 5v15l-4-4m4 4 4-4',
  grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  list:'M3 5h1M3 12h1M3 19h1M8 5h13M8 12h13M8 19h13',
  down:'M6 9l6 6 6-6',bookmark:'M5 4q0-1 1-1h12q1 0 1 1v17l-7-4.5L5 21Z',
  school:'M2 9l10-6 10 6zM3 21h18M5 12v6m5-6v6m4-6v6m5-6v6',
  user:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4.5 21a7.5 6 0 1 1 15 0',
  paper:'M5 21V3h9l5 5v13ZM14 3v6h5M8.5 13h7M8.5 17H14',
  answer:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
  both:'M2 4h20v16H2ZM12 4v16',back:'M20 12H4m7-7-7 7 7 7',close:'M5 5l14 14M5 19 19 5',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v6M12 7v.6',
  expand:'M4 9V4h5M4 15v5h5M20 9V4h-5M20 15v5h-5',download:'M12 3v12l-5-5m5 5 5-5M4 15v5h16v-5',
  dsp:'M2 12h2m2-5v10m4-14v18m4-15v12m4-9v6m3-3h1',
  analog:'M2 6h6l3 5h6M2 18h6l3-5h6M2 12h4M21 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM14 4h7M14 20h7',
  discrete:'M10 6 5 16m9-10 5 10M7 18h10M15 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM7 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm16 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  physics:'<ellipse cx="12" cy="12" rx="11" ry="4.6" transform="rotate(-45 12 12)"/><ellipse cx="12" cy="12" rx="11" ry="4.6" transform="rotate(45 12 12)"/><circle cx="12" cy="12" r="1"/>',
  calculus:'M6 19c2 4 5 2 5-2L13 7c0-4 3-6 5-2M7 12h10',
  analysis:'M3 18h18M6 21V3M3 15C9 15 9 6 15 6h6M9 12h9v6',
  probability:'M2 19h20M2 16C8 16 8 4 12 4s4 12 10 12M12 18v-2m0-3v-2m0-3V6',
  engineering:'M7 3H3v18h4M17 3h4v18h-4M8 8h1m6 0h1M8 16h1m6 0h1',
  digital:'M3 7h4m-4 10h4M7 4h4a8 8 0 0 1 0 16H7ZM19 12h3',
  history:'M12 6C9 4 6 4 2 4v14c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2Zm0 0v14M5 8l4 .6M5 12l4 .6M15 8.6l4-.6m-4 4.6 4-.6',
  circuit:'M8 5H3v14h7m4 0h7V5h-5M8 3h8v4H8zM10 15v8m4-6v4',
  ethics:'M12 3v18m-5 0h10M3 7l9-2 9 2M5 7l-3 7a4 4 0 0 0 6 0L5 7Zm14 0-3 7a4 4 0 0 0 6 0l-3-7Z'
}
function icon(name) {
  const path = paths[name] || paths.paper
  return `<svg viewBox="0 0 24 24" aria-hidden="true">${path.startsWith('<') ? path : '<path d="'+path+'"/>'}</svg>`
}
document.querySelectorAll('[data-icon]').forEach(el => el.outerHTML = icon(el.dataset.icon))
const read = key => { try { return localStorage.getItem('nwu.'+key) } catch { return null } }
function save(key, value) {
  try { localStorage.setItem('nwu.'+key,value) } catch { notify('当前浏览器仅能在本次访问保留设置') }
}
let timer
function notify(msg) {
  $('#toast').textContent = msg
  $('#toast').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => $('#toast').hidden = true, 2200)
}
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const variantLabel = v => /^[A-Z]$/.test(v) ? v + ' 卷' : v
const period = r => `${r.year} · ${r.term == null ? '学期未列' : '第 '+r.term+' 学期'}`
function fieldValues(r,key) {
  if (key==='year' && r.yearCandidates) return [r.year,...r.yearCandidates]
  if (key==='term') return [r.term == null ? '学期未列' : '第'+r.term+'学期']
  if (key==='variant' && r.examType==='期中') return []
  if (key==='tags') return r.tags
  return [r[key]]
}
const assessment = r => [r.examType,...fieldValues(r,'variant').map(variantLabel)].join(' ')
const meta = r => `${period(r)} · ${assessment(r)}`
const identity = r => [r.course,r.yearCandidates?.join('、'),meta(r),r.school,r.tag,r.dept,r.date].filter(Boolean).join(' ')
function labels(r) {
  const tags = r.tags.filter(t=>!r.course.includes(t) && !r.tags.some(u=>u!==t && u.includes(t)))
  return `<div class="labels"><span class="${r.school==='校属待核'?'pending':'campus'}">${esc(r.school)}</span>${tags.map(t=>
    `<span class="${t==='残卷'?'pending':''}">${esc(t)}</span>`).join('')}</div>`
}
const saved = new Set((read('saved') || '').split(',').filter(Boolean))
let rows, current, mode, scrollYBefore = 0, view = read('view') === 'list' ? 'list' : 'grid'
const fields = {school:'学校',examType:'类型',course:'课程',tags:'标签',year:'学年',term:'学期',dept:'院系',variant:'卷别'}
const modes = {paper:'试卷',answer:'答案',both:'对照'}
const route = (r, kind) => '#' + r.id + '/' + kind
const favorite = () => location.hash === '#saved'
const options = key => [...new Set(rows.flatMap(r=>fieldValues(r,key)))]

function filters() {
  $('#stats').innerHTML = [[options('course').length,'门课程'],[rows.length,'套试卷'],[rows.filter(r=>r.answer).length,'份参考答案']]
    .map(([n,unit]) => `<span><b>${n}</b> ${unit}</span>`).join('')
  for (const [key, name] of Object.entries(fields)) {
    const values = options(key)
    if (key==='year') values.sort().reverse()
    if (['tags','course','dept','term'].includes(key)) values.sort((a,b)=>a.localeCompare(b,'zh-CN',{numeric:true}))
    if (key==='tags') {
      const count = new Map(values.map(t=>[t,rows.filter(r=>r.tags.includes(t)).length]))
      values.sort((a,b)=>count.get(b)-count.get(a))
    }
    $('#selects').insertAdjacentHTML('beforeend',`<label><select id="${key}" aria-label="${key==='examType'?'考试类型':name}">
      <option value="">全部${name}</option>${values.map(v=>`<option value="${esc(v)}">${esc(key==='variant'?variantLabel(v):v)}</option>`).join('')}
      </select>${icon('down')}</label>`)
  }
  $('#selects').onchange = $('#sort').onchange = $('#search').oninput = render
  $('#reset').onclick = () => {
    $('#search').value = ''
    Object.keys(fields).forEach(k => $('#'+k).value = '')
    render()
  }
  for (const v of ['list','grid']) $('#'+v).onclick = () => { view = v; save('view',view); render() }
  document.addEventListener('keydown', e => {
    if (!current && e.key==='/' && e.target.tagName!=='INPUT' && !e.ctrlKey && !e.metaKey) {
      e.preventDefault()
      $('#search').focus()
    }
  })
}

function card(r) {
  const type = r.id.split('-')[0]
  const course = r.course.split('（')[0]
  const level = r.course.slice(course.length)
  const buttons = Object.keys(modes).filter(k=>k==='paper' || r.answer).map(k =>
    `<a class="${k}" href="${route(r,k)}" aria-label="${esc(identity(r)+' '+modes[k])}">${icon(k)}${modes[k]}</a>`).join('')
  const byline = r.missingByline ? '出题信息未显示' : esc(r.dept)+icon('user')+'<span>'+esc(r.author)+'</span>'
  return `<article>
    <div class="subject">
      <div class="badge ${type}">${icon(type)}</div>
      <div><h3><a href="${route(r,'paper')}">${esc(course)}<small>${esc(level)}</small></a></h3>
      <div class="meta">${r.yearCandidates ? esc(r.yearCandidates.join('、'))+'<br>' : ''}${esc(period(r))} · <b>${esc(assessment(r))}</b></div></div>
    </div>
    <button class="bookmark" data-id="${r.id}" aria-label="收藏${esc(identity(r))}" title="${saved.has(r.id)?'取消收藏':'收藏'}" aria-pressed="${saved.has(r.id)}">${icon('bookmark')}</button>
    <div class="facts">
      ${labels(r)}
      <div class="byline">${icon('school')}${byline}</div>
      <div class="topics" title="${esc(r.topics)}">${esc(r.topics)}</div>
    </div>
    <div class="actions">${buttons}</div>
  </article>`
}

function render() {
  const norm = s => s.toLowerCase().replace(/[\s–—-]/g,'')
  const words = $('#search').value.trim().split(/\s+/).map(norm)
  const midterm = $('#examType').value==='期中'
  $('#variant').disabled = midterm
  if (midterm) $('#variant').value = ''
  const active = Object.keys(fields).filter(k => $('#'+k).value)
  for (const k of Object.keys(fields)) $('#'+k).classList.toggle('chosen',active.includes(k))
  $('#reset').disabled = !active.length && !$('#search').value
  const found = rows.filter(r=>{
    const data = norm([identity(r),r.exam,...r.tags,r.author,r.topics,r.note].join('|'))
    return (!favorite() || saved.has(r.id)) && active.every(k=>fieldValues(r,k).includes($('#'+k).value))
      && words.every(w=>data.includes(w))
  })
  const sort = $('#sort').value
  found.sort((a,b)=>{
    if (sort!=='subject' && (a.year==='学年待核') !== (b.year==='学年待核')) return a.year==='学年待核'?1:-1
    const byTime = a.year.localeCompare(b.year) || (a.term??0)-(b.term??0)
    return sort==='subject' ? a.course.localeCompare(b.course,'zh-CN') || -byTime : sort==='old'?byTime:-byTime
  })
  $('#count').textContent = found.length + ' 套'
  $('#heading').textContent = favorite()?'我的收藏':$('#reset').disabled?'全部试卷':'筛选结果'
  for (const k of ['grid','list']) $('#'+k).setAttribute('aria-pressed',view===k)
  const results = $('#results')
  results.className = view
  results.innerHTML = found.map(card).join('')
  if (!found.length) {
    const none = favorite() && !rows.some(r=>saved.has(r.id))
    results.innerHTML = '<div class="empty">'+(none?'收藏后可在这台设备上快速找到试卷。<a href="#">浏览全部试卷</a>':'没有找到匹配的试卷。<button>清空筛选</button>')+'</div>'
    if (!none) $('.empty button').onclick = $('#reset').onclick
  }
}
$('#results').onclick = event => {
  const button = event.target.closest('.bookmark')
  if (!button) return
  const id = button.dataset.id
  if (saved.has(id)) saved.delete(id)
  else saved.add(id)
  save('saved',[...saved].join(','))
  render()
  $('#results [data-id="'+id+'"]')?.focus({preventScroll:true})
}

$('#back').onclick = () => { location.hash = '' }
const panes = $('#panes')
function openReader(r, next) {
  if (!current) scrollYBefore = window.scrollY
  if (current !== r) panes.replaceChildren()
  current = r
  mode = next
  document.title = r.course+' '+r.year+' · '+modes[mode]+' | 西北大学试卷库'
  $('#library').hidden = true
  $('#reader').hidden = false
  $('.reader-title strong').textContent = r.course
  const exam = document.createElement('span')
  exam.textContent = assessment(r)+' · '+r.school
  $('.reader-title small').replaceChildren(period(r), exam)
  $('#modes').innerHTML = Object.keys(modes).filter(k=>k==='paper'||r.answer).map(k=>
    `<a href="${route(r,k)}" aria-current="${mode===k?'page':'false'}">${icon(k)}${modes[k]}</a>`).join('')
  panes.className = mode
  for (const kind of ['paper','answer']) {
    const visible = mode==='both' || mode===kind
    let panel = $('#pane-'+kind)
    if (!panel && visible) {
      panel = document.createElement('div')
      panel.id = 'pane-'+kind
      const file = new URL(r[kind], location.href)
      const viewer = new URL('pdfjs/web/viewer.html',location.href)
      viewer.searchParams.set('file',file.pathname)
      viewer.hash = 'zoom=page-width'
      const frame = document.createElement('iframe')
      frame.title = r.course+' '+modes[kind]
      frame.allow = 'fullscreen'
      frame.src = viewer.href
      panel.append(frame)
      panes.append(panel)
    }
    if (panel) panel.hidden = !visible
  }
  $('#download').title = mode==='both'?'选择下载文件':'下载'+modes[mode]
}
function details() {
  const r = current
  $('#dialogTitle').textContent = r.course
  const source = r.examInfo?.school
  const school = !source ? r.school+'（按目录归属）' : source===r.school ? source : r.school+'（'+source+'校名）'
  const fields = {'学校':school,'考试类型':r.exam}
  if (r.tags.length) fields['标签'] = r.tags.join(' · ')
  Object.assign(fields,{'出题院系':r.dept,'出题人':r.author,'出题日期':r.date,'考点':r.topics,'原卷说明':r.note})
  if (r.yearCandidates) fields['待核学年'] = r.yearCandidates.join('、')
  if (r.answer) fields['参考答案'] = r.credit+'（非官方）'
  $('#description').innerHTML = `<p>${esc(meta(r))}</p><dl>${Object.entries(fields).map(([k,v])=>
    '<dt>'+k+'</dt><dd>'+esc(v)+'</dd>').join('')}</dl>`+
    ['paper','answer'].filter(k=>r[k]).map(k=>`<p class="files">
    <a download="${esc(r[k+'Path'].split('/').pop())}" href="${r[k]}">${icon('download')}${modes[k]} PDF</a>
    <a href="${gitee}/raw/main/${encodeURI(r[k+'Path'])}">Gitee 备用</a>
    <a href="${repo}/blob/main/${encodeURI(r[k+'Path'].replace(/[^/]+$/, 'main.tex'))}">LaTeX</a></p>`).join('')+
    `<a href="${repo}/issues/new?template=correction.yml" target="_blank" rel="noopener">报告错误 ↗</a>`
  $('#details').showModal()
}
$('#info').onclick = details
$('#download').onclick = () => {
  if (mode==='both') return details()
  const a = document.createElement('a')
  a.href = current[mode]
  a.download = current[mode+'Path'].split('/').pop()
  a.click()
}
$('#fullscreen').hidden = !document.fullscreenEnabled
$('#fullscreen').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await $('#reader').requestFullscreen()
  } catch { notify('当前浏览器未允许全屏') }
}
function navigate() {
  $('#details').close()
  const [id, kind] = location.hash.slice(1).split('/')
  const row = rows.find(r=>r.id===id)
  if (row && Object.hasOwn(modes,kind) && (kind==='paper' || row.answer)) {
    return openReader(row,kind)
  }
  if (document.fullscreenElement) document.exitFullscreen()
  const returning = !!current
  current = null
  panes.replaceChildren()
  $('#library').hidden = false
  $('#reader').hidden = true
  document.title = title
  $('#all').setAttribute('aria-current',favorite()?'false':'page')
  $('#saved').setAttribute('aria-current',favorite()?'page':'false')
  const favoriteSection = favorite() ? 'saved' : ''
  $('#back').onclick = () => { location.hash = favoriteSection }
  render()
  window.scrollTo(0, returning ? scrollYBefore : 0)
  if (id && id!=='saved') notify('没有找到这份资料，请从目录重新选择')
}
try {
  const data = await fetch('catalog.json')
  if (!data.ok) throw Error(data.status)
  rows = await data.json()
  filters()
  history.scrollRestoration = 'manual'
  window.addEventListener('hashchange',navigate)
  navigate()
} catch (error) {
  console.error(error)
  $('#results').innerHTML = '<div class="empty">目录加载失败，请刷新重试或前往 <a href="'+gitee+'">Gitee 仓库</a>。</div>'
}
