/* ============================================================
   问易 · 周易问卦 — 前端逻辑
   严格对接后端契约：/api/cast · /api/interpret · /api/rate
   ============================================================ */

/* —— 后端地址 ——
   默认：由 Flask 同源托管时用相对路径；以 file:// 打开时回退到本地后端。
   若前端单独托管在其他端口，把下面 OVERRIDE 改成后端地址，如 'http://127.0.0.1:5000'。 */
const API_BASE_OVERRIDE = "";
const API_BASE = API_BASE_OVERRIDE || (location.protocol.startsWith("http") ? "" : "http://127.0.0.1:5000");

const TRIGRAM = { 乾:"☰", 兑:"☱", 离:"☲", 震:"☳", 巽:"☴", 坎:"☵", 艮:"☶", 坤:"☷" };
const THROW_ORD = ["一","二","三","四","五","六"];
const CN_NUM    = ["零","一","二","三","四","五","六"];
const BRANCHES  = "子丑寅卯辰巳午未申酉戌亥";
const SUM_NAME  = { 6:"老阴", 7:"少阳", 8:"少阴", 9:"老阳" };
const SUM_NUM   = { 6:"六", 7:"七", 8:"八", 9:"九" };
const STAR_SVG  = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2.4l2.7 6.22 6.76.57-5.14 4.44 1.55 6.6L12 17.3 6.13 20.83l1.55-6.6L2.54 9.79l6.76-.57z"/></svg>';

const $  = (s, r=document) => r.querySelector(s);
const $$ = (s, r=document) => [...r.querySelectorAll(s)];
const sleep = (ms) => new Promise(r => setTimeout(r, ms));
const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/* ============================================================
   音效 — Web Audio 合成，无外部文件，可离线
   ============================================================ */
const Sound = (() => {
  let ctx = null, master = null, enabled = true;
  try { enabled = localStorage.getItem("yi-sound") !== "off"; } catch (_) {}

  function ensure(){
    if(ctx) return ctx;
    try{
      const AC = window.AudioContext || window.webkitAudioContext;
      ctx = new AC();
      master = ctx.createGain();
      master.gain.value = 0.42;
      master.connect(ctx.destination);
    } catch(_){ ctx = null; }
    return ctx;
  }
  function unlock(){ ensure(); if(ctx && ctx.state === "suspended") ctx.resume(); }
  const ready = () => enabled && ctx && ctx.state === "running";

  // 单个衰减谐波
  function partial(freq, t0, dur, peak, type){
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type || "sine";
    o.frequency.value = freq;
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.exponentialRampToValueAtTime(peak, t0 + 0.004);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g); g.connect(master);
    o.start(t0); o.stop(t0 + dur + 0.03);
  }
  // 带通噪声瞬态（金属/木鱼质感）
  function noise(t0, dur, peak, freq, q){
    const n = Math.max(1, Math.floor(ctx.sampleRate * dur));
    const buf = ctx.createBuffer(1, n, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for(let i = 0; i < n; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / n);
    const src = ctx.createBufferSource(); src.buffer = buf;
    const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.frequency.value = freq; bp.Q.value = q || 4;
    const g = ctx.createGain(); g.gain.value = peak;
    src.connect(bp); bp.connect(g); g.connect(master);
    src.start(t0);
  }

  function coin(){              // 铜钱落定：金属脆响 + 一记轻弹
    if(!ready()) return;
    const t = ctx.currentTime + 0.55;
    const j = () => 1 + (Math.random() * 0.06 - 0.03);
    noise(t, 0.02, 0.18, 4200, 2);
    partial(2550 * j(), t, 0.13, 0.16, "triangle");
    partial(3870 * j(), t, 0.10, 0.10, "triangle");
    partial(5200 * j(), t, 0.08, 0.06, "sine");
    const t2 = t + 0.12;
    partial(2550 * j(), t2, 0.09, 0.07, "triangle");
    noise(t2, 0.015, 0.06, 4000, 2);
  }
  function tick(vol){           // 演卦/成爻：木鱼轻点
    if(!ready()) return;
    const t = ctx.currentTime, v = vol || 0.12;
    noise(t, 0.03, v, 1500, 3);
    partial(420, t, 0.06, v * 0.6, "sine");
  }
  function chime(){             // 卦成：磬鸣
    if(!ready()) return;
    const t = ctx.currentTime + 0.02, f = 523.25;
    const ratios = [1, 2, 2.41, 2.95, 3.94];
    const gains  = [0.22, 0.12, 0.08, 0.05, 0.03];
    const decays = [1.5, 1.2, 0.95, 0.75, 0.6];
    ratios.forEach((r, i) => partial(f * r, t, decays[i], gains[i], "sine"));
  }
  function pluck(n){            // 评分：一记古筝拨弦
    if(!ready()) return;
    const t = ctx.currentTime;
    const scale = [392, 440, 523.25, 587.33, 659.25];
    const f = scale[Math.max(0, Math.min(4, (n || 3) - 1))];
    partial(f, t, 0.5, 0.18, "triangle");
    partial(f * 2, t, 0.3, 0.06, "sine");
  }

  function setEnabled(v){
    enabled = !!v;
    try{ localStorage.setItem("yi-sound", enabled ? "on" : "off"); } catch(_){}
    if(enabled) unlock();
  }
  return {
    unlock, coin, tick, chime, pluck,
    toggle(){ setEnabled(!enabled); return enabled; },
    isEnabled: () => enabled,
  };
})();

