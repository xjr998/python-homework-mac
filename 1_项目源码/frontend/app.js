/* 所有外部输入使用 textContent，禁止把简历/模型内容拼入 innerHTML。 */
const el = id => document.getElementById(id);
let source = null, posting = false, pollTimer = null;
async function request(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : '请求失败，请检查输入');
  return data;
}
const percent = value => (value * 100).toFixed(1) + '%';
function node(tag, text, className) { const n = document.createElement(tag); n.textContent = text; if(className) n.className = className; return n; }
function log(text) { el('events').textContent += text + '\n'; el('events').scrollTop = el('events').scrollHeight; }
function reset() {
  if(source) source.close(); if(pollTimer) clearTimeout(pollTimer);
  el('events').textContent = ''; el('result').classList.add('hidden');
  document.querySelectorAll('#steps li').forEach(n => n.className = '');
}
function render(run) {
  const r = run.result;
  el('result').classList.remove('hidden');
  el('result-heading').textContent = r.review.passed ? '整理完成，质检通过' : '草稿已生成，请补充真实材料';
  el('run-info').textContent = '任务编号：' + run.run_id + ' · 磁盘目录：outputs/' + run.run_id + '/';
  el('ats').textContent = percent(r.ats.rate); el('ats-detail').textContent = r.ats.hit_count + ' / ' + r.ats.total_count + ' 个关键词，目标 ≥70%';
  const q = r.review.quantification, s = r.review.star;
  el('density').textContent = percent(q.density); el('density-detail').textContent = q.count + ' / ' + q.total + ' 条经历，目标 ≥60%';
  el('star').textContent = percent(s.rate); el('star-detail').textContent = s.complete + ' / ' + s.total + ' 条具有完整原文证据';
  el('review-note').textContent = (r.review.passed ? '指标通过。仍请核实事实、删除待补项后再投递。' : r.review.feedback.join('\n')) + '\n' + r.letter.reference_note;
  el('comparison').replaceChildren();
  r.optimized.bullets.forEach(b => { const pair = node('div','','pair'); const before = node('div',''); before.append(node('small',b.source_id+' / BEFORE'),node('div',b.before)); const after = node('div','','after'); after.append(node('small','AFTER / STAR 整理'),node('div',b.after)); pair.append(before,after); el('comparison').append(pair); });
  el('keywords').replaceChildren();
  r.ats.keyword_results.forEach(k => { const chip=node('span',(k.hit?'✓ ':'待补 ')+k.keyword,'keyword'+(k.hit?' hit':'')); chip.title = '同义词：'+k.aliases.join(' / '); el('keywords').append(chip); });
  el('evidence').textContent = JSON.stringify(r.review.numeric_evidence,null,2);
  el('feedback').textContent = JSON.stringify(r.feedback_history,null,2);
  el('letter').textContent = r.letter.text;
  el('letter-meta').textContent = r.letter.char_count+' 个非空白字符 · '+r.letter.mode;
  el('downloads').replaceChildren();
  r.files.forEach(name => { const a=node('a',name,'download'); a.href='/api/files/'+run.run_id+'/'+encodeURIComponent(name); a.download=name; el('downloads').append(a); });
  el('status').textContent = '产物已落盘。'+(r.review.passed?'质检通过。':'部分指标未达标，报告已标明原因。');
  el('result').scrollIntoView({behavior:'smooth',block:'start'});
}
function finish() { posting=false; el('submit').disabled=false; if(source) source.close(); if(pollTimer) clearTimeout(pollTimer); }
async function check(runId) {
  const run = await request('/api/runs/'+runId);
  if (run.result) { render(run); finish(); return true; }
  if (['failed','interrupted'].includes(run.status)) { finish(); throw new Error(run.error || '任务未完成'); }
  return false;
}
el('form').addEventListener('submit', async event => {
  event.preventDefault(); if(posting) return;
  const file = el('resume').files[0]; if(!file) return;
  if(file.size>8*1024*1024) { el('status').textContent='文件超过8MB，请精简后上传'; return; }
  reset(); posting=true; el('submit').disabled=true; el('status').textContent='正在建立任务与进度连接……';
  try {
    const {run_id:runId}=await request('/api/runs',{method:'POST'});
    localStorage.setItem('q17-last-run',runId);
    // 收到服务端 connected 后才提交，不能把 EventSource 的构造完成视为连接已就绪。
    await new Promise((resolve,reject) => {
      source=new EventSource('/api/events?run_id='+runId);
      const timer=setTimeout(()=>{source.close(); reject(new Error('进度连接超时，请重试'));},15000);
      source.addEventListener('connected',()=>{clearTimeout(timer); resolve();},{once:true});
      source.onmessage=async e=>{
        const data=JSON.parse(e.data); if(data.run_id!==runId) return;
        log((data.agent||data.type)+(data.message?'：'+data.message:''));
        if(data.agent) { const n=document.querySelector('[data-agent="'+data.agent+'"]'); if(n) n.className=data.type==='agent_started'?'active':'done'; }
        if(data.type==='feedback') log('质检回灌：'+data.reasons.join('；'));
        if(data.type==='done'||data.type==='failed') { try{await check(runId);}catch(err){el('status').textContent=err.message;} }
      };
    });
    const form=new FormData(); form.set('run_id',runId); form.set('resume',file); form.set('jd',el('jd').value); form.set('online',String(el('online').checked));
    await request('/api/generate',{method:'POST',body:form});
    if(posting) {
      el('status').textContent='任务处理中。在线模式每次API调用设有超时，异常会降级；无需重复提交。';
      const poll=async()=>{try{if(await check(runId))return;}catch(err){el('status').textContent=err.message;if(!posting)return;}if(posting)pollTimer=setTimeout(poll,3000);};
      pollTimer=setTimeout(poll,3000);
    }
  } catch(error) { finish(); el('status').textContent=error.message; }
});
el('example').addEventListener('click',()=>{ el('jd').value='模拟岗位：Python数据分析实习生\n岗位职责\n使用Python、SQL、pandas完成数据清洗、数据分析和可视化，参与团队协作。\n任职要求\n本科，熟悉Python、SQL、pandas、Excel，具备沟通能力。'; });
const previous=localStorage.getItem('q17-last-run');
if(previous && /^[0-9a-f-]{36}$/.test(previous)) {
  request('/api/runs/'+previous).then(run=>{if(run.result) render(run); else if(run.status==='running') {el('status').textContent='发现未完成任务，正在恢复状态……'; posting=true;el('submit').disabled=true;const poll=async()=>{try{if(await check(previous))return;}catch(err){el('status').textContent=err.message;if(!posting)return;}pollTimer=setTimeout(poll,3000);};poll();}}).catch(()=>{});
}
