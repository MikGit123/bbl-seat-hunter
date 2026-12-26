'use strict';
const $ = id => document.getElementById(id);
const ns = 'http://www.w3.org/2000/svg';
const fmt = new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',dateStyle:'medium',timeStyle:'short'});
const pct = n => n == null ? '—' : Math.round(n*100)+'%';
const label = id => { const m=/^l(\d+)_(.*)$/.exec(id); return m ? 'Level '+m[1]+' '+m[2].replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase()) : id; };
let data, view='Week', scope='building', bounds, points=[];
function node(tag,attrs={},text) {const n=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text!=null)n.textContent=text;return n;}
function html(tag,cls,text){const n=document.createElement(tag);n.className=cls||'';if(text!=null)n.textContent=text;return n;}
function clock(){ $('clock').textContent='Durham time · '+fmt.format(new Date()); }
function range(){
 const now=Date.now(), day=86400000;
 if(view==='Week')return [now-7*day,now+2*day];
 if(view==='Month')return [now-30*day,now+2*day];
 if(view==='Year')return [Date.parse(data.meta.academic_start),Date.parse(data.meta.academic_end)];
 const terms=data.meta.calendar.terms;
 const today=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/London',year:'numeric',month:'2-digit',day:'2-digit'}).format(now);
 const term=terms.find(t=>t.start<=today && today<=t.end)||terms.find(t=>t.start>today)||terms.at(-1);
 return term ? [Date.parse(term.start+'T00:00:00Z'),Date.parse(term.end+'T23:59:59Z')] : [now-90*day,now+2*day];
}
function chart(){
 if(!data)return;
 const svg=$('chart');svg.replaceChildren();$('tip').hidden=true;
 bounds=range();const [lo,hi]=bounds, L=55,R=980,T=20,B=320;
 const X=t=>L+(t-lo)/(hi-lo)*(R-L), Y=y=>B-y*(B-T);
 const add=(tag,a,t)=>{const n=node(tag,a,t);svg.append(n);return n;};
 const defs=node('defs'), clip=node('clipPath',{id:'plotclip'});clip.append(node('rect',{x:L,y:T,width:R-L,height:B-T}));defs.append(clip);svg.append(defs);
 for(const [enabled,items,fill] of [[$('terms').checked,data.meta.calendar.terms,'#69a9d133'],[$('exams').checked,data.meta.calendar.exams,'#e5a04d44']]){
  if(!enabled)continue;
  for(const item of items){const a=Math.max(lo,Date.parse(item.start)),b=Math.min(hi,Date.parse(item.end)+86400000);if(b<=a)continue;
   add('rect',{x:X(a),y:T,width:X(b)-X(a),height:B-T,fill});
   if(X(b)-X(a)>95)add('text',{x:X(a)+5,y:T+13,fill:'#718398','font-size':11},item.label.replace(' (indicative)',''));
  }
 }
 for(let i=0;i<=4;i++){const y=Y(i/4);add('line',{x1:L,x2:R,y1:y,y2:y,stroke:'#8295aa55'});add('text',{x:L-8,y:y+4,'text-anchor':'end',fill:'#8295aa','font-size':12},i*25+'%');}
 for(let i=0;i<=5;i++){const t=lo+(hi-lo)*i/5;add('text',{x:X(t),y:B+24,'text-anchor':i===0?'start':i===5?'end':'middle',fill:'#8295aa','font-size':12},new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',day:'numeric',month:'short'}).format(t));}
 const res=view==='Week'?'quarter':view==='Month'?'sixhour':'day';
 const actual=(data.history[res][scope]||[]).map(p=>({...p,ms:Date.parse(p.t)})).filter(p=>p.ms>=lo&&p.ms<=hi);
 const near=(data.forecast.near[scope]||[]).map(p=>({...p,ms:Date.parse(p.t)}));
 const nearStart=near[0]?.ms, nearEnd=near.at(-1)?.ms;
 let predicted;
 if(view==='Week'||view==='Month'){
  const daily=(data.forecast.daily[scope]||[]).map(p=>({...p,ms:Date.parse(p.t)})).filter(p=>p.ms<nearStart || p.ms>nearEnd);
  predicted=[...daily,...near];
 }else predicted=(data.forecast.daily[scope]||[]).map(p=>({...p,ms:Date.parse(p.t)}));
 predicted=predicted.filter(p=>p.ms>=lo && p.ms<=hi).sort((a,b)=>a.ms-b.ms);
 const group=add('g',{'clip-path':'url(#plotclip)'});
 const path=(pts,key)=>pts.map((p,i)=>(i?'L':'M')+X(p.ms).toFixed(1)+' '+Y(p[key]).toFixed(1)).join(' ');
 if(predicted.length){
  const band=path(predicted,'q90')+' '+[...predicted].reverse().map(p=>'L'+X(p.ms).toFixed(1)+' '+Y(p.q10).toFixed(1)).join(' ')+' Z';
  group.append(node('path',{d:band,fill:'#398bd233'}),node('path',{d:path(predicted,'q50'),fill:'none',stroke:'#3288d1','stroke-width':2.5,'stroke-dasharray':'7 5'}));
 }
 const gap=res==='quarter'?30*60000:res==='sixhour'?13*3600000:2*86400000;
 let d='',prev=null;
 for(const p of actual){d+=(prev==null||p.ms-prev>gap?'M':'L')+X(p.ms).toFixed(1)+' '+Y(p.y).toFixed(1)+' ';prev=p.ms;}
 group.append(node('path',{d,fill:'none',stroke:'#168365','stroke-width':3}));
 if(actual.length===1)group.append(node('circle',{cx:X(actual[0].ms),cy:Y(actual[0].y),r:4,fill:'#168365'}));
 const now=Date.now();if(now>=lo&&now<=hi){add('line',{x1:X(now),x2:X(now),y1:T,y2:B,stroke:'#d27931','stroke-width':2,'stroke-dasharray':'4 4'});add('text',{x:Math.min(R-35,X(now)+5),y:B-8,fill:'#d27931','font-size':12},'NOW');}
 points=[...actual.map(p=>({...p,kind:'actual'})),...predicted.map(p=>({...p,kind:'prediction'}))].sort((a,b)=>a.ms-b.ms);
 const has=actual.length>0;
 $('alert').hidden=has;
 $('alert').textContent='Prediction Only — No Recorded Data Available. Historical occupancy data has not been uploaded for this period. The dashed curve is an estimate.';
 svg.onpointermove=e=>{
  if(!points.length)return;
  const rect=svg.getBoundingClientRect(), px=(e.clientX-rect.left)/rect.width*1000;
  const t=lo+(px-L)/(R-L)*(hi-lo);
  let nearest=points[0];for(const p of points)if(Math.abs(p.ms-t)<Math.abs(nearest.ms-t))nearest=p;
  const pred=predicted.reduce((a,b)=>!a||Math.abs(b.ms-nearest.ms)<Math.abs(a.ms-nearest.ms)?b:a,null);
  const tip=$('tip');tip.hidden=false;tip.textContent=fmt.format(nearest.ms)+'\n'+(nearest.kind==='actual'?'Actual: '+pct(nearest.y):'Prediction only')+(pred?'\nNearest forecast: '+pct(pred.q50)+'\nRange: '+pct(pred.q10)+'–'+pct(pred.q90)+'\nWing saturation risk: '+pct(pred.p_full_90):'');
  tip.style.left=Math.max(0,Math.min(rect.width-230,e.clientX-rect.left+8))+'px';tip.style.top='12px';
 };
 svg.onpointerleave=()=>{$('tip').hidden=true;};
}
function summaries(){
 const now=Date.now();
 const series=data.forecast.near[scope]||[];
 const at=t=>series.reduce((a,b)=>!a||Math.abs(Date.parse(b.t)-t)<Math.abs(Date.parse(a.t)-t)?b:a,null);
 const root=$('cards');root.replaceChildren();
 if(!series.length || now < Date.parse(series[0].t) || now > Date.parse(series.at(-1).t)){
  root.append(html('div','card','Forecast window expired. Run the deployment workflow to refresh predictions.'));
  $('best').replaceChildren(html('div','card','Refresh the deployment for current rankings.'));return;
 }
 const base=at(now);
 for(const m of [0,30,60,120]){
  const f=at(now+m*60000);if(!f)continue;
  const card=html('div','card');card.append(html('small','',m?'+'+m+' min':'Now (estimated)'),html('div','big',pct(f.q50)),html('small','','Range '+pct(f.q10)+'–'+pct(f.q90)));
  if(m&&base){const delta=f.q50-base.q50;card.append(html('div','muted',delta>.02?'Rising':delta<-.02?'Falling':'Steady'));}
  root.append(card);
 }
 const best=$('best');best.replaceChildren();
 const ranked=data.meta.wings.map(w=>({id:w.id,f:(data.forecast.near[w.id]||[])[0]})).filter(w=>w.f).sort((a,b)=>a.f.p_full_90-b.f.p_full_90).slice(0,3);
 for(const w of ranked){const c=html('div','card');c.append(html('h3','',label(w.id)),html('div','big',pct(w.f.p_full_90)),html('small','','Estimated saturation risk'));best.append(c);}
}
async function init(){
 clock();setInterval(clock,1000);
 try{
  const [meta,history,forecast]=await Promise.all(['meta','history','forecasts'].map(async n=>{const r=await fetch('data/'+n+'.json',{cache:'no-cache'});if(!r.ok)throw Error(n);return r.json();}));
  data={meta,history,forecast};
  $('sync').textContent='Data last synced: '+(meta.last_observation_at?fmt.format(new Date(meta.last_observation_at)):'No observations');
  $('updated').textContent='Predictions updated: '+fmt.format(new Date(meta.generated_at))+' · '+meta.mode;
  const sel=$('scope');
  for(let f=1;f<=4;f++){const o=html('option','','Floor '+f);o.value='floor_'+f;sel.append(o);}
  for(const w of meta.wings){const o=html('option','',label(w.id));o.value=w.id;sel.append(o);}
  sel.onchange=()=>{scope=sel.value;chart();summaries();};
  $('terms').onchange=chart;$('exams').onchange=chart;
  for(const btn of document.querySelectorAll('[data-view]'))btn.onclick=()=>{view=btn.dataset.view;for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',String(b===btn));chart();};
  chart();summaries();setInterval(()=>{chart();summaries();},60000);
 }catch(e){$('alert').hidden=false;$('alert').textContent='Dashboard data could not be loaded. Run python scripts/train_and_predict.py from the repository root, then serve site/ over HTTP, or trigger the GitHub Actions workflow.';}
}
init();