const state = { category:"", method:"coins", cast:null, record_id:null, skip:false, rated:false, busy:false };

/* —— DOM —— */
const askForm   = $("#ask-form");
const catBtns   = $$(".cat");
const methodBtns = $$(".method");
const numberExtra = $("#number-extra");
const timeExtra   = $("#time-extra");
const num1El    = $("#num1");
const num2El    = $("#num2");
const timeNowEl = $("#time-now");
const qInput    = $("#question");
const qNow      = $("#q-now");
const castBtn   = $("#cast-btn");
const castTitle = $("#cast-title");
const coinsWrap = $("#coins");
const coinEls   = $$(".coin");
const throwRes  = $("#throw-result");
const derivationEl = $("#derivation");
const castHex   = $("#cast-hexagram");
const skipBtn   = $("#skip-btn");
const toastEl   = $("#toast");
const soundToggle = $("#sound-toggle");

/* 音效开关 */
function syncSoundToggle(){
  const on = Sound.isEnabled();
  soundToggle.classList.toggle("is-off", !on);
  soundToggle.setAttribute("aria-pressed", String(on));
  soundToggle.setAttribute("aria-label", on ? "关闭音效" : "开启音效");
}
soundToggle.addEventListener("click", () => {
  const on = Sound.toggle();
  syncSoundToggle();
  if(on) Sound.tick(0.14);
});
syncSoundToggle();
["pointerdown", "keydown"].forEach(ev => document.addEventListener(ev, () => Sound.unlock(), { once: true }));

/* ============================================================
   通用工具
   ============================================================ */
function goStage(id){
  $$(".stage").forEach(s => s.classList.toggle("is-active", s.id === id));
  window.scrollTo({ top:0, behavior: reduced() ? "auto" : "smooth" });
}

let toastTimer;
function toast(msg, isErr=false){
  toastEl.textContent = msg;
  toastEl.classList.toggle("err", isErr);
  toastEl.hidden = false;
  requestAnimationFrame(() => toastEl.classList.add("show"));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastEl.classList.remove("show");
    setTimeout(() => { toastEl.hidden = true; }, 320);
  }, 3600);
}

async function api(path, body){
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 60000);
  try{
    const res = await fetch(API_BASE + path, {
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    });
    const data = await res.json().catch(() => ({}));
    if(!res.ok) throw new Error(data.error || `请求失败（${res.status}）`);
    return data;
  } finally { clearTimeout(t); }
}

/* ============================================================
   问卦表单
   ============================================================ */
