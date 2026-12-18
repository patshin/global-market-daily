"use strict";
const DATA_URL="data/trends/rolling-30d.json";
const NS="http://www.w3.org/2000/svg";
const q=s=>document.querySelector(s);
function e(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=String(text);return n}
function svg(tag,attrs={}){const n=document.createElementNS(NS,tag);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,String(v)));return n}
function modeBadge(mode){
  const label=mode==="native_daily"?"原生日报":mode==="verified_event"?"官方事件":mode==="reconstructed_daily"?"历史补档":"市场重建";
  const cls=mode==="native_daily"?"native":mode==="verified_event"?"verified":"";
  return e("span",`source-mode-badge ${cls}`,label);
}
function themeLabel(data,id){return data.themes?.[id]?.label||id||"—"}
function categoryLabel(data,id){return data.category_labels?.[id]||id}
function renderHero(data){
  const meta=q("#lens-hero-meta");
  [["Window",`${data.window_start} → ${data.window_end}`],["Coverage Days",data.coverage.market_sessions],["Native Daily",data.coverage.native_daily_days],["Historical Backfills",data.coverage.reconstructed_daily_days||0],["Verified Event Days",data.coverage.verified_event_days||0]].forEach(([l,v])=>{const x=e("div");x.append(e("span","",l),e("strong","",v));meta.append(x)});
  const current=data.days.at(-1),top=data.persistent_themes?.[0],transition=data.regime_transitions?.at(-1),strip=q("#lens-summary-strip");
  [["Current Regime",current?.regime_label],["Dominant Theme",themeLabel(data,current?.dominant_theme_id)],["Most Persistent",top?.theme_label],["Last Regime Shift",transition?`${transition.date} · ${transition.from} → ${transition.to}`:"No change in window"],["Historical Series",data.coverage.historical_series_start]].forEach(([l,v])=>{const x=e("div");x.append(e("span","",l),e("strong","",v||"—"));strip.append(x)});
  q("#lens-footer").textContent=`As of ${data.as_of}`;
  if(data.monthly_coverage){const c=data.monthly_coverage,note=e("p","lens-proxy-note",`${c.month} 截至 ${c.through}：${c.present_days}/${c.expected_days} 个覆盖日；${c.price_proxy_dates.length} 日含代理指标；${c.missing_dates.length} 日缺失，${c.unknown_signal_cells} 个信号方向未判定。下划线仅代表原生来源，不代表风险大小。`);q("#lens-hero-meta").after(note);}

}
function appendSource(target,c){
  if(!(c.source_name||c.source_url))return;
  const source=e("div","lens-catalyst-source");source.append(modeBadge(c.source_mode));
  if(c.source_url){const a=e("a","",c.source_name||c.source_title||"Primary source");a.href=c.source_url;a.target="_blank";a.rel="noopener noreferrer";source.append(a)}
  else source.append(document.createTextNode(c.source_name||c.source_title));
  target.append(source);
}
function renderDayDetail(data,day,target){
  target.replaceChildren();
  target.append(e("div","lens-detail__title",`${day.date} · ${day.regime_label} · ${themeLabel(data,day.dominant_theme_id)}`));
  if(day.data_quality?.status==="partial")target.append(e("p","",`数据待齐：仅有 ${day.catalysts.length} 项可验证驱动；${day.data_quality.missing_series.join(", ")} 尚无当日观测。`));
  if(day.regime_evidence)target.append(e("p","lens-proxy-note",day.regime_evidence));
  if(day.price_proxy){
    target.append(e("p","lens-proxy-note",day.price_proxy.note));
    const detail=e("ul","lens-proxy-details");
    Object.entries(day.price_proxy.details).forEach(([key,item])=>{
      const observations=item.observations.map(o=>`${o.asset} ${o.change_1d} · ${o.session_date} · ${o.sources.join(",")}`).join("; ");
      detail.append(e("li","",`${key}: ${item.direction} · ${item.formula} · ${observations||"证据未恢复"}`));
    });target.append(detail);
  }
  const ol=e("ol");
  day.catalysts.forEach(c=>{const li=e("li");const line=e("div","lens-detail__catalyst-line");line.append(e("strong","",`${c.rank}. ${c.title}`),modeBadge(c.source_mode));li.append(line,e("p","",c.evidence));appendSource(li,c);ol.append(li)});
  target.append(ol);
}
function renderRibbon(data){
  const root=q("#lens-full-ribbon");root.style.setProperty("--cols",data.days.length);
  data.days.forEach(day=>{
    const provenance=day.source_mode==="native_daily"?"原生日报":day.source_mode==="reconstructed_daily"?"历史补档":"市场重建";
    const code=day.regime_code||"unclassified";
    const b=e("button",`${code} ${day.source_mode==="native_daily"?"native":""} ${day.price_proxy||day.regime_evidence?"proxy":""}`.trim(),day.date.slice(5).replace("-","/"));
    b.type="button";
    b.title=`${day.date} · ${day.regime_label} · ${provenance}${code==="unclassified"?" · 未归类，不代表中性或无风险":""}`;
    if(day.regime_evidence)b.title+=" · "+day.regime_evidence;
    b.setAttribute("aria-label",b.title);
    b.onclick=()=>renderDayDetail(data,day,q("#regime-detail"));root.append(b);
  });
  renderDayDetail(data,data.days.at(-1),q("#regime-detail"));
}
function renderSignals(data){
  const root=q("#signal-matrix");root.style.setProperty("--cols",data.days.length);
  root.append(e("div","signal-matrix__rowlabel","Signal / Date"));
  data.days.forEach(d=>root.append(e("div","",d.date.slice(5))));
  const rows=[["growth","Growth Proxy"],["inflation","Inflation"],["rates","Rates"],["earnings","Earnings / Growth"],["liquidity","Liquidity"],["geopolitics","Geopolitics"]];
  const panel=e("div","signal-detail");
  panel.setAttribute("aria-live","polite");
  root.after(panel);
  if(data.signal_audit){
    const a=data.signal_audit;
    const note=e("p","lens-proxy-note","近30日共 "+a.cells+" 格，历史补证 "+a.supplemented+" 格，待核 "+a.unresolved.length+" 格。周报、月报显示最近一期的变化，地缘信号表示当期事件影响。");
    panel.after(note);
  }
  function show(day,key,label,dir){
    const info=day.signal_context?.[key];
    panel.replaceChildren(e("strong","",day.date+" · "+label+" "+dir+"  "+(info?.text||"")),
      e("div","",info?.basis||day.price_proxy?.details?.[key]?.formula||""),
      e("div","",info?.evidence||""));
    if(info?.supplemented){
      const links=e("div","lens-sources");
      [info.url,...(info.related||[])].forEach((url,i)=>{
        if(!/^https:\/\//.test(url))return;
        const link=e("a","",i?"相关来源 "+i:info.title);
        link.href=url;link.rel="noopener noreferrer";link.target="_blank";
        links.append(link,document.createTextNode("  "));
      });
      panel.append(links);
    }
  }
  rows.forEach(([key,label])=>{
    root.append(e("div","signal-matrix__rowlabel",label));
    data.days.forEach(d=>{
      const value=d.signals?.[key],direction=["↑","↓","→","↕","↔"].includes(value)?value:"?";
      const cls=direction==="↑"?"signal-cell--up":direction==="↓"?"signal-cell--down":(direction==="→"||direction==="↔")?"signal-cell--flat":direction==="↕"?"signal-cell--mixed":"signal-cell--unknown";
      const cell=e("div",cls,direction);
      cell.title=`${d.date} · ${label}：${direction==="?"?"方向未判定；不是中性":direction}${d.price_proxy?" · 市场价格代理，非原编辑判断 · "+(d.price_proxy.details[key]?.formula||""):""}`;
      if(d.price_proxy)cell.classList.add("signal-cell--proxy");
      const info=d.signal_context?.[key];
      if(info){
        cell.title+=" · "+info.text+" · "+info.basis;
        if(info.supplemented||info.basis.includes("代理"))cell.classList.add("signal-cell--proxy");
      }
      cell.setAttribute("role","button");cell.tabIndex=0;
      cell.onclick=()=>show(d,key,label,direction);
      cell.onkeydown=ev=>{if(["Enter"," "].includes(ev.key)){ev.preventDefault();cell.click()}};
      cell.setAttribute("aria-label",cell.title);
      root.append(cell);
    });
  });
  root.scrollLeft=root.scrollWidth;
  const last=data.days.at(-1);
  show(last,"liquidity","Liquidity",last.signals.liquidity);
}
function biasColor(bias){return bias==='risk_off'?'#8b1e2d':bias==='risk_on'?'#245f43':'#817c73'}
function renderCatalystDetail(data,c,day){
  const target=q("#catalyst-detail");target.replaceChildren();
  target.append(e("div","lens-detail__title",`${day.date} · Rank ${c.rank} · ${c.title}`));
  const m=e("div","lens-detail__meta");m.append(modeBadge(c.source_mode),document.createTextNode(` · ${themeLabel(data,c.theme_id)} · ${c.importance||'★★★'}`));
  target.append(m,e("p","",c.evidence),e("p","",`Transmission: ${c.transmission||'—'}`));
  if(c.confirmation)target.append(e("p","",`Confirmation: ${c.confirmation}`));
  if(c.invalidation)target.append(e("p","",`Invalidation: ${c.invalidation}`));
  appendSource(target,c);
}
function renderCatalystMap(data){
  const categories=Object.keys(data.category_labels),dates=data.days.map(d=>d.date),el=q("#catalyst-map"),W=1180,H=420,left=190,right=22,top=24,bottom=48;
  el.setAttribute('viewBox',`0 0 ${W} ${H}`);const x=i=>left+(W-left-right)*(dates.length===1?0:i/(dates.length-1)),y=i=>top+(H-top-bottom)*(i/(categories.length-1));
  const counts=Object.fromEntries(categories.map(c=>[c,0]));data.days.forEach(day=>day.catalysts.forEach(c=>{if(c.category in counts)counts[c.category]+=1}));
  categories.forEach((cat,i)=>{const yy=y(i);el.append(svg('line',{x1:left,y1:yy,x2:W-right,y2:yy,stroke:'#d4cec3','stroke-width':1}));const txt=svg('text',{x:4,y:yy+4,class:'catalyst-axis-label'});txt.textContent=categoryLabel(data,cat);el.append(txt);if(counts[cat]===0){const empty=svg('text',{x:W-right,y:yy+4,class:'catalyst-empty-label','text-anchor':'end'});empty.textContent='过去30日无 Top 3 事件';el.append(empty)}});
  dates.forEach((d,i)=>{if(i%3!==0&&i!==dates.length-1)return;const txt=svg('text',{x:x(i),y:H-15,class:'catalyst-date-label','text-anchor':'middle'});txt.textContent=d.slice(5);el.append(txt)});
  data.days.forEach((day,di)=>day.catalysts.forEach(c=>{const ci=categories.indexOf(c.category);if(ci<0)return;const offset=(Number(c.rank||2)-2)*9,cy=y(ci)+offset;const circle=svg('circle',{cx:x(di),cy,r:5+(c.importance_level-3)*3,fill:biasColor(c.market_bias),class:`catalyst-dot ${c.source_mode==='native_daily'?'native':c.source_mode==='verified_event'?'verified':''}`,tabindex:0,role:'button','aria-label':`${day.date} 第${c.rank}位 ${c.title}`});const activate=()=>renderCatalystDetail(data,c,day);circle.addEventListener('click',activate);circle.addEventListener('focus',activate);circle.addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();activate()}});const title=svg('title');title.textContent=`${day.date} · #${c.rank} ${c.title}`;circle.append(title);el.append(circle);const rank=svg('text',{x:x(di),y:cy+3,'text-anchor':'middle','font-size':8,fill:'#fff','pointer-events':'none'});rank.textContent=c.rank;el.append(rank)}));
  const last=data.days.at(-1);if(last?.catalysts?.[0])renderCatalystDetail(data,last.catalysts[0],last);renderMobileCatalysts(data);
}
function renderMobileCatalysts(data){const root=q("#mobile-catalyst-weeks"),groups=[];for(let i=0;i<data.days.length;i+=5)groups.push(data.days.slice(i,i+5));groups.forEach((g,idx)=>{const w=e("section","mobile-week");w.append(e("h3","",`Week ${String(idx+1).padStart(2,'0')} · ${g[0].date.slice(5)} → ${g.at(-1).date.slice(5)}`));g.forEach(day=>day.catalysts.forEach(c=>{const card=e("button","mobile-catalyst");card.type="button";card.append(e("strong","",`${day.date.slice(5)} · #${c.rank} ${c.title}`),e("span","",`${themeLabel(data,c.theme_id)} · ${c.evidence}`));card.onclick=()=>renderCatalystDetail(data,c,day);w.append(card)}));root.append(w)})}
function renderThemes(data){const t=q("#theme-table"),head=e("thead"),hr=e("tr");['Theme','State','Days in Top 3','Best Rank','First Seen','Last Seen','Source'].forEach(x=>hr.append(e("th","",x)));head.append(hr);const body=e("tbody"),labels={native_daily:'Native',verified_event:'Verified Event',objective_market_reconstruction:'Market Reconstruction',reconstructed_daily:'Historical Backfill'};(data.persistent_themes||[]).forEach(x=>{const r=e("tr"),modes=(x.source_modes||[]).map(m=>labels[m]||m).join(' + '),cells=[x.theme_label,x.state,x.days_in_top3,`#${x.best_rank}`,x.first_seen,x.last_seen,modes];cells.forEach((v,i)=>r.append(e("td",i===1?'theme-state':'',v)));body.append(r)});t.replaceChildren(head,body)}
function sparkPath(points,w,h,pad=6){const vals=points.map(p=>p.value),min=Math.min(...vals),max=Math.max(...vals),range=max-min||1;return points.map((p,i)=>`${i?'L':'M'} ${pad+(w-pad*2)*(i/(points.length-1||1))} ${pad+(h-pad*2)*(1-(p.value-min)/range)}`).join(' ')}
function renderSparks(data){const root=q("#spark-grid");Object.values(data.series||{}).forEach(s=>{if(!s.points?.length)return;const card=e("article","spark-card"),head=e("div","spark-card__head");head.append(e("h3","",s.label),e("strong","",`${s.points.at(-1).value.toLocaleString(undefined,{maximumFractionDigits:2})}${s.unit==='%'?'%':''}`));card.append(head,e('p','lens-observation-date',`观测截至 ${s.points.at(-1).date} · 不前向填充；与日报日期分开`));const S=svg('svg',{viewBox:'0 0 500 90','aria-label':`${s.label} 30-day trend`});S.append(svg('line',{x1:6,y1:82,x2:494,y2:82,stroke:'#d4cec3','stroke-width':1}));S.append(svg('path',{d:sparkPath(s.points,500,90),fill:'none',stroke:'#171614','stroke-width':2,'vector-effect':'non-scaling-stroke'}));card.append(S);const meta=e("div","spark-card__meta");meta.append(e("span","",s.points[0].date),e("span","",s.source),e("span","",s.points.at(-1).date));card.append(meta);root.append(card)})}
async function init(){try{const r=await fetch(DATA_URL,{cache:'no-store'});if(!r.ok)throw new Error(`${r.status}`);const data=await r.json();renderHero(data);renderRibbon(data);renderSignals(data);renderCatalystMap(data);renderThemes(data);renderSparks(data)}catch(err){console.error(err);q('#lens-app').append(e('div','status-panel status-panel--error',`30D Lens data unavailable: ${err.message}`))}}
document.addEventListener('DOMContentLoaded',init);


/* v2.1 policy-lane state */
(() => {
  const DATA_PATH = "data/trends/rolling-30d.json";
  const renderPolicyState = async () => {
    try {
      const response = await fetch(`${DATA_PATH}?v=2.1.0`, { cache: "no-store" });
      if (!response.ok) return;
      const data = await response.json();
      const monitor = data.policy_monitor;
      if (!monitor) return;
      const section = document.querySelector("#catalysts")?.closest("section") || document.querySelector("#catalysts");
      if (!section || section.querySelector(".policy-lane-state")) return;
      const box = document.createElement("div");
      box.className = "policy-lane-state";
      const count = Number(monitor.events_in_window || 0);
      box.innerHTML = count > 0
        ? `<strong>China / Trade / Industrial Policy</strong><span>${count} 个已确认政策节点 · P 为政策节点</span>`
        : `<strong>China / Trade / Industrial Policy</strong><span>${monitor.empty_state || "本窗口无入选 Top 3 的政策催化剂"}</span>`;
      section.appendChild(box);
    } catch (_) {
      // Core trend page remains available if this non-critical annotation fails.
    }
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", renderPolicyState);
  else renderPolicyState();
})();

