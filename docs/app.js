{
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf = (x, d = 2) => x == null ? '–' : x.toLocaleString('de-DE', {minimumFractionDigits: d, maximumFractionDigits: d});
const pct = (x, d = 1) => x == null ? '–' : (x > 0 ? '+' : '') + nf(x * 100, d) + ' %';
const cls = x => x == null ? '' : x >= 0 ? 'up' : 'down';
const fmtTime = iso => new Date(iso).toLocaleString('de-DE', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'});
let D = null, P = null, M = null;
const st = {period: '1M', klasse: 'alle', einst: 'alle', q: '', nq: '', ntopic: '', ntend: '', nhours: 48, sort: ['Chance', -1]};
try { Object.assign(st, JSON.parse(localStorage.getItem('fa-st') || '{}')); } catch (e) {}
const save = () => { try { localStorage.setItem('fa-st', JSON.stringify(st)); } catch (e) {} };

async function load(force) {
  const q = force ? '?t=' + Date.now() : '';
  const [d, p, m] = await Promise.all(['data', 'prices', 'macro'].map(f => fetch('data/' + f + '.json' + q, {cache: force ? 'reload' : 'default'}).then(r => r.json())));
  D = d; P = p; M = m;
  const age = (Date.now() - new Date(D.stand)) / 36e5;
  $('#stand').textContent = 'Stand ' + new Date(D.stand).toLocaleString('de-DE', {weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'}) + (age > 6 ? ' · älter als 6 Std.' : '');
  render();
}

function view() { const h = location.hash.slice(1); return ['ueberblick', 'chancen', 'maerkte', 'news', 'makro', 'quellen'].includes(h) ? h : 'ueberblick'; }
function render() {
  if (!D) return;
  const v = view();
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('on', a.dataset.v === v));
  $('#main').innerHTML = ({ueberblick, chancen, maerkte, news, makro, quellen})[v]();
  bind(v);
  drawCharts();
}

const W = () => D.werte;
const byT = t => D.werte.find(w => w.Ticker === t);
const dotc = p => p < -0.2 ? 'd-g' : p < 0.4 ? 'd-y' : 'd-r';
const AMP = {gruen: 'Risikoumfeld entspannt', gelb: 'Gemischtes Umfeld, selektiv vorgehen', rot: 'Erhöhtes Risiko, eher defensiv', unbekannt: 'Zu wenig Daten'};

function item(w, main) {
  return `<div class="item" data-t="${esc(w.Ticker)}"><span class="tag t-${esc(w.Einstufung)}">${esc(w.Einstufung)}</span><b>${esc(w.Name)}</b> <span class="mute">${main}</span><div class="why">${esc(w['Begründung'])}</div></div>`;
}
function topicBars(rows) {
  if (!rows || !rows.length) return '<p class="mute">Keine Themen erkannt.</p>';
  const mx = Math.max(...rows.map(r => r.Artikel));
  return `<div class="bars topic">${rows.map(r => {
    const s = r.Stimmung, col = s > 0.08 ? 'var(--up)' : s < -0.08 ? 'var(--down)' : 'var(--warn)';
    return `<div class="row"><span>${esc(r.Themen)}</span><div class="track"><div class="bar" style="left:0;width:${r.Artikel / mx * 100}%;background:${col}"></div></div><span class="num">${r.Artikel}</span></div>`;
  }).join('')}</div><p class="mute">Länge = Anzahl Artikel. Farbe = Stimmung: grün positiv, gelb gemischt, rot negativ.</p>`;
}

function ueberblick() {
  const r = D.regime, a = {'grün': 'gruen', gelb: 'gelb', rot: 'rot'}[r.Ampel] || 'unbekannt';
  const keys = ['^GSPC', '^GDAXI', '^STOXX50E', '^N225', 'GC=F', 'BZ=F', 'EURUSD=X', 'BTC-USD'].map(byT).filter(Boolean);
  const ch = W().filter(w => w.Einstufung === 'Chance').sort((x, y) => y.Chance - x.Chance).slice(0, 6);
  const top = ch.length ? ch : [...W()].sort((x, y) => y.Chance - x.Chance).slice(0, 6);
  const rk = [...W()].sort((x, y) => y.Risiko - x.Risiko).slice(0, 6);
  return `<div class="hero">
    <div><div class="ampel ${a}"><div>Marktlage</div><div class="big">${esc(r.Ampel.toUpperCase())}</div><div>${AMP[a]}</div></div>
      ${r.Signale.map(s => `<div class="sig"><span class="dot ${dotc(s.punkte)}"></span><div><b>${esc(s.name)}</b>: ${esc(s.wert)}<div class="mute">${esc(s.info)}</div></div></div>`).join('')}</div>
    <div><div class="kpis">${keys.map(w => `<div class="kpi" data-t="${esc(w.Ticker)}"><div class="n">${esc(w.Name)}</div><div class="v">${nf(w.Kurs)}</div><div class="${cls(w['1T'])}">${pct(w['1T'], 2)} heute</div><div class="mute">${pct(w['1M'])} 1 Monat</div></div>`).join('')}</div>
      <h3>Worüber die Welt spricht (24 Std.)</h3>${topicBars(D.themen['24'])}</div>
  </div>
  <div class="grid"><div><h2>Stärkste Chancen</h2>${top.map(w => item(w, `Chance ${w.Chance} · Risiko ${w.Risiko}`)).join('')}</div>
  <div><h2>Größte Risiken</h2>${rk.map(w => item(w, `Risiko ${w.Risiko} · Chance ${w.Chance}`)).join('')}</div></div>`;
}

const KL = () => ['alle', ...new Set(W().map(w => w.Klasse))];
function filtered() {
  return W().filter(w => (st.klasse === 'alle' || w.Klasse === st.klasse) && (st.einst === 'alle' || w.Einstufung === st.einst)
    && (!st.q || (w.Name + ' ' + w.Ticker + ' ' + w.Region).toLowerCase().includes(st.q.toLowerCase())));
}
function segs(id, opts, cur) { return `<div class="seg" id="${id}">${opts.map(o => `<button data-v="${esc(o)}" class="${o === cur ? 'on' : ''}">${esc(o === 'alle' ? 'Alle' : o)}</button>`).join('')}</div>`; }

function chancen() {
  const f = filtered();
  const [k, dir] = st.sort;
  const rows = [...f].sort((a, b) => ((a[k] ?? -1e9) > (b[k] ?? -1e9) ? 1 : -1) * dir);
  const cols = [['Name', 'Wert', 0], ['Einstufung', 'Einstufung', 0], ['Chance', 'Chance', 1], ['Risiko', 'Risiko', 1], ['1M', '1 Mon.', 2], ['6M', '6 Mon.', 2], ['RSI 14', 'RSI', 3], ['Vola 1J', 'Schwankung', 2], ['News 72h', 'News', 3]];
  const cell = (w, c) => c[2] === 1 ? `<td class="r">${w[c[0]]}</td>` : c[2] === 2 ? `<td class="r ${c[0] === 'Vola 1J' ? '' : cls(w[c[0]])}">${pct(w[c[0]])}</td>` : c[2] === 3 ? `<td class="r">${w[c[0]] == null ? '–' : nf(w[c[0]], 0)}</td>` : c[0] === 'Einstufung' ? `<td><span class="tag t-${esc(w.Einstufung)}">${esc(w.Einstufung)}</span></td>` : `<td><b>${esc(w.Name)}</b> <span class="mute">${esc(w.Ticker)}</span></td>`;
  return `<h2>Chancen &amp; Risiken</h2>
  <p class="mute">Chancen-Score: Trend, risikobereinigtes Momentum im Vergleich zur eigenen Anlageklasse, Rücksetzer im Aufwärtstrend, Nachrichtenlage. Risiko-Score: Schwankung, Verlust vom Hoch, Trendbruch, steigende Volatilität, Marktabhängigkeit, Überhitzung, negative Nachrichten. Antippen zeigt Details.</p>
  <div class="ctrl">${segs('s-einst', ['alle', 'Chance', 'Beobachten', 'Vorsicht'], st.einst)}</div>
  <div class="ctrl">${segs('s-kl', KL(), st.klasse)}</div>
  <div class="ctrl"><input id="q" type="search" placeholder="Suche nach Name, Ticker, Region" value="${esc(st.q)}"></div>
  <svg id="scatter" class="chart" style="height:340px" aria-label="Chance gegen Risiko"></svg>
  <p class="mute">Oben links (grünes Feld) = hohe Chance bei begrenztem Risiko.</p>
  <div class="scroll"><table><thead><tr>${cols.map(c => `<th class="${c[2] ? 'r' : ''}" data-k="${esc(c[0])}">${c[1]}${k === c[0] ? (dir < 0 ? ' ↓' : ' ↑') : ''}</th>`).join('')}</tr></thead>
  <tbody>${rows.map(w => `<tr data-t="${esc(w.Ticker)}">${cols.map(c => cell(w, c)).join('')}</tr>`).join('')}</tbody></table></div>`;
}

function maerkte() {
  const p = st.period;
  const groups = KL().slice(1).filter(k => st.klasse === 'alle' || k === st.klasse);
  return `<h2>Märkte</h2><div class="ctrl">${segs('s-per', ['1T', '1W', '1M', '3M', '6M', 'YTD', '1J'], p)}</div><div class="ctrl">${segs('s-kl', KL(), st.klasse)}</div>
  ${groups.map(g => {
    const ws = W().filter(w => w.Klasse === g && w[p] != null).sort((a, b) => b[p] - a[p]);
    const mx = Math.max(0.001, ...ws.map(w => Math.abs(w[p])));
    return `<h3>${esc(g)}</h3><div class="bars">${ws.map(w => {
      const x = w[p] / mx * 50;
      return `<div class="row" data-t="${esc(w.Ticker)}"><span>${esc(w.Name)}</span><div class="track"><div class="mid"></div><div class="bar" style="left:${x >= 0 ? 50 : 50 + x}%;width:${Math.abs(x)}%;background:${x >= 0 ? 'var(--up)' : 'var(--down)'}"></div></div><span class="num ${cls(w[p])}">${pct(w[p])}</span></div>`;
    }).join('')}</div>`;
  }).join('')}
  <h3>Börsentabelle</h3><div class="scroll"><table><thead><tr><th>Wert</th><th class="r">Kurs</th><th class="r">Heute</th><th class="r">1 Woche</th><th class="r">1 Monat</th><th class="r">Lfd. Jahr</th><th class="r">1 Jahr</th><th class="r">Vom Hoch</th><th class="r">RSI</th><th>Trend</th></tr></thead><tbody>
  ${W().filter(w => st.klasse === 'alle' || w.Klasse === st.klasse).map(w => `<tr data-t="${esc(w.Ticker)}"><td><b>${esc(w.Name)}</b> <span class="mute">${esc(w.Ticker)}</span></td><td class="r">${nf(w.Kurs)}</td>${['1T', '1W', '1M', 'YTD', '1J', 'Abstand 52W-Hoch'].map(k => `<td class="r ${cls(w[k])}">${pct(w[k])}</td>`).join('')}<td class="r">${w['RSI 14'] == null ? '–' : nf(w['RSI 14'], 0)}</td><td>${w['über SMA200'] ? '↗ über 200-Tage-Linie' : w['über SMA200'] === false ? '↘ darunter' : '–'}</td></tr>`).join('')}
  </tbody></table></div>`;
}

function newsRows() {
  const cut = Date.now() - st.nhours * 36e5, q = st.nq.toLowerCase();
  return D.news.filter(n => new Date(n.Zeit) >= cut && (!st.ntopic || n.Themen.includes(st.ntopic)) && (!st.ntend || n.Tendenz === st.ntend)
    && (!q || n.Titel.toLowerCase().includes(q) || n.Quelle.toLowerCase().includes(q)));
}
function newsList(rows, max = 300) {
  const nm = Object.fromEntries(W().map(w => [w.Ticker, w.Name]));
  return `<div class="news">${rows.slice(0, max).map(n => `<div class="item"><a href="${esc(n.Link)}" target="_blank" rel="noopener">${esc(n.Titel)}</a>
  <div class="meta"><span class="${n.Stimmung > 0.2 ? 's-pos' : n.Stimmung < -0.2 ? 's-neg' : ''}">● ${esc(n.Tendenz)} ${n.Stimmung > 0 ? '+' : ''}${nf(n.Stimmung, 2)}</span> · ${esc(n.Quelle)} · ${fmtTime(n.Zeit)}${n.Themen.length ? ' · ' + esc(n.Themen.join(', ')) : ''}${n.Werte.length ? ' · ' + esc(n.Werte.map(t => nm[t] || t).join(', ')) : ''}</div></div>`).join('')}</div>${rows.length > max ? `<p class="mute">${rows.length - max} weitere, bitte Filter nutzen.</p>` : ''}`;
}
function news() {
  const rows = newsRows();
  const avg = rows.length ? rows.reduce((s, n) => s + n.Stimmung, 0) / rows.length : 0;
  const share = t => rows.length ? Math.round(rows.filter(n => n.Tendenz === t).length / rows.length * 100) : 0;
  const topics = [...new Set(D.news.flatMap(n => n.Themen))].sort();
  return `<h2>Nachrichten</h2>
  <div class="kpis"><div class="kpi"><div class="n">Artikel</div><div class="v">${rows.length}</div></div><div class="kpi"><div class="n">Ø Stimmung</div><div class="v ${cls(avg)}">${avg > 0 ? '+' : ''}${nf(avg, 2)}</div></div><div class="kpi"><div class="n">positiv</div><div class="v up">${share('positiv')} %</div></div><div class="kpi"><div class="n">negativ</div><div class="v down">${share('negativ')} %</div></div></div>
  <div class="ctrl">${segs('s-nh', ['6', '12', '24', '48', '72', '168'].map(x => x), String(st.nhours))}</div>
  <div class="ctrl"><select id="ntopic"><option value="">Alle Themen</option>${topics.map(t => `<option ${t === st.ntopic ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select>
  <select id="ntend"><option value="">Jede Tendenz</option>${['positiv', 'neutral', 'negativ'].map(t => `<option ${t === st.ntend ? 'selected' : ''}>${t}</option>`).join('')}</select>
  <input id="nq" type="search" placeholder="Stichwort oder Quelle" value="${esc(st.nq)}"></div>
  <p class="mute">Zeitraum in Stunden (168 = 7 Tage). Stimmung von −1 bis +1 aus einem Finanz-Wörterbuch (Deutsch/Englisch); Ironie erkennt das Verfahren nicht.</p>
  ${newsList(rows)}`;
}

function makro() {
  if (!Object.keys(M).length) return '<h2>Makrodaten</h2><p class="mute">Die Makrodaten (FRED) waren beim letzten Lauf nicht erreichbar und werden beim nächsten Lauf erneut abgefragt.</p>';
  return `<h2>Makrodaten</h2><p class="mute">Letzte 5 Jahre. Quelle: FRED, Federal Reserve Bank of St. Louis.</p>
  <div class="grid">${Object.entries(M).map(([id, s]) => `<div><h3 style="font-size:18px">${esc(s.n)}</h3><div class="mute">aktuell ${nf(s.v[s.v.length - 1], 2)} (${esc(s.d[s.d.length - 1])})</div><svg class="chart line" data-m="${esc(id)}" style="height:180px"></svg></div>`).join('')}</div>`;
}

function quellen() {
  const q = [...D.quellen].sort((a, b) => b.Artikel - a.Artikel);
  return `<h2>Quellen</h2><p class="mute">${q.filter(x => x.Status === 'ok').length} von ${q.length} Nachrichtenquellen lieferten beim letzten Lauf Daten, insgesamt ${D.anzahl_news_gesamt} Schlagzeilen. Die App aktualisiert sich automatisch alle 3 Stunden.</p>
  ${D.fehlend.length ? `<p class="mute">Keine Kurse für: ${esc(D.fehlend.join(', '))}</p>` : ''}
  <div class="scroll"><table><thead><tr><th>Quelle</th><th>Region</th><th class="r">Artikel</th><th>Status</th></tr></thead><tbody>${q.map(x => `<tr><td>${esc(x.Quelle)}</td><td>${esc(x.Region)}</td><td class="r">${x.Artikel}</td><td>${esc(x.Status)}</td></tr>`).join('')}</tbody></table></div>
  <h3>Makro-Reihen</h3><p class="mute">${D.makro_status.map(x => esc(x.Reihe + ': ' + x.Status)).join(' · ')}</p>`;
}

function detail(t) {
  const w = byT(t); if (!w) return;
  const nm = D.news.filter(n => n.Werte.includes(t));
  const kz = [['1 Woche', '1W'], ['1 Monat', '1M'], ['3 Monate', '3M'], ['6 Monate', '6M'], ['Lfd. Jahr', 'YTD'], ['1 Jahr', '1J'], ['Schwankung 20 Tage', 'Vola 20T'], ['Schwankung 1 Jahr', 'Vola 1J'], ['Max. Rückgang 1 Jahr', 'Max. Rückgang 1J'], ['Abstand 52-W-Hoch', 'Abstand 52W-Hoch'], ['Abstand 200-Tage-Linie', 'Abstand SMA200']];
  const el = $('#detail');
  el.innerHTML = `<div class="in"><div class="top"><h2>${esc(w.Name)} <span class="mute">${esc(w.Ticker)}</span></h2><button class="icon" id="close" aria-label="Schließen">✕</button></div>
  <div><span class="tag t-${esc(w.Einstufung)}">${esc(w.Einstufung)}</span> <span class="mute">${esc(w.Klasse)} · ${esc(w.Region)} · Stand ${esc(w.Stand)}</span></div>
  <div class="score"><div>Kurs<b>${nf(w.Kurs)}</b><span class="${cls(w['1T'])}">${pct(w['1T'], 2)}</span></div><div>Chance<b>${w.Chance}/100</b></div><div>Risiko<b>${w.Risiko}/100</b></div><div>RSI 14<b>${w['RSI 14'] == null ? '–' : nf(w['RSI 14'], 0)}</b></div><div>Beta<b>${w.Beta == null ? '–' : nf(w.Beta, 2)}</b></div></div>
  <p>${esc(w['Begründung'])}</p>
  <div class="legend"><span><i style="background:var(--acc)"></i>Kurs</span><span><i style="background:var(--ink)"></i>50-Tage-Linie</span><span><i style="background:var(--mute)"></i>200-Tage-Linie</span></div>
  <svg class="chart" id="pchart" data-t="${esc(t)}" style="height:300px"></svg>
  <div class="scroll"><table><tbody>${kz.map(([l, k]) => `<tr><td>${l}</td><td class="r ${k.startsWith('Vola') ? '' : cls(w[k])}">${pct(w[k])}</td></tr>`).join('')}</tbody></table></div>
  <h3>Nachrichten (${nm.length})</h3>${nm.length ? newsList(nm, 50) : '<p class="mute">Keine passenden Schlagzeilen in den letzten 7 Tagen.</p>'}</div>`;
  el.hidden = false; document.body.style.overflow = 'hidden'; el.scrollTop = 0;
  $('#close').onclick = closeDetail;
  drawPrice();
}
function closeDetail() { $('#detail').hidden = true; document.body.style.overflow = ''; }
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDetail(); });

function bind(v) {
  document.querySelectorAll('#main [data-t]').forEach(e => e.addEventListener('click', () => detail(e.dataset.t)));
  const seg = (id, key, num) => $('#' + id)?.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; st[key] = num ? +b.dataset.v : b.dataset.v; save(); render(); });
  seg('s-einst', 'einst'); seg('s-kl', 'klasse'); seg('s-per', 'period'); seg('s-nh', 'nhours', 1);
  const inp = (id, key) => { const e = $('#' + id); if (!e) return; e.addEventListener('input', () => { st[key] = e.value; save(); const pos = e.selectionStart; render(); const n = $('#' + id); n.focus(); n.setSelectionRange(pos, pos); }); };
  inp('q', 'q'); inp('nq', 'nq');
  ['ntopic', 'ntend'].forEach(id => $('#' + id)?.addEventListener('change', e => { st[id] = e.target.value; save(); render(); }));
  document.querySelectorAll('th[data-k]').forEach(th => th.addEventListener('click', () => { const k = th.dataset.k; st.sort = [k, st.sort[0] === k ? -st.sort[1] : -1]; save(); render(); }));
}

// ---------- Diagramme (SVG, in Bildschirmbreite gezeichnet) ----------
const NS = 'http://www.w3.org/2000/svg';
function lineSvg(svg, dates, series, opts = {}) {
  const w = svg.clientWidth || 600, h = svg.clientHeight || 200, pl = 44, pr = 8, pt = 8, pb = 20;
  const all = series.flatMap(s => s.v).filter(v => v != null);
  if (!all.length) { svg.innerHTML = ''; return; }
  let lo = Math.min(...all), hi = Math.max(...all); if (hi === lo) { hi += 1; lo -= 1; }
  const pad = (hi - lo) * 0.05; lo -= pad; hi += pad;
  const n = dates.length, X = i => pl + (w - pl - pr) * i / Math.max(1, n - 1), Y = v => pt + (h - pt - pb) * (1 - (v - lo) / (hi - lo));
  let out = '';
  for (let k = 0; k <= 3; k++) { const v = lo + (hi - lo) * k / 3, y = Y(v); out += `<line x1="${pl}" x2="${w - pr}" y1="${y}" y2="${y}" stroke="currentColor" opacity=".12"/><text x="${pl - 6}" y="${y + 4}" text-anchor="end">${nf(v, Math.abs(hi) < 10 ? 2 : 0)}</text>`; }
  if (opts.zero && lo < 0 && hi > 0) out += `<line x1="${pl}" x2="${w - pr}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".4"/>`;
  const ticks = 4; for (let k = 0; k <= ticks; k++) { const i = Math.round((n - 1) * k / ticks); const d = new Date(dates[i]); out += `<text x="${X(i)}" y="${h - 4}" text-anchor="${k === 0 ? 'start' : k === ticks ? 'end' : 'middle'}">${d.toLocaleDateString('de-DE', {month: 'short', year: '2-digit'})}</text>`; }
  for (const s of series) { let d = '', pen = false; s.v.forEach((v, i) => { if (v == null) { pen = false; return; } d += (pen ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); pen = true; }); out += `<path d="${d}" fill="none" stroke="${s.c}" stroke-width="${s.w || 2}" ${s.dash ? 'stroke-dasharray="4 4"' : ''}/>`; }
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.innerHTML = out; svg.style.color = 'var(--ink)';
}
const sma = (a, n) => a.map((_, i) => { if (i < n - 1) return null; let s = 0, c = 0; for (let j = i - n + 1; j <= i; j++) if (a[j] != null) { s += a[j]; c++; } return c ? s / c : null; });
function drawPrice() {
  const svg = $('#pchart'); if (!svg || !P) return; const v = P.s[svg.dataset.t]; if (!v) return;
  const s50 = sma(v, 50), s200 = sma(v, 200), from = Math.max(0, v.length - 380);
  lineSvg(svg, P.d.slice(from), [{v: s200.slice(from), c: 'var(--mute)', w: 1.5, dash: 1}, {v: s50.slice(from), c: 'var(--ink)', w: 1.5}, {v: v.slice(from), c: 'var(--acc)', w: 2.2}]);
}
function drawScatter() {
  const svg = $('#scatter'); if (!svg) return; const f = filtered();
  const w = svg.clientWidth || 600, h = svg.clientHeight || 340, p = 30, X = r => p + (w - 2 * p) * r / 100, Y = c => h - p - (h - 2 * p) * c / 100;
  const col = {Chance: '#0f7a43', Beobachten: '#b57600', Vorsicht: '#c4210f'};
  let out = `<rect x="${X(0)}" y="${Y(100)}" width="${X(50) - X(0)}" height="${Y(62) - Y(100)}" fill="#0f7a43" opacity=".09"/>
  <line x1="${p}" x2="${w - p}" y1="${h - p}" y2="${h - p}" stroke="currentColor" opacity=".3"/><line x1="${p}" x2="${p}" y1="${p}" y2="${h - p}" stroke="currentColor" opacity=".3"/>
  <text x="${w - p}" y="${h - 8}" text-anchor="end">Risiko →</text><text x="${p + 4}" y="${p - 10}">↑ Chance</text>`;
  for (const r of f) out += `<g data-t="${esc(r.Ticker)}" style="cursor:pointer"><circle cx="${X(r.Risiko)}" cy="${Y(r.Chance)}" r="6" fill="${col[r.Einstufung]}"/>${f.length <= 30 ? `<text x="${X(r.Risiko) + 8}" y="${Y(r.Chance) + 4}">${esc(r.Name)}</text>` : `<title>${esc(r.Name)}</title>`}</g>`;
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.innerHTML = out; svg.style.color = 'var(--ink)';
  svg.querySelectorAll('g[data-t]').forEach(g => g.addEventListener('click', () => detail(g.dataset.t)));
}
function drawCharts() {
  drawScatter();
  document.querySelectorAll('svg.line[data-m]').forEach(svg => { const s = M[svg.dataset.m]; lineSvg(svg, s.d, [{v: s.v, c: 'var(--acc)'}], {zero: 1}); });
  drawPrice();
}
const ro = new ResizeObserver(() => drawCharts()); ro.observe(document.body);

window.addEventListener('hashchange', () => { closeDetail(); render(); window.scrollTo(0, 0); });
$('#reload').addEventListener('click', () => load(true).catch(err));
const err = e => { $('#main').innerHTML = `<p class="load">Daten konnten nicht geladen werden (${esc(e.message)}). Bitte später erneut versuchen.</p>`; };
load().catch(err);
// Bei geöffneter App alle 30 Minuten nach neuen Daten sehen
setInterval(() => load(true).catch(() => {}), 30 * 60 * 1000);
document.addEventListener('visibilitychange', () => { if (!document.hidden && D && Date.now() - new Date(D.stand) > 3.2 * 36e5) load(true).catch(() => {}); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}