catBtns.forEach((btn, i) => {
  btn.addEventListener("click", () => selectCat(btn));
  btn.addEventListener("keydown", (e) => {
    if(e.key === "ArrowRight" || e.key === "ArrowDown"){ e.preventDefault(); catBtns[(i+1)%catBtns.length].focus(); }
    if(e.key === "ArrowLeft"  || e.key === "ArrowUp"){   e.preventDefault(); catBtns[(i-1+catBtns.length)%catBtns.length].focus(); }
  });
});
function selectCat(btn){
  state.category = btn.dataset.cat;
  catBtns.forEach(b => b.setAttribute("aria-checked", String(b === btn)));
  refreshCastBtn();
}

/* 起卦之法 */
methodBtns.forEach((btn, i) => {
  btn.addEventListener("click", () => selectMethod(btn));
  btn.addEventListener("keydown", (e) => {
    if(e.key === "ArrowRight" || e.key === "ArrowDown"){ e.preventDefault(); methodBtns[(i+1)%methodBtns.length].focus(); }
    if(e.key === "ArrowLeft"  || e.key === "ArrowUp"){   e.preventDefault(); methodBtns[(i-1+methodBtns.length)%methodBtns.length].focus(); }
  });
});
function selectMethod(btn){
  state.method = btn.dataset.method;
  methodBtns.forEach(b => {
    const on = b === btn;
    b.classList.toggle("is-on", on);
    b.setAttribute("aria-checked", String(on));
  });
  numberExtra.hidden = state.method !== "number";
  timeExtra.hidden   = state.method !== "time";
  if(state.method === "time") startClock(); else stopClock();
  refreshCastBtn();
}

let clockTimer = null;
function timeLabel(){
  const d = new Date();
  const zhi = BRANCHES[((d.getHours() + 1) >> 1) % 12];
  const p = (n) => String(n).padStart(2, "0");
  return `此刻 ${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())} · ${zhi}时`;
}
function startClock(){ stopClock(); timeNowEl.textContent = timeLabel(); clockTimer = setInterval(() => { timeNowEl.textContent = timeLabel(); }, 5000); }
function stopClock(){ if(clockTimer){ clearInterval(clockTimer); clockTimer = null; } }

const validNum = (v) => { const n = parseInt(v, 10); return Number.isInteger(n) && n >= 1 && n <= 99999; };
[num1El, num2El].forEach(el => el.addEventListener("input", refreshCastBtn));

qInput.addEventListener("input", () => {
  qNow.textContent = qInput.value.length;
  refreshCastBtn();
});
qInput.addEventListener("keydown", (e) => {
  if((e.metaKey || e.ctrlKey) && e.key === "Enter" && !castBtn.disabled) askForm.requestSubmit();
});
function refreshCastBtn(){
  let ok = state.category && qInput.value.trim().length > 0;
  if(state.method === "number") ok = ok && validNum(num1El.value) && validNum(num2El.value);
  castBtn.disabled = !ok;
}

askForm.addEventListener("submit", (e) => {
  e.preventDefault();
  if(castBtn.disabled || state.busy) return;
  startDivination();
});

/* ============================================================
   卦象渲染（六爻组件）
   ============================================================ */
function makeYao(value, isChanging){
  const yao = document.createElement("div");
  yao.className = "yao" + (isChanging ? " changing" : "");
  if(value === 1){
    yao.innerHTML = '<div class="bar full"></div>';
  } else {
    yao.innerHTML = '<div class="bar half"></div><div class="bar half"></div>';
  }
  if(isChanging){
    const m = document.createElement("span");
    m.className = "mark";
    m.textContent = value === 1 ? "○" : "✕";  // 老阳○（阳变阴） · 老阴✕（阴变阳）
    yao.appendChild(m);
  }
  return yao;
}

function renderHexagram(container, code, changing, { stagger=false } = {}){
  container.innerHTML = "";
  const chg = changing || [];
  for(let i = 0; i < 6; i++){
    const yao = makeYao(code[i], chg.includes(i));
    container.appendChild(yao);
    if(stagger && !reduced()){
      setTimeout(() => yao.classList.add("drawn"), 90 * i);
    } else {
      requestAnimationFrame(() => yao.classList.add("drawn"));
    }
  }
}

/* ============================================================
   起卦主流程
   ============================================================ */
async function startDivination(){
  state.busy = true; state.skip = false;
  castBtn.disabled = true;
  Sound.unlock();
  stopClock();
  resetCastStage();
  goStage("stage-cast");

  const castPayload = { method: state.method };
  if(state.method === "number"){
    castPayload.numbers = [parseInt(num1El.value, 10), parseInt(num2El.value, 10)];
  }

  let cast;
  try{
    cast = await api("/api/cast", castPayload);
  } catch(err){
    toast("起卦失败：" + err.message, true);
    goStage("stage-ask"); state.busy = false; refreshCastBtn();
    return;
  }
  state.cast = cast;

  // 解卦与起卦并行，把大模型时延藏进仪式
  const interpretP = api("/api/interpret", {
    question: qInput.value.trim(),
    category: state.category,
    code: cast.code,
    changing: cast.changing,
  }).catch(err => ({ __error: err.message || "解卦失败" }));

  if(state.method === "coins") await playCoins(cast.code, cast.changing);
  else await playMeihua(cast);

  // 若大模型尚未返回，呈现“卦师凝神”状态
  let pending = true;
  interpretP.then(() => { pending = false; });
  await sleep(0);
  if(pending) showCastingWait();

  const data = await interpretP;
  if(data.__error){
    toast("解卦失败：" + data.__error, true);
    goStage("stage-ask"); state.busy = false; refreshCastBtn();
    return;
  }

  renderResult(cast, data);
  goStage("stage-result");
  revealResult();
  state.busy = false;
}

/* —— 摇钱动画 —— */
function resetCastStage(){
  castHex.innerHTML = "";
  derivationEl.innerHTML = "";
  skipBtn.hidden = false;
  const isCoins = state.method === "coins";
  coinsWrap.hidden = !isCoins;
  throwRes.hidden = !isCoins;
  derivationEl.hidden = isCoins;
  if(isCoins){
    castTitle.textContent = "第 一 爻 ／ 共六摇";
    throwRes.innerHTML = "&nbsp;";
    throwRes.classList.remove("waiting");
    coinEls.forEach(c => {
      const inner = c.querySelector(".coin-inner");
      inner.style.transition = "none";
      inner.style.transform = "rotateY(0deg)";
      c._rot = 0;
    });
  } else {
    castTitle.textContent = state.method === "number" ? "梅花易数 · 以数成卦" : "梅花易数 · 凭此刻成卦";
  }
}

function coinFaces(sum){
  const nFront = sum - 6;                 // 字面（正面=3）数量：6→0,7→1,8→2,9→3
  const arr = [0,1,2].map(k => k < nFront);
  for(let k = arr.length - 1; k > 0; k--){ // 洗牌：哪几枚朝上仅为观感
    const j = Math.floor(Math.random() * (k + 1));
    [arr[k], arr[j]] = [arr[j], arr[k]];
  }
  return arr;
}

function lineInfo(code, changing, i){
  const yang = code[i] === 1;
  const chg  = changing.includes(i);
  const sum  = yang ? (chg ? 9 : 7) : (chg ? 6 : 8);
  return { yang, chg, sum, name: SUM_NAME[sum], num: SUM_NUM[sum], faces: coinFaces(sum) };
}

function setCoinFaces(faces){
  coinEls.forEach((c, k) => {
    const inner = c.querySelector(".coin-inner");
    const want = faces[k] ? 0 : 180;
    inner.style.transition = "none";
    inner.style.transform = `rotateY(${want}deg)`;
    c._rot = want;
  });
}

function tossCoins(faces){
  return new Promise(res => {
    if(reduced()){ setCoinFaces(faces); return res(); }
    Sound.coin();
    coinEls.forEach((c, k) => {
      const inner = c.querySelector(".coin-inner");
      const want = faces[k] ? 0 : 180;
      c.classList.remove("toss"); void c.offsetWidth; c.classList.add("toss");
      let target = (c._rot || 0) + 360 * (3 + k);          // 始终正向多转几圈
      target += ((want - (target % 360)) + 360) % 360;     // 落到正确的面
      c._rot = target;
      inner.style.transition = "transform 1s cubic-bezier(.2,.85,.25,1)";
      inner.style.transform = `rotateY(${target}deg)`;
    });
    setTimeout(() => { coinEls.forEach(c => c.classList.remove("toss")); res(); }, 1010);
  });
}

function showThrow(info){
  throwRes.innerHTML =
    `<span class="num">${info.num}</span> · ${info.name}` +
    (info.chg ? ' <span class="mv">变爻</span>' : "");
}

async function playCoins(code, changing){
  for(let i = 0; i < 6; i++){
    castTitle.textContent = `第 ${THROW_ORD[i]} 爻 ／ 共六摇`;
    const info = lineInfo(code, changing, i);
    if(state.skip){
      setCoinFaces(info.faces);
    } else {
      await tossCoins(info.faces);
      showThrow(info);
    }
    const yao = makeYao(code[i], info.chg);
    castHex.appendChild(yao);
    requestAnimationFrame(() => yao.classList.add("drawn"));
    await sleep(state.skip ? 45 : (reduced() ? 130 : (i === 5 ? 700 : 540)));
  }
  Sound.chime();
  await sleep(state.skip ? 60 : (reduced() ? 150 : 620));
}

function showCastingWait(){
  castTitle.textContent = "卦师凝神解卦中……";
  if(!throwRes.hidden){ throwRes.innerHTML = "稍候片刻"; throwRes.classList.add("waiting"); }
}

skipBtn.addEventListener("click", () => { state.skip = true; skipBtn.hidden = true; });

/* —— 演卦动画（报数 / 凭时）—— */
async function playMeihua(cast){
  const d = cast.cast_detail || {};
  derivationEl.innerHTML = derivationHTML(d);
  const steps = $$(".der-step", derivationEl);
  for(const s of steps){
    s.classList.add("in");
    if(!state.skip && !reduced()) Sound.tick(0.1);
    if(!state.skip) await sleep(reduced() ? 130 : 520);
  }
  await sleep(state.skip ? 60 : (reduced() ? 160 : 420));
  for(let i = 0; i < 6; i++){
    const yao = makeYao(cast.code[i], cast.changing.includes(i));
    castHex.appendChild(yao);
    requestAnimationFrame(() => yao.classList.add("drawn"));
    if(!state.skip && !reduced()) Sound.tick(0.08);
    await sleep(state.skip ? 45 : (reduced() ? 110 : 360));
  }
  Sound.chime();
  await sleep(state.skip ? 70 : (reduced() ? 160 : 560));
}

function triHTML(name, sub){ return `<span class="sym">${TRIGRAM[name] || ""}</span>${name}<small>${sub}</small>`; }
function stepRow(numTxt, opTxt, triInner, isMove){
  return `<div class="der-step${isMove ? " der-move" : ""}">`
    + `<span class="der-num">${numTxt}</span>`
    + `<span class="der-op">${opTxt} <span class="arrow">▸</span></span>`
    + `<span class="der-tri">${triInner}</span></div>`;
}
function derivationHTML(d){
  if(d.method === "number"){
    const n1 = d.numbers[0], n2 = d.numbers[1], sum = n1 + n2;
    return `<div class="der-cap">报 <b>${n1}</b>、<b>${n2}</b> 二数成卦</div>`
      + stepRow(n1, `÷8 余 ${d.upper_num}`, triHTML(d.upper, "上卦"))
      + stepRow(n2, `÷8 余 ${d.lower_num}`, triHTML(d.lower, "下卦"))
      + stepRow(`${n1}+${n2}=${sum}`, `÷6 余 ${d.moving}`, `动第 ${CN_NUM[d.moving]} 爻`, true);
  }
  return `<div class="der-cap">凭此刻 · <b>${d.label}</b></div>`
    + `<div class="der-step der-info"><span class="der-op">年${d.year_zhi}<b>${d.year_zhi_num}</b> · 月<b>${d.month}</b> · 日<b>${d.day}</b> · 时${d.hour_zhi}<b>${d.hour_zhi_num}</b></span></div>`
    + stepRow(d.upper_sum, `÷8 余 ${d.upper_num}`, triHTML(d.upper, "上卦"))
    + stepRow(d.lower_sum, `÷8 余 ${d.lower_num}`, triHTML(d.lower, "下卦"))
    + stepRow(d.lower_sum, `÷6 余 ${d.moving}`, `动第 ${CN_NUM[d.moving]} 爻`, true);
}

/* ============================================================
   解卦结果渲染
   ============================================================ */
function buildGuaCol(tagText, gua, changing, isZhi){
  const col = document.createElement("div");
  col.className = "gua-col" + (isZhi ? " zhi" : "");

  const tag = document.createElement("div");
  tag.className = "gua-tag"; tag.textContent = tagText;

  const hex = document.createElement("div");
  hex.className = "hexagram";
  renderHexagram(hex, gua.code, changing, { stagger:true });

  const seal = document.createElement("div");
  seal.className = "gua-seal"; seal.textContent = gua.name;

  const full = document.createElement("div");
  full.className = "gua-fullname"; full.textContent = gua.full_name;

  const tri = document.createElement("div");
  tri.className = "tri-label";
  tri.innerHTML =
    `<span class="sym">${TRIGRAM[gua.upper] || ""}</span>${gua.upper}上` +
    `&nbsp;&nbsp;<span class="sym">${TRIGRAM[gua.lower] || ""}</span>${gua.lower}下`;

  col.append(tag, hex, seal, full, tri);

  if(gua.gua_ci){
    const ci = document.createElement("div");
    ci.className = "gua-ci"; ci.textContent = gua.gua_ci;
    col.appendChild(ci);
  }
  return col;
}

function parseVerse(line){
  const idx = line.indexOf("：");
  let label = idx >= 0 ? line.slice(0, idx) : "";
  let text  = idx >= 0 ? line.slice(idx + 1) : line;
  let pri = "";
  if(label.includes("（主）")){ pri = "main"; label = label.replace("（主）", ""); }
  else if(label.includes("（辅）")){ pri = "support"; label = label.replace("（辅）", ""); }
  return { label, text, pri };
}

function renderResult(cast, data){
  // 所问
  const rq = $("#result-q");
  rq.innerHTML = "";
  rq.append(document.createTextNode(`所问（${state.category}）　`));
  const b = document.createElement("b"); b.textContent = qInput.value.trim();
  rq.appendChild(b);

  // 卦象台
  const stage = $("#gua-stage");
  stage.innerHTML = "";
  stage.appendChild(buildGuaCol("本卦", data.ben, cast.changing, false));
  if(data.zhi){
    const arrow = document.createElement("div");
    arrow.className = "gua-arrow";
    arrow.innerHTML = "→<small>变之</small>";
    stage.appendChild(arrow);
    stage.appendChild(buildGuaCol("之卦", data.zhi, [], true));
  }

  // 占断规则
  const rl = $("#rule-line");
  rl.innerHTML = "";
  rl.append(document.createTextNode("占断之法　"));
  const rb = document.createElement("b"); rb.textContent = data.rule || "";
  rl.appendChild(rb);

  // 经文
  const sb = $("#scripture-body");
  sb.innerHTML = "";
  const texts = (data.ben && data.ben.key_texts) || [];
  texts.forEach(line => {
    const v = parseVerse(line);
    const verse = document.createElement("div");
    verse.className = "verse" + (v.pri ? " " + v.pri : "");
    const lab = document.createElement("div");
    lab.className = "verse-label";
    lab.textContent = v.label;
    if(v.pri){
      const tag = document.createElement("span");
      tag.className = "tag"; tag.textContent = v.pri === "main" ? "主" : "辅";
      lab.appendChild(tag);
    }
    const txt = document.createElement("div");
    txt.className = "verse-text"; txt.textContent = v.text;
    verse.append(lab, txt);
    sb.appendChild(verse);
  });

  // AI 三段
  $("#r-baihua").textContent  = data.baihua  || "（无）";
  $("#r-jieshuo").textContent = data.jieshuo || "（无）";
  $("#r-jianyi").textContent  = data.jianyi  || "（无）";

  // 起卦方式 + 解读来源
  const badge = $("#model-badge");
  const det = (cast && cast.cast_detail) || {};
  let origin;
  if(det.method === "number") origin = `卦象起于梅花易数 · 报数 ${(det.numbers || []).join("、")}`;
  else if(det.method === "time") origin = `卦象起于梅花易数 · ${det.label || "凭此刻"}`;
  else origin = "卦象起于古法金钱卦 · 三钱六摇";
  const src = data.model_source || "";
  if(src.startsWith("fallback")){
    badge.textContent = `${origin}　※ 本次为本地兜底解读（未连大模型）`;
    badge.classList.add("warn");
  } else {
    badge.textContent = `${origin}　解读由 DeepSeek 依经文生成`;
    badge.classList.remove("warn");
  }

  initStars();
}

function revealResult(){
  const items = $$("#stage-result .reveal");
  items.forEach(el => el.classList.remove("shown"));
  items.forEach((el, i) => setTimeout(() => el.classList.add("shown"), reduced() ? 0 : 95 * i));
}

/* ============================================================
   评分
   ============================================================ */
const starsEl = $("#stars");
const rateHint = $("#rate-hint");

function paintStars(n){
  $$(".star", starsEl).forEach((b, i) => b.classList.toggle("lit", i < n));
}

function initStars(){
  state.rated = false;
  starsEl.classList.remove("locked");
  starsEl.innerHTML = "";
  rateHint.textContent = "轻点星辰，为卦师评判";
  rateHint.classList.remove("done");
  for(let n = 1; n <= 5; n++){
    const b = document.createElement("button");
    b.type = "button"; b.className = "star"; b.dataset.n = n;
    b.setAttribute("role", "radio");
    b.setAttribute("aria-checked", "false");
    b.setAttribute("aria-label", `${n} 星`);
    b.innerHTML = STAR_SVG;
    b.addEventListener("mouseenter", () => { if(!state.rated) paintStars(n); });
    b.addEventListener("focus",      () => { if(!state.rated) paintStars(n); });
    b.addEventListener("mouseleave", () => { if(!state.rated) paintStars(0); });
    b.addEventListener("click",      () => submitRating(n));
    b.addEventListener("keydown", (e) => {
      const all = $$(".star", starsEl);
      if(e.key === "ArrowRight" || e.key === "ArrowUp"){ e.preventDefault(); all[Math.min(n, 4)].focus(); }
      if(e.key === "ArrowLeft"  || e.key === "ArrowDown"){ e.preventDefault(); all[Math.max(n-2, 0)].focus(); }
    });
    starsEl.appendChild(b);
  }
  paintStars(0);
}

async function submitRating(n){
  if(state.rated || state.record_id == null) return;
  state.rated = true;
  Sound.pluck(n);
  starsEl.classList.add("locked");
  $$(".star", starsEl).forEach((b, i) => {
    b.classList.toggle("gold", i < n);
    b.classList.remove("lit");
    b.setAttribute("aria-checked", String(i === n - 1));
  });
  rateHint.textContent = "—— 谢卦师惠评 ——";
  rateHint.classList.add("done");
  try{
    await api("/api/rate", { record_id: state.record_id, rating: n });
  } catch(err){
    rateHint.textContent = "（评分未能送达，但不影响阅卦）";
  }
}

$("#again-btn").addEventListener("click", () => {
  state.cast = null; state.record_id = null; state.rated = false;
  goStage("stage-ask");
  if(state.method === "time") startClock();
  setTimeout(() => qInput.focus(), 300);
});

/* ============================================================
   启动：检测后端
   ============================================================ */
(async function boot(){
  refreshCastBtn();
  qNow.textContent = qInput.value.length;
  const addr = $("#offline-addr");
  if(addr) addr.textContent = (API_BASE || location.host || "127.0.0.1:5000").replace(/^https?:\/\//, "");
  try{
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 4500);
    const res = await fetch(API_BASE + "/api/health", { signal: ctrl.signal });
    clearTimeout(t);
    const d = await res.json();
    if(!d || !d.ok) throw new Error();
  } catch(_){
    $("#offline-banner").hidden = false;
  }
})();
