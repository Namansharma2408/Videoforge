"""Self-contained HTML/SVG renderer for VideoForge's browser component library."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from html import escape
from pathlib import Path


@lru_cache(maxsize=4)
def _vendor_text(name: str) -> str:
    return (Path(__file__).with_name("vendor") / name).read_text(encoding="utf-8")


def build_page(layers: list[dict], width: int, height: int, fps: int, seed: int, background: str, *, compact: bool = False, realtime: bool = False) -> str:
    payload = json.dumps({"layers": layers, "width": width, "height": height, "fps": fps, "seed": seed, "background": background, "realtime": realtime}, ensure_ascii=False, separators=None if not realtime else (",", ":")).replace("</", "<\\/")
    templates = {layer["template"] for layer in layers}
    use_d3 = not compact or bool(templates & {"probability_curve", "token_sampler"})
    use_three = not compact or bool(templates & {"embedding_cloud", "orbital_lab", "globe_network"})
    substitutions = {
        "__PAYLOAD__": payload,
        "__THIRD_PARTY_LICENSES__": (
            '<template id="vf-vendor-licenses"><pre>' +
            escape(_vendor_text("THREE-LICENSE.txt") + "\n\n" + _vendor_text("D3-LICENSE.txt")) +
            "</pre></template>"
        ),
        "__D3_BUNDLE__": _vendor_text("d3.min.js") if use_d3 else "",
        "__THREE_BUNDLE__": _vendor_text("three.bundle.js") if use_three else "",
    }
    return re.sub("|".join(substitutions), lambda match: substitutions[match.group()], _HTML)


_HTML = r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:transparent}#stage{position:relative;width:100vw;height:100vh;overflow:hidden;background:var(--bg);font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;color:white} .vf-layer{position:absolute;left:0;top:0;transform-origin:center center;will-change:transform,opacity}svg{overflow:visible}.eyebrow{font-size:13px;letter-spacing:.18em;text-transform:uppercase;font-weight:700;opacity:.76}.title{font-weight:850;letter-spacing:-.055em;line-height:.97}.muted{opacity:.66}.card{border:1px solid #ffffff24;background:linear-gradient(145deg,#ffffff14,#ffffff06);box-shadow:0 24px 80px #0005;backdrop-filter:blur(18px);border-radius:24px}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
#stage.realtime .vf-layer{will-change:auto}#stage.realtime .card{backdrop-filter:none}
</style></head><body><main id="stage"></main>__THIRD_PARTY_LICENSES__<script>__D3_BUNDLE__</script><script>__THREE_BUNDLE__</script><script>
(()=>{const C=__PAYLOAD__,stage=document.querySelector('#stage'),W=C.width,H=C.height;stage.style.setProperty('--bg',C.background||'#080b12');stage.style.width=W+'px';stage.style.height=H+'px';document.documentElement.style.width=W+'px';document.documentElement.style.height=H+'px';
if(C.realtime)stage.classList.add('realtime');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const svg=(content,w=900,h=500)=>`<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" xmlns="http://www.w3.org/2000/svg">${content}</svg>`;
const palette=['#8b5cf6','#22d3ee','#f472b6','#fbbf24','#34d399','#fb7185'];
function recipeMarkup(p){
 const family=String(p.family||'systems'),label=p.title||'Technical visual',a=p.accent||'#dc2626',b=p.secondary||'#22d3ee';
 const hash=String(p.seed??C.seed).split('').reduce((n,c)=>(n*31+c.charCodeAt(0))>>>0,7);
 const hx=185+(hash%70),hy=160+((hash>>>7)%65);
 const txt=(x,y,s,size=15,color='#dbe7f6',weight=500,anchor='start')=>`<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" font-family="Inter,Arial,sans-serif">${esc(s)}</text>`;
 const line=(x1,y1,x2,y2,color='#ffffff30',width=1,dash='')=>`<path d="M${x1} ${y1}L${x2} ${y2}" fill="none" stroke="${color}" stroke-width="${width}" ${dash?`stroke-dasharray="${dash}"`:''}/>`;
 let art='';
 if(['lighting_control','environment_lighting','camera_optics','compositing_grade'].includes(family)){
   art=`<defs><linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${a}" stop-opacity=".30"/><stop offset="1" stop-color="${a}" stop-opacity="0"/></linearGradient><radialGradient id="surface"><stop stop-color="#34435b"/><stop offset="1" stop-color="#111a2a"/></radialGradient></defs>
   <ellipse cx="500" cy="413" rx="310" ry="34" fill="#000" opacity=".5"/><path d="M250 395L285 278 705 278 742 395Z" fill="url(#surface)" stroke="#8194ad" stroke-opacity=".45"/>
   <rect x="411" y="232" width="178" height="143" rx="12" fill="#19283d" stroke="#8aa0bb" stroke-width="2"/><path d="M428 253H572V350H428Z" fill="#0b1220" stroke="${b}" stroke-opacity=".62"/><path d="M442 333L478 296 505 317 546 272 562 333Z" fill="${a}" opacity=".48"/><circle cx="500" cy="290" r="8" fill="#f8fafc" filter="url(#glow)"/>
   <path d="M255 131L420 240 478 254Z" fill="url(#beam)"/><path d="M756 131L580 239 529 254Z" fill="url(#beam)"/><path d="M510 115L505 225" stroke="${b}" stroke-opacity=".48" stroke-width="2" stroke-dasharray="4 8"/><g class="recipe-motion"><circle cx="500" cy="283" r="34" fill="none" stroke="${a}" stroke-opacity=".55"/><circle cx="500" cy="283" r="48" fill="none" stroke="${b}" stroke-opacity=".22"/></g>
   ${txt(255,177,'KEY',12,a,750)}${txt(760,177,'RIM',12,b,750)}${txt(500,447,'SUBJECT · KEY / FILL / EDGE',13,'#c5d2e3',700,'middle')}${line(270,181,340,220,a,1,'3 5')}${line(748,181,665,220,b,1,'3 5')}`;
 } else if(family==='vectors_3d'){
   const ux=64,uy=9,vx=-48,vy=34;
   art=`<defs><marker id="ar" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto"><path d="M0 0L8 4 0 8Z" fill="${a}"/></marker><marker id="br" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto"><path d="M0 0L8 4 0 8Z" fill="${b}"/></marker><marker id="pr" markerWidth="9" markerHeight="9" refX="7" refY="4" orient="auto"><path d="M0 0L8 4 0 8Z" fill="#fbbf24"/></marker></defs>
   ${line(480,345,736,381,'#64748b',2)}${line(480,345,336,447,'#64748b',2)}${line(480,345,480,92,'#64748b',2)}${txt(750,391,'x',16)}${txt(320,453,'y',16)}${txt(488,86,'z',16)}
   <path d="M480 345L${480+ux*2+vx} ${345+uy*2+vy}" fill="none" stroke="${a}" stroke-width="5" marker-end="url(#ar)"/><path d="M480 345L${480+vx*2} ${345+vy*2}" fill="none" stroke="${b}" stroke-width="5" marker-end="url(#br)"/><path d="M480 345L${480+vx} ${345+vy}" fill="none" stroke="#fbbf24" stroke-width="5" marker-end="url(#pr)"/><path d="M${480+ux*2+vx} ${345+uy*2+vy}L${480+vx} ${345+vy}" fill="none" stroke="#fbbf24" stroke-opacity=".6" stroke-width="2" stroke-dasharray="5 6"/>
   ${txt(565,389,'u = (2, 1, 0)',14,a,700)}${txt(300,429,'v = (0, 2, 0)',14,b,700)}${line(432,379,505,431,'#fbbf24',1,'3 4')}${txt(515,437,'projᵥ(u) = (0, 1, 0)',12,'#fbbf24',700)}${txt(90,148,'3D VECTOR SPACE',12,'#94a3b8',700)}${txt(90,190,'u · v = 2  /  projection length = 1',16,'#e2e8f0',650)}`;
 } else if(['latex_typesetting','number_and_algebra','calculus_functions','geometry_2d','linear_algebra','statistics_probability','numerical_methods','discrete_math_logic','optimization','field_and_signal_math','data_math_ai'].includes(family)){
   const graph=['calculus_functions','statistics_probability','optimization','field_and_signal_math','numerical_methods'].includes(family);
   let grid='';for(let i=0;i<9;i++){grid+=line(190+i*65,110,190+i*65,405,'#ffffff0d',1);grid+=line(190,110+i*36,710,110+i*36,'#ffffff0d',1)}
   if(graph){
     const points=Array.from({length:81},(_,i)=>{
       const x=i/80;
       const y=family==='optimization' ? (x-.56)**2*2.1+.12
         : family==='statistics_probability' ? Math.exp(-(((x-.5)*5)**2)/2)
         : .5+.28*Math.sin(x*8*Math.PI)*Math.exp(-x*1.3);
       return [190+x*520,375-y*238];
     });
     const path=points.map(point=>point.join(' ')).join(' L');
     const [x,y]=points[hash % points.length];
     art=`${grid}${line(190,382,725,382,'#94a3b8',2)}${line(190,111,190,392,'#94a3b8',2)}
       <path d="M${path} L710 382 H190 Z" fill="${a}" opacity=".12"/>
       <path d="M${path}" fill="none" stroke="${a}" stroke-width="4" stroke-linecap="round"/>
       ${line(x,y,x,382,b,1,'4 5')}
       <circle cx="${x}" cy="${y}" r="7" fill="${b}"/>
       ${txt(222,148,'f(x)',14,b,700)}${txt(744,387,'x',14)}${txt(172,122,'y',14)}`;
   }
   else if(family==='number_and_algebra'){
     const value=p.value??2, x=460+value*60;
     art=`${line(185,275,775,275,'#dbe7f6',3)}
       ${[-4,-2,0,2,4].map((n,i)=>{const tick=220+i*120;return `${line(tick,263,tick,287,a,3)}${txt(tick,316,n,18,'#dbe7f6',600,'middle')}`}).join('')}
       <circle cx="${x}" cy="275" r="10" fill="${b}"/>
       <path d="M${x} 252V190" fill="none" stroke="${b}" stroke-width="2"/>
       ${txt(x,172,'x = '+value,20,b,700,'middle')}`;
   }
   else if(family==='latex_typesetting'){art=`<rect x="182" y="142" width="560" height="190" rx="18" fill="#0c1422" stroke="#ffffff24"/><text x="462" y="235" text-anchor="middle" fill="#f8fafc" font-size="34" font-family="Georgia,serif">∇θ L(θ) = 1⁄N Σᵢ ∇θ ℓ(fθ(xᵢ), yᵢ)</text>${line(235,267,685,267,a,3)}${txt(462,307,'TYPESET EQUATION · TEACHING PRESET',12,'#94a3b8',700,'middle')}`}
   else {art=`${grid}${line(190,345,720,345,'#94a3b8',2)}${line(450,105,450,405,'#94a3b8',2)}<path d="M300 310L450 150 600 310Z" fill="${a}" fill-opacity=".13" stroke="${a}" stroke-width="3"/><circle cx="450" cy="230" r="7" fill="${b}"/>${txt(235,130,'GEOMETRY · TRANSFORM · PROOF',12,'#94a3b8',700)}`}
 } else if(['semiconductor_models','electronics_models','infrastructure_models','hardware_3d','mechanical_cgi','procedural_cgi','environments_3d','materials_3d'].includes(family)){
   art=`<defs><linearGradient id="metal" x2=".8" y2="1"><stop stop-color="#718096"/><stop offset=".48" stop-color="#27364a"/><stop offset="1" stop-color="#111a28"/></linearGradient></defs>
   <ellipse cx="490" cy="405" rx="220" ry="30" fill="#000" opacity=".55"/><path d="M300 280L470 190 700 270 520 370Z" fill="#334155" stroke="#9fb2c9" stroke-width="2"/><path d="M300 280V325L520 420V370Z" fill="#172235" stroke="#52647a"/><path d="M520 370V420L700 320V270Z" fill="#0d1726" stroke="#52647a"/><path d="M380 265L482 212 620 269 512 327Z" fill="url(#metal)" stroke="${a}" stroke-width="2"/><path d="M408 262L485 222 586 264 511 304Z" fill="#111827" stroke="${b}" stroke-width="2"/><path d="M454 262L484 246 528 263 496 281Z" fill="${a}" fill-opacity=".72" stroke="${a}"/><g class="recipe-motion"><path d="M365 250L480 193M550 316L667 254" stroke="${b}" stroke-width="2" stroke-dasharray="5 8" opacity=".8"/></g>
   ${txt(260,115,'ASSEMBLY VIEW',12,a,750)}${txt(260,143,'schematic · not to scale',13,'#94a3b8')}${line(465,235,330,168,a,1,'3 5')}${txt(275,164,'DIE / CORE',11,'#dbe7f6',700)}${line(600,296,755,349,b,1,'3 5')}${txt(760,359,'PACKAGE LAYERS',11,'#dbe7f6',700)}`;
 } else if(['atmosphere_vfx','optical_signal_vfx','audio_voice','background_2d_svg'].includes(family)){
   let particles='';for(let i=0;i<42;i++){let x=210+((hash+i*83)%520),y=125+((hash*3+i*47)%250),r=1+(i%4);particles+=`<circle cx="${x}" cy="${y}" r="${r}" fill="${i%2?a:b}" opacity="${.16+(i%6)*.1}"/>`}
   art=`<defs><radialGradient id="fog"><stop stop-color="${a}" stop-opacity=".22"/><stop offset="1" stop-color="${a}" stop-opacity="0"/></radialGradient><filter id="signal_glow"><feGaussianBlur stdDeviation="8" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs><ellipse cx="465" cy="280" rx="260" ry="160" fill="url(#fog)"/>${particles}<path d="M195 350C320 105 510 405 726 156" fill="none" stroke="${a}" stroke-width="2" stroke-opacity=".54"/><path d="M195 350C320 105 510 405 726 156" fill="none" stroke="${b}" stroke-width="9" stroke-opacity=".12" filter="url(#signal_glow)"/><g class="recipe-motion"><circle cx="${hx+210}" cy="${hy+36}" r="7" fill="#fff" filter="url(#signal_glow)"/></g>${txt(208,125,'SIGNAL / PARTICLE PASS',12,'#cbd5e1',700)}`;
 } else if(['algorithms','structures','diagrams','database','systems','graph_math_ml','classical_ml','deep_learning','transformer_nlp','vision_generative_ml'].includes(family)){
   const nodes=['INPUT','ENCODE','TRANSFORM','OUTPUT'],xs=[220,365,525,685],ys=[270,190,300,220];
   art=`${xs.slice(0,-1).map((x,i)=>`<path d="M${x+56} ${ys[i]}C${x+100} ${ys[i]-55} ${xs[i+1]-95} ${ys[i+1]-45} ${xs[i+1]-58} ${ys[i+1]}" fill="none" stroke="${i%2?a:b}" stroke-opacity=".48" stroke-width="2"/>`).join('')}${xs.map((x,i)=>`<rect x="${x-52}" y="${ys[i]-34}" width="108" height="68" rx="13" fill="#101b2b" stroke="${i%2?a:b}" stroke-opacity=".85"/><circle cx="${x-34}" cy="${ys[i]-16}" r="3" fill="${i%2?a:b}"/>${txt(x+2,ys[i]+5,nodes[i],11,'#e2e8f0',700,'middle')}`).join('')}<g class="recipe-motion"><circle cx="${xs[1]-20}" cy="${ys[1]}" r="7" fill="#fff" stroke="${a}" stroke-width="3"/></g>${txt(220,115,'COMPUTATION TRACE',12,'#94a3b8',700)}${txt(220,420,'STATE CHANGES · DETERMINISTIC SEED',12,'#94a3b8',650)}`;
 } else {
   art=`<rect x="194" y="130" width="548" height="270" rx="16" fill="#0b1220" stroke="#334155"/><path d="M194 172H742" stroke="#334155"/><circle cx="220" cy="151" r="5" fill="#fb7185"/><circle cx="238" cy="151" r="5" fill="#fbbf24"/><circle cx="256" cy="151" r="5" fill="#34d399"/>${txt(280,156,family.replaceAll('_',' ').toUpperCase(),12,'#94a3b8',700)}${[0,1,2,3].map(i=>`<rect x="230" y="205" width="${240+(i%2)*90}" height="9" rx="5" fill="${i===2?a:'#334155'}" opacity="${i===2?.86:.55}"/>`).join('')}<g class="recipe-motion"><rect x="214" y="193" width="510" height="42" rx="8" fill="${a}" opacity=".08"/></g>${txt(230,350,label,18,'#e2e8f0',650)}`;
 }
 const safeFamily=family.replaceAll('_',' ').toUpperCase();
 const headingSize=Math.min(33, 1380/Math.max(1,label.length));
 return svg(`<defs>
   <linearGradient id="panel" x1="0%" y1="0%" x2="100%" y2="100%"><stop stop-color="#162235"/><stop offset="1" stop-color="#090f19"/></linearGradient>
   <filter id="glow"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
 </defs>
 <rect x="0" y="0" width="960" height="540" rx="20" fill="url(#panel)" fill-opacity="${p.panel_opacity??1}"/>
 <path d="M48 100H912" stroke="#ffffff24"/>
 ${txt(48,39,safeFamily,12,'#cbd5e1',680)}
 ${txt(48,79,label,headingSize,'#f8fafc',760)}
 ${txt(912,39,'PROTOTYPE',11,'#cbd5e1',680,'end')}
 ${art}
 <path d="M48 482H912" stroke="#ffffff24"/><path d="M48 482H124" stroke="${a}" stroke-width="3"/>
 `,960,540);
}
function markup(t,p){let a=p.accent||'#8b5cf6',b=p.secondary||'#22d3ee',fg=p.color||'#f8fafc',title=esc(p.title||'A clear idea, beautifully told');
 switch(t){
 case 'matrix_rehearsal': {
   const A=p.a,B=p.b,product=A.map(row=>B[0].map((_,j)=>row.reduce((n,v,k)=>n+v*B[k][j],0)));
   const matrix=(values,x,index)=>values.map((row,i)=>row.map((value,j)=>{
     const focus=index===0&&i===0||index===1&&j===0||index===2&&i===0&&j===0;
     const left=x+j*78,top=126+i*78;
     return `<g class="${focus?'matrix-focus':''}" data-result="${index===2}"><rect x="${left}" y="${top}" width="72" height="72" rx="10" fill="#182734" stroke="#556777"/><text x="${left+36}" y="${top+45}" text-anchor="middle" fill="#f4f6f8" font-size="26">${value}</text></g>`;
   }).join('')).join('');
   return svg(`<text x="42" y="58" fill="#f4f6f8" font-size="30" font-weight="750">Matrix multiplication</text>
     <text x="42" y="87" fill="#b1c3d0" font-size="15">LIVE BROWSER PREVIEW · MANIM STAGING DIFFERS</text>
     ${matrix(A,64,0)}${matrix(B,324,1)}${matrix(product,584,2)}
     <g fill="#f4f6f8" font-size="30"><text x="251" y="209">×</text><text x="516" y="209">=</text></g>
     <text x="64" y="340" class="matrix-formula" fill="#a9e2e4" font-size="23">${A[0].map((v,k)=>`(${v} × ${B[k][0]})`).join(' + ')} = ${product[0][0]}</text>`,820,380);
 }
 case 'inventory_recipe': return recipeMarkup(p);
 case 'gradient_backdrop': return `<div style="width:${W}px;height:${H}px;background:radial-gradient(ellipse at ${p.glow_x||72}% ${p.glow_y||22}%,${a}66,transparent 42%),radial-gradient(ellipse at 18% 84%,${b}44,transparent 40%),linear-gradient(135deg,${p.base||'#0b1020'},#080b12)"></div>`;
 case 'ambient_grid': {let lines='';for(let x=0;x<=W;x+=48)lines+=`<path d="M${x} 0V${H}"/>`;for(let y=0;y<=H;y+=48)lines+=`<path d="M0 ${y}H${W}"/>`;return svg(`<g stroke="${a}" stroke-opacity=".12" stroke-width="1">${lines}</g><path d="M0 ${H*.72}Q${W*.5} ${H*.48} ${W} ${H*.62}" fill="none" stroke="${b}" stroke-opacity=".4"/>`,W,H)}
 case 'particle_field': {let s=C.seed||1,rand=()=>{s=(s*1664525+1013904223)>>>0;return s/4294967296},dots='';for(let i=0;i<Math.min(240,+p.count||96);i++){let x=rand()*W,y=rand()*H,r=1+rand()*2.8,o=.18+rand()*.65;dots+=`<circle cx="${x}" cy="${y}" r="${r}" fill="${i%3===0?b:a}" opacity="${o}"/>`}return svg(dots,W,H)}
 case 'headline': case 'kinetic_title': {let lines=String(p.text||'Make it\nmemorable').split('\n'),sz=+p.font_size||96,align=p.align||'left',x=align==='center'?'50%':align==='right'?'100%':'0',anchor=align==='center'?'middle':align==='right'?'end':'start';return `<div style="width:${+p.width||960}px;text-align:${align};color:${fg}"><div class="eyebrow" style="color:${a}">${esc(p.kicker||'')}</div><div class="title" style="font-size:${sz}px">${lines.map((l,i)=>`<div style="${t==='kinetic_title'?`color:${i===lines.length-1?a:fg}`:''}">${esc(l)}</div>`).join('')}</div><div style="font-size:${+p.subtitle_size||26}px;margin-top:24px;opacity:.68">${esc(p.subtitle||'')}</div></div>`}
 case 'lower_third': return `<div style="display:flex;align-items:center;gap:20px;padding:20px 30px;min-width:480px;border-left:5px solid ${a};background:linear-gradient(90deg,#101827ed,#101827b0);border-radius:0 16px 16px 0"><div style="width:54px;height:54px;border-radius:50%;background:linear-gradient(135deg,${a},${b});display:grid;place-items:center;font-weight:800">${esc((p.name||'VF').slice(0,2).toUpperCase())}</div><div><div style="font-size:26px;font-weight:750">${esc(p.name||'Name Surname')}</div><div style="font-size:16px;opacity:.68;margin-top:4px">${esc(p.role||'Role · Organization')}</div></div></div>`;
 case 'quote_card': return `<div class="card" style="width:${+p.width||780}px;padding:46px 54px;color:${fg}"><div style="font-size:66px;line-height:.8;color:${a};font-family:Georgia">“</div><div style="font-size:${+p.font_size||38}px;line-height:1.22;font-weight:650">${esc(p.quote||'The best stories make complex ideas feel simple.')}</div><div style="margin-top:30px;font-size:18px;opacity:.68">— ${esc(p.author||'A curious mind')}</div></div>`;
 case 'code_panel': {let code=esc(p.code||'const idea = simplify(complexity);\n\nconsole.log("Make it clear.");').replace(/\n/g,'<br>');return `<div class="card" style="width:${+p.width||760}px;overflow:hidden"><div style="height:48px;padding:0 18px;display:flex;align-items:center;gap:8px;background:#ffffff0a"><i style="width:10px;height:10px;border-radius:50%;background:#fb7185"></i><i style="width:10px;height:10px;border-radius:50%;background:#fbbf24"></i><i style="width:10px;height:10px;border-radius:50%;background:#34d399"></i><span class="mono" style="margin-left:10px;opacity:.55;font-size:13px">${esc(p.filename||'example.js')}</span></div><pre class="mono" style="padding:26px 30px;margin:0;font-size:${+p.font_size||22}px;line-height:1.7;color:#d7e5ff"><span style="color:${a}">${code}</span></pre></div>`}
 case 'bar_chart':
 case 'line_chart': {
   const bars=t==='bar_chart', values=p.values??(bars?[42,67,54,88,72]:[20,30,28,52,44,76,68]);
   const left=65, right=819, top=86, bottom=338, span=right-left;
   const min=values.reduce((lo,value)=>Math.min(lo,value),0);
   const max=values.reduce((hi,value)=>Math.max(hi,value),0);
   const magnitude=Math.max(1,Math.abs(min),Math.abs(max));
   const y=value=>bottom-(bottom-top)*(value/magnitude-min/magnitude)/(max/magnitude-min/magnitude||1);
   const slot=span/Math.max(1,values.length);
   const points=values.map((value,i)=>[left+(i+.5)*slot,y(value)]);
   const baseline=y(0), readable=Math.ceil(values.length/12);
   const axis=`<path d="M${left} ${baseline}H${right}" stroke="#ffffff55"/>`;
   let marks='';
   if (bars) {
     const width=Math.min(76,slot*.7);
     marks=points.map(([x,cy],i)=>{
       const color=palette[i%palette.length];
       const label=p.labels?.[i]??String(i+1);
       return `<rect x="${x-width/2}" y="${Math.min(cy,baseline)}" width="${width}"
          height="${Math.max(1,Math.abs(baseline-cy))}" rx="${Math.min(6,width/2)}" fill="${color}"/>
          ${i%readable===0?`<text x="${x}" y="${cy+(values[i]<0?20:-10)}" text-anchor="middle" fill="${fg}" font-size="16">${esc(values[i])}</text>
          <text x="${x}" y="397" text-anchor="middle" fill="${fg}" opacity=".75" font-size="15">${esc(label.slice(0,16))}</text>`:''}`;
     }).join('');
   } else if (points.length) {
     const path=points.map(point=>point.join(' ')).join(' L');
     marks=`<path d="M${points[0][0]} ${baseline} L${path} L${points.at(-1)[0]} ${baseline}Z" fill="${a}" opacity=".18"/>
        <path d="M${path}" fill="none" stroke="${a}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
        ${points.filter((_,i)=>i%readable===0).map(([x,cy])=>`<circle cx="${x}" cy="${cy}" r="6" fill="${b}" stroke="#fff" stroke-width="2"/>`).join('')}`;
   }
   return svg(`<text x="35" y="46" fill="${fg}" font-size="27" font-weight="750">${title}</text>
      ${axis}${marks||`<text x="440" y="210" text-anchor="middle" fill="${fg}">No values</text>`}`,880,420);
 }
 case 'donut_chart': {
   const values=(p.values ?? [48,27,15,10]).map(v=>Math.max(0,v));
   const total=values.reduce((sum,v)=>sum+v,0);
   let used=0;
   const segments=values.map((value,i)=>{
     if (!value || !total) return '';
     const share=100*value/total;
     const segment=`<circle cx="210" cy="210" r="150" pathLength="100" fill="none"
       stroke="${palette[i%palette.length]}" stroke-width="42" stroke-dasharray="${share} ${100-share}"
       stroke-dashoffset="${-used}" transform="rotate(-90 210 210)"/>`;
     used+=share;
     return segment;
   }).join('');
   return svg(`<circle cx="210" cy="210" r="150" fill="none" stroke="#ffffff20" stroke-width="42"/>${segments}
     <text x="210" y="202" text-anchor="middle" fill="${fg}" font-size="24" font-weight="700">${esc(p.center||'TOTAL')}</text>
     <text x="210" y="242" text-anchor="middle" fill="${a}" font-size="36" font-weight="850">${esc(p.total==null||p.total===''?total:p.total)}</text>`,420,420);
 }
 case 'flow_diagram': {let nodes=p.nodes||['Input','Transform','Output'],labels=[nodes[0]||'Input',p.middle||nodes[1]||'Process',nodes[2]||'Output'],xs=[20,270,520];return svg(`<path d="M180 200H270M430 200H520" stroke="${b}" stroke-width="4" stroke-dasharray="8 9"/>${labels.map((n,i)=>`<rect x="${xs[i]}" y="145" width="160" height="110" rx="20" fill="#172033" stroke="${palette[i]}" stroke-width="2"/><text x="${xs[i]+80}" y="207" text-anchor="middle" fill="${fg}" font-size="21" font-weight="700">${esc(n)}</text>`).join('')}`,700,400)}
 case 'device_frame': {let content=esc(p.screen_text||'Your next\nbig idea').replace(/\n/g,'<br>');return `<div style="width:310px;height:610px;border:9px solid #202635;border-radius:46px;background:linear-gradient(150deg,${a}55,#111827 64%);box-shadow:0 30px 90px #0008;position:relative;padding:35px 22px;overflow:hidden"><div style="position:absolute;top:10px;left:50%;transform:translateX(-50%);width:86px;height:17px;border-radius:12px;background:#090d14"></div><div style="margin-top:92px;font-size:34px;line-height:1.06;font-weight:800">${content}</div><div style="margin-top:22px;font-size:14px;opacity:.68">${esc(p.caption||'A native component preview')}</div><div style="position:absolute;bottom:26px;left:24px;right:24px;padding:14px;border-radius:14px;background:${a};text-align:center;font-weight:700">${esc(p.button||'Get started')}</div></div>`}
 case 'waveform': {let bars='',n=Math.min(64,+p.bars||42),state=C.seed||3;for(let i=0;i<n;i++){state=(state*1664525+1013904223)>>>0;let h=18+(state/4294967296)*100,x=12+i*14;bars+=`<rect x="${x}" y="${80-h/2}" width="7" height="${h}" rx="4" fill="${palette[i%palette.length]}" opacity=".9"/>`}return svg(`<text x="8" y="22" fill="${fg}" font-size="17" opacity=".72">${esc(p.label||'AUDIO PREVIEW')}</text>${bars}`,620,160)}
 case 'progress_meter': {let v=Math.max(0,Math.min(100,+(p.value??72)));return `<div style="width:${+p.width||700}px"><div style="display:flex;justify-content:space-between;margin-bottom:12px;font-weight:700"><span>${esc(p.label||'Project progress')}</span><span style="color:${a}">${v}%</span></div><div style="height:${+p.thickness||14}px;border-radius:99px;background:#ffffff1c;overflow:hidden"><div style="height:100%;width:${v}%;border-radius:99px;background:linear-gradient(90deg,${a},${b});box-shadow:0 0 25px ${a}88"></div></div></div>`}
 case 'probability_curve': return `<div class="card" style="width:${+p.width||780}px;padding:26px 30px"><div style="font-size:23px;font-weight:750;margin-bottom:6px">${title}</div><div style="font-size:14px;opacity:.6;margin-bottom:14px">${esc(p.subtitle||'Normal distribution · shaded confidence interval')}</div><svg class="d3-probability" width="720" height="350" viewBox="0 0 720 350" role="img" aria-label="Probability distribution"></svg></div>`;
 case 'token_sampler': return `<div class="card" style="width:760px;padding:26px 30px"><div style="font-size:25px;font-weight:780">${esc(p.title||'Next token distribution')}</div><div style="font-size:14px;opacity:.62;margin-top:5px">${esc(p.subtitle||'Categorical sampling · seeded output')}</div><svg class="d3-token-sampler" width="700" height="340" viewBox="0 0 700 340" role="img" aria-label="Token probabilities"></svg><div class="mono" style="font-size:15px;margin-top:10px;opacity:.8">SAMPLE <b class="sample-token" style="color:${a}"></b><span class="sample-counter" style="float:right;opacity:.55"></span></div></div>`;
 case 'transformer_layers': {let tokens=(p.tokens||['The','model','learns','patterns']).slice(0,6),cols=p.layers||4,parts=[],x0=72,y0=125;tokens.forEach((v,i)=>{let y=y0+i*74;parts.push(`<rect x="${x0}" y="${y-25}" width="105" height="48" rx="14" fill="#141e32" stroke="${a}" stroke-opacity=".65"/><text x="${x0+52}" y="${y+6}" text-anchor="middle" fill="${fg}" font-size="17" font-weight="650">${esc(v)}</text>`)});for(let j=0;j<cols;j++){let x=255+j*160;parts.push(`<g class="transformer-stage" data-stage="${j}"><rect x="${x-48}" y="72" width="118" height="300" rx="24" fill="#ffffff08" stroke="${b}" stroke-opacity=".45"/><text x="${x+11}" y="52" text-anchor="middle" fill="${b}" font-size="15" font-weight="700">${esc((p.layer_names||[])[j]||`BLOCK ${j+1}`)}</text>`);for(let n=0;n<4;n++){let cy=124+n*66;for(let prev=0;prev<(j===0?tokens.length:4);prev++){let px=j===0?x0+105:x-160+12,py=j===0?y0+prev*74:x-1;let py0=j===0?py:124+prev*66;parts.push(`<path class="attention-edge" data-stage="${j}" d="M${px} ${py0}Q${(px+x-3)/2} ${py0-10+n*4} ${x-3} ${cy}" stroke="${prev===n?b:a}" stroke-opacity=".12" stroke-width="1.2" fill="none"/>`)}parts.push(`<circle class="transformer-node" data-stage="${j}" cx="${x}" cy="${cy}" r="17" fill="#131d31" stroke="${n%2?b:a}" stroke-width="2"/><circle cx="${x}" cy="${cy}" r="4" fill="${n%2?b:a}"/>`)}parts.push(`<text x="${x+11}" y="382" text-anchor="middle" fill="#fff" opacity=".55" font-size="13">ATTENTION + MLP</text></g>`)}return svg(`<text x="32" y="35" fill="${fg}" font-size="23" font-weight="750">${esc(p.title||'Transformer · token flow')}</text>${parts.join('')}`,960,420)}
 case 'neural_network': return `<div class="card" style="width:860px;padding:22px 24px"><div style="font-size:24px;font-weight:750">${esc(p.title||'A tiny neural network')}</div><div class="mono" style="font-size:13px;opacity:.58;margin-top:5px">${esc(p.subtitle||'3 → 4 → 2 · sigmoid forward pass')}</div><svg class="vf-neural-network" width="810" height="390" viewBox="0 0 810 390" role="img" aria-label="Neural network activations"></svg><div class="mono network-status" style="font-size:13px;opacity:.65;margin-top:5px"></div></div>`;
 case 'wipe_transition': return `<div class="vf-wipe" style="width:${W}px;height:${H}px;background:${p.color||'#f8fafc'};opacity:${p.opacity??.82};clip-path:inset(0 100% 0 0)"><div style="position:absolute;right:0;top:0;bottom:0;width:14px;background:${p.accent||'#22d3ee'};box-shadow:0 0 36px ${p.accent||'#22d3ee'}"></div></div>`;
 case 'light_leak': return `<div class="vf-light-leak" style="width:${W}px;height:${H}px;opacity:0;background:radial-gradient(ellipse at 0% 50%,${a}cc,transparent 44%),radial-gradient(ellipse at 100% 20%,${b}aa,transparent 38%);mix-blend-mode:screen"></div>`;
 case 'rgb_glitch': {let bars='',n=Math.min(24,Math.max(5,+p.bands||12));for(let i=0;i<n;i++)bars+=`<rect class="glitch-band" data-i="${i}" x="0" y="${i*H/n}" width="${W}" height="${Math.ceil(H/n*.36)}" fill="${i%2?a:b}" opacity="0"/>`;return svg(`<g class="glitch-content">${bars}</g>`,W,H)}
 case 'embedding_cloud': case 'orbital_lab': case 'globe_network': {let label=esc(p.title||({embedding_cloud:'LATENT SPACE',orbital_lab:'ORBITAL LAB',globe_network:'GLOBAL NETWORK'}[t]));return `<div class="card" style="width:660px;padding:18px 20px 14px"><div style="display:flex;justify-content:space-between;align-items:center;margin:0 8px 8px"><strong>${label}</strong><span style="font-size:12px;opacity:.55">3D · ${esc(p.badge||'INTERACTIVE MODEL')}</span></div><canvas class="vf-three" data-kind="${t}" width="620" height="450" style="display:block;width:620px;height:450px"></canvas></div>`}
 case 'pendulum': return svg(`<path d="M90 30H310" stroke="#ffffff40" stroke-width="8" stroke-linecap="round"/><g class="pendulum-arm"><path d="M200 30V260" stroke="${a}" stroke-width="6"/><circle cx="200" cy="260" r="40" fill="url(#orb)" stroke="#ffffff80" stroke-width="3"/></g><defs><radialGradient id="orb"><stop stop-color="${b}"/><stop offset="1" stop-color="${a}"/></radialGradient></defs><text x="200" y="350" text-anchor="middle" fill="${fg}" font-size="18" opacity=".7">${esc(p.label||'SIMPLE PENDULUM')}</text>`,400,380);
 case 'robot_mascot': return svg(`<g class="robot-body"><ellipse cx="180" cy="300" rx="90" ry="20" fill="#000" opacity=".28"/><rect x="110" y="120" width="140" height="140" rx="42" fill="#e8f3ff" stroke="${a}" stroke-width="6"/><rect x="130" y="150" width="100" height="56" rx="24" fill="#172033"/><circle cx="158" cy="177" r="8" fill="${b}"/><circle cx="202" cy="177" r="8" fill="${b}"/><path d="M164 195Q180 207 196 195" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round"/><rect x="128" y="266" width="104" height="58" rx="22" fill="${a}"/><path d="M110 160L76 137M250 160L284 137" stroke="#e8f3ff" stroke-width="16" stroke-linecap="round"/><circle cx="76" cy="137" r="12" fill="${b}"/><circle cx="284" cy="137" r="12" fill="${b}"/></g><text x="180" y="370" text-anchor="middle" fill="${fg}" font-size="18" font-weight="700">${esc(p.caption||'HELLO, WORLD')}</text>`,360,400);
 default:throw Error('Unknown browser component template: '+t);
 }}
function scopeSvgReferences(element, index) {
 const ids = new Map();
 for (const node of element.querySelectorAll('svg [id]')) {
   const id = node.id;
   node.id = `vf-${index}-${id}`;
   ids.set(id, node.id);
 }
 for (const node of element.querySelectorAll('svg *')) {
   for (const attribute of node.attributes) {
     const value = attribute.value;
     const scoped = value.replace(/url\(#([^)]+)\)/g, (match, id) => ids.has(id) ? `url(#${ids.get(id)})` : match);
     if (scoped !== value) attribute.value = scoped;
     if (attribute.localName === 'href' && ids.has(value.slice(1)) && value.startsWith('#')) {
       attribute.value = '#' + ids.get(value.slice(1));
     }
   }
 }
}
const els=C.layers.map((l,i)=>{const p=l.params||{},el=document.createElement('div');el.className='vf-layer';el.dataset.index=i;el.innerHTML=markup(l.template,p);scopeSvgReferences(el,i);el.style.width='max-content';stage.appendChild(el);return {el,l}}).sort((a,b)=>(a.l.z||0)-(b.l.z||0));
const threeScenes=[],threeFallbacks=[];
function drawThreeFallback(f,frame=0){const ctx=f.canvas.getContext('2d');if(!ctx)return;const w=f.canvas.width,h=f.canvas.height,cx=w/2,cy=h/2;ctx.clearRect(0,0,w,h);ctx.save();ctx.translate(cx,cy);ctx.rotate(frame*.0007);ctx.strokeStyle=f.accent||'#8b5cf6';ctx.fillStyle=f.secondary||'#22d3ee';ctx.globalAlpha=.62;for(let k=0;k<4;k++){ctx.beginPath();ctx.ellipse(0,0,105+k*24,55+k*18,k*.5,0,Math.PI*2);ctx.stroke()}if(f.kind==='globe_network'){ctx.beginPath();ctx.arc(0,0,145,0,Math.PI*2);ctx.fillStyle='#15233b';ctx.globalAlpha=.8;ctx.fill();ctx.stroke();ctx.globalAlpha=.8;for(let i=-2;i<=2;i++){ctx.beginPath();ctx.ellipse(0,0,Math.max(16,145*Math.cos(i*.38)),145,0,0,Math.PI*2);ctx.stroke()}for(let i=0;i<70;i++){let a=i*2.399,r=130*Math.sqrt((i%70)/70),x=Math.cos(a)*r,y=Math.sin(a)*r;ctx.beginPath();ctx.arc(x,y,2.3,0,Math.PI*2);ctx.fill()}}else if(f.kind==='orbital_lab'){ctx.globalAlpha=.95;let g=ctx.createRadialGradient(-25,-30,5,0,0,54);g.addColorStop(0,'#fff');g.addColorStop(.25,f.secondary||'#22d3ee');g.addColorStop(1,f.accent||'#8b5cf6');ctx.beginPath();ctx.arc(0,0,54,0,Math.PI*2);ctx.fillStyle=g;ctx.fill();for(let i=0;i<3;i++){let a=frame*.001*(i+1)+i*2.1;ctx.beginPath();ctx.arc(Math.cos(a)* (108+i*31),Math.sin(a)*(52+i*16),8,0,Math.PI*2);ctx.fillStyle=i%2?f.secondary:f.accent;ctx.fill()}}else{let st=f.seed>>>0,rnd=()=>((st=(st*1664525+1013904223)>>>0)/4294967296);for(let i=0;i<240;i++){let a=rnd()*Math.PI*2,r=35+Math.sqrt(rnd())*150,x=Math.cos(a)*r,y=Math.sin(a)*r*.65;ctx.globalAlpha=.3+rnd()*.7;ctx.beginPath();ctx.arc(x,y,1+rnd()*2.7,0,Math.PI*2);ctx.fillStyle=i%2?f.accent:f.secondary;ctx.fill()}}ctx.restore()}
function setUpD3(){for(const {el,l} of els){if(!window.d3)continue;const p=l.params||{};
 if(l.template==='probability_curve'){const svg=d3.select(el).select('.d3-probability'),sw=720,sh=350,m={top:12,right:20,bottom:42,left:54},iw=sw-m.left-m.right,ih=sh-m.top-m.bottom,mean=+(p.mean??0),sd=Math.max(.05,+p.standard_deviation||1),low=mean-4*sd,high=mean+4*sd,x=d3.scaleLinear().domain([low,high]).range([0,iw]),y=d3.scaleLinear().domain([0,1.05/(sd*Math.sqrt(2*Math.PI))]).range([ih,0]),density=v=>Math.exp(-.5*((v-mean)/sd)**2)/(sd*Math.sqrt(2*Math.PI)),samples=d3.range(121).map(i=>{let v=low+(high-low)*i/120;return {x:v,y:density(v)}}),cut=sd*Math.max(.1,Math.min(3,+p.confidence_sd||1.96)),band=samples.filter(d=>d.x>=mean-cut&&d.x<=mean+cut),g=svg.append('g').attr('transform',`translate(${m.left},${m.top})`);g.append('g').attr('transform',`translate(0,${ih})`).call(d3.axisBottom(x).ticks(7).tickSizeOuter(0)).call(q=>q.selectAll('text').attr('fill','#d6d8e1')).call(q=>q.selectAll('path,line').attr('stroke','#ffffff38'));g.append('g').call(d3.axisLeft(y).ticks(4).tickSize(-iw).tickFormat('')).call(q=>q.selectAll('path,line').attr('stroke','#ffffff20'));g.append('path').datum(band).attr('fill',p.accent||'#8b5cf6').attr('opacity',.28).attr('d',d3.area().x(d=>x(d.x)).y0(ih).y1(d=>y(d.y)).curve(d3.curveBasis));g.append('path').datum(samples).attr('fill','none').attr('stroke',p.accent||'#8b5cf6').attr('stroke-width',4).attr('d',d3.line().x(d=>x(d.x)).y(d=>y(d.y)).curve(d3.curveBasis));g.append('line').attr('x1',x(mean)).attr('x2',x(mean)).attr('y1',0).attr('y2',ih).attr('stroke',p.secondary||'#22d3ee').attr('stroke-dasharray','5 6');svg.append('text').attr('x',sw/2).attr('y',sh-7).attr('text-anchor','middle').attr('fill','#cbd5e1').attr('font-size',14).text(p.axis_label||'Observed value');svg.append('text').attr('x',x(mean)+m.left+7).attr('y',m.top+22).attr('fill',p.secondary||'#22d3ee').attr('font-size',14).text(`μ = ${mean}`);continue}
 if(l.template==='token_sampler'){const tokens=(p.tokens||['clear','concise','helpful','curious','precise','warm']).slice(0,10).map(String),weights=p.probabilities||[.08,.12,.34,.16,.21,.09],raw=tokens.map((_,i)=>Math.max(0,+weights[i]||0)),total=raw.reduce((a,b)=>a+b,0),probs=total?raw.map(v=>v/total):raw.map(()=>1/Math.max(1,raw.length)),sw=700,sh=340,m={top:20,right:18,bottom:54,left:58},iw=sw-m.left-m.right,ih=sh-m.top-m.bottom,svg=d3.select(el).select('.d3-token-sampler'),x=d3.scaleBand().domain(tokens).range([0,iw]).padding(.22),y=d3.scaleLinear().domain([0,Math.max(.1,d3.max(probs)*1.18)]).range([ih,0]),g=svg.append('g').attr('transform',`translate(${m.left},${m.top})`);g.append('g').attr('transform',`translate(0,${ih})`).call(d3.axisBottom(x).tickSizeOuter(0)).call(q=>q.selectAll('text').attr('fill','#d6d8e1').attr('font-size',12)).call(q=>q.selectAll('path,line').attr('stroke','#ffffff38'));g.append('g').call(d3.axisLeft(y).ticks(4).tickFormat(d3.format('.0%')).tickSize(-iw)).call(q=>q.selectAll('text').attr('fill','#aeb9ca')).call(q=>q.selectAll('path,line').attr('stroke','#ffffff20'));g.selectAll('rect').data(tokens.map((token,i)=>({token,p:probs[i],i}))).join('rect').attr('class','token-bar').attr('data-token',d=>d.token).attr('x',d=>x(d.token)).attr('y',d=>y(d.p)).attr('width',x.bandwidth()).attr('height',d=>ih-y(d.p)).attr('rx',8).attr('fill',p.accent||'#8b5cf6').attr('opacity',.68);g.selectAll('.token-value').data(tokens.map((token,i)=>({token,p:probs[i]}))).join('text').attr('class','token-value').attr('x',d=>x(d.token)+x.bandwidth()/2).attr('y',d=>y(d.p)-8).attr('text-anchor','middle').attr('fill','#e2e8f0').attr('font-size',13).text(d=>d3.format('.1%')(d.p));el.__vfSampler={tokens,probs,bars:g.selectAll('.token-bar'),interval:Math.max(1,+p.sample_every_frames||12),seed:(C.seed^String(l.id||'token').split('').reduce((a,c)=>Math.imul(a^c.charCodeAt(0),16777619),2166136261))>>>0};}
}}
function setupNeural(){const NS='http://www.w3.org/2000/svg';for(const {el,l} of els){if(l.template!=='neural_network')continue;const p=l.params||{},svg=el.querySelector('.vf-neural-network'),inputs=(p.inputs||[.25,.8,.45]).map(v=>+v||0),defaultW=[[.8,-.3,.5],[-.4,.9,.2],[.3,.4,-.8],[.6,.1,.7]],hw=p.hidden_weights||defaultW,hb=p.hidden_bias||[.1,-.15,.05,0],sigmoid=x=>1/(1+Math.exp(-x)),hidden=hw.map((row,i)=>sigmoid((row||[]).reduce((s,w,j)=>s+(+w||0)*(inputs[j]||0),0)+(+hb[i]||0))),defaultOW=[[.7,-.5,.4,.3],[-.2,.6,.8,-.4]],ow=p.output_weights||defaultOW,ob=p.output_bias||[.05,-.1],outputs=ow.map((row,i)=>sigmoid((row||[]).reduce((s,w,j)=>s+(+w||0)*(hidden[j]||0),0)+(+ob[i]||0))),layers=[inputs,hidden,outputs],xs=[88,405,722],cols=[p.accent||'#8b5cf6',p.secondary||'#22d3ee','#34d399'],nodes=[],edges=[];
const ys=arr=>arr.map((_,i)=>195+(i-(arr.length-1)/2)*Math.min(70,220/Math.max(1,arr.length-1)));for(let k=0;k<2;k++){let ya=ys(layers[k]),yb=ys(layers[k+1]),weights=k===0?hw:ow;for(let j=0;j<layers[k+1].length;j++)for(let i=0;i<layers[k].length;i++){let w=+(weights[j]||[])[i]||0;edges.push(`<path class="net-edge" data-from="${i}" data-to="${j}" data-stage="${k}" d="M${xs[k]+27} ${ya[i]}L${xs[k+1]-27} ${yb[j]}" stroke="${w>=0?cols[k+1]:'#fb7185'}" stroke-width="${1+Math.min(3,Math.abs(w)*2)}" stroke-opacity=".25"/>`)}}
for(let k=0;k<3;k++){let yy=ys(layers[k]);for(let i=0;i<layers[k].length;i++){nodes.push(`<circle class="net-node" data-stage="${k}" data-value="${layers[k][i]}" cx="${xs[k]}" cy="${yy[i]}" r="27" fill="#101a2d" stroke="${cols[k]}" stroke-width="3"/><text x="${xs[k]}" y="${yy[i]+5}" text-anchor="middle" fill="#f8fafc" font-size="13" font-family="ui-monospace,monospace">${layers[k][i].toFixed(2)}</text>`)}svg.insertAdjacentHTML('beforeend',`<text x="${xs[k]}" y="365" text-anchor="middle" fill="#d6d8e1" font-size="15" font-weight="700">${['INPUT','HIDDEN · SIGMOID','OUTPUT'][k]}</text>`)}svg.insertAdjacentHTML('afterbegin',`<g class="net-edges">${edges.join('')}</g><g class="net-nodes">${nodes.join('')}</g>`);el.__vfNetwork={layers};el.querySelector('.network-status').textContent=`hidden: ${hidden.map(v=>v.toFixed(3)).join(' · ')}    output: ${outputs.map(v=>v.toFixed(3)).join(' · ')}`;}}
function setUpThree(entries=els){for(const {el,l} of entries){const canvas=el.querySelector('canvas.vf-three');if(!canvas||!window.THREE)continue;const p=l.params||{},kind=canvas.dataset.kind,T=window.THREE,scene=new T.Scene(),camera=new T.PerspectiveCamera(38,620/450,.1,100);camera.position.set(0,0,kind==='globe_network'?7.5:7);const color=new T.Color(p.accent||'#8b5cf6'),secondary=new T.Color(p.secondary||'#22d3ee');let renderer=null,group=new T.Group();scene.add(group);scene.add(new T.AmbientLight(0xffffff,2.2));let light=new T.PointLight(0xffffff,30);light.position.set(-3,4,5);scene.add(light);if(kind==='embedding_cloud'){let N=Math.max(60,Math.min(1500,+p.point_count||360)),pos=[],cols=[],sizes=[],st=(C.seed||1)>>>0,rnd=()=>((st=(st*1664525+1013904223)>>>0)/4294967296);for(let i=0;i<N;i++){let u=rnd()*Math.PI*2,v=Math.acos(2*rnd()-1),r=1.25+.65*rnd();pos.push(r*Math.sin(v)*Math.cos(u),r*Math.sin(v)*Math.sin(u),r*Math.cos(v));const c=color.clone().lerp(secondary,rnd());cols.push(c.r,c.g,c.b);sizes.push(1)}let geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('color',new T.Float32BufferAttribute(cols,3));let points=new T.Points(geo,new T.PointsMaterial({size:.075,vertexColors:true,transparent:true,opacity:.9,sizeAttenuation:true}));group.add(points);for(let i=0;i<4;i++){let ring=new T.Mesh(new T.TorusGeometry(2.35+i*.12,.006,4,128),new T.MeshBasicMaterial({color:i%2?secondary:color,transparent:true,opacity:.23}));ring.rotation.set(i*.45,Math.PI/2-i*.28,0);group.add(ring)}}else if(kind==='orbital_lab'){let core=new T.Mesh(new T.IcosahedronGeometry(.72,3),new T.MeshStandardMaterial({color:color,metalness:.65,roughness:.22,emissive:color,emissiveIntensity:.18}));group.add(core);for(let i=0;i<3;i++){let ring=new T.Mesh(new T.TorusGeometry(1.55+i*.42,.018,8,160),new T.MeshBasicMaterial({color:i%2?secondary:color,transparent:true,opacity:.75}));ring.rotation.set(.7+i*.46,.35+i*.7,.2);group.add(ring);let orb=new T.Mesh(new T.SphereGeometry(.12+i*.025,24,16),new T.MeshStandardMaterial({color:i%2?secondary:0xffffff,emissive:i%2?secondary:color,emissiveIntensity:.28}));orb.position.set(1.55+i*.42,0,0);ring.add(orb)}}else{let globe=new T.Mesh(new T.SphereGeometry(1.75,48,32),new T.MeshBasicMaterial({color:0x101a30,transparent:true,opacity:.82}));group.add(globe);let points=[],latN=8,lonN=15;for(let i=1;i<latN;i++)for(let j=0;j<lonN;j++){let lat=Math.PI*(i/latN-.5),lon=2*Math.PI*j/lonN+(i%2)*.14,r=1.79;points.push([r*Math.cos(lat)*Math.cos(lon),r*Math.sin(lat),r*Math.cos(lat)*Math.sin(lon)])}let pg=new T.BufferGeometry().setFromPoints(points.map(v=>new T.Vector3(...v)));group.add(new T.Points(pg,new T.PointsMaterial({color:secondary,size:.07})));for(let i=0;i<points.length;i++){let v=points[i],w=points[(i+Math.floor(lonN/2))%points.length];if(i%3!==0)continue;let geo=new T.BufferGeometry().setFromPoints([new T.Vector3(...v),new T.Vector3(...w)]);group.add(new T.Line(geo,new T.LineBasicMaterial({color:color,transparent:true,opacity:.66})))}}try{renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:!C.realtime,preserveDrawingBuffer:true});renderer.setPixelRatio(C.realtime ? .75 : 1);renderer.setSize(620,450,false);renderer.setClearColor(0x000000,0);renderer.outputColorSpace=T.SRGBColorSpace;threeScenes.push({renderer,scene,camera,group,l,kind})}catch(err){canvas.dataset.fallback='webgl-unavailable';canvas.title='WebGL unavailable; using deterministic 2D preview';const output=document.createElement('canvas');output.width=620;output.height=450;output.className='vf-three-fallback';output.style.cssText=canvas.style.cssText;canvas.style.display='none';canvas.after(output);const fb={l,canvas:output,kind,seed:C.seed>>>0,accent:p.accent,secondary:p.secondary};threeFallbacks.push(fb);drawThreeFallback(fb)}}}
setUpD3();setupNeural();if(!C.realtime)setUpThree();
window.vfEvents=C.layers.flatMap(l=>{if(l.template!=='waveform')return [];const p=l.params||{},sf=+(l.start_frame||0),dur=Math.max(0,+(l.duration_frames||0));return (p.cues||[]).filter(c=>{const f=sf+(+c.frame||0);return f>=sf&&f<sf+dur}).map((c,i)=>({id:`${l.id||'waveform'}:${i}`,event:String(c.name||'audio_cue'),time_seconds:(sf+(+c.frame||0))/(C.fps||30),position:[+(l.x??.5),+(l.y??.5)],intensity:Math.max(0,Math.min(1,+(c.intensity??.35)))}))});window.vfRender=function(frame){
for(const entry of els){
 const {el,l}=entry, sf=l.start_frame??0, dur=Math.max(1,l.duration_frames??1), local=frame-sf;
 const active=local>=0&&local<dur,p=l.params||{};
 if(entry.active!==active){
   el.style.visibility=active?'visible':'hidden';
   entry.active=active;
 }
 if(!active){if(entry.opacity!==0){el.style.opacity='0';entry.opacity=0;}continue;}
 if(C.realtime&&!entry.positioned&&el.querySelector('canvas.vf-three'))setUpThree([entry]);
 if(!entry.positioned){
   const full=['gradient_backdrop','ambient_grid','particle_field','rgb_glitch','wipe_transition','light_leak'].includes(l.template);
   const scale=(l.scale??1)*(full?1:Math.min(W/1280,H/720));
   const x=(l.x??.5)*W,y=(l.y??.5)*H;
   if(!C.realtime&&['embedding_cloud','orbital_lab','globe_network'].includes(l.template)){
     el.style.zoom=scale;
     const box=el.getBoundingClientRect();
     el.style.left=(x-box.width/2)+'px';el.style.top=(y-box.height/2)+'px';
   }else{
     el.style.left=x+'px';el.style.top=y+'px';
     el.style.transform=`translate(-50%,-50%) scale(${scale})`;
   }
   el.style.zIndex=l.z??0;
   entry.positioned=true;
 }
 const fadeFrames=Math.max(1,p.fade_frames||12);
 const opacity=(l.opacity??1)*Math.min(1,local/fadeFrames,(dur-local)/fadeFrames);
 if(entry.opacity!==opacity){el.style.opacity=opacity;entry.opacity=opacity;}
if(active&&l.template==='matrix_rehearsal'){const q=local/dur;for(const node of el.querySelectorAll('[data-result]')){const result=node.dataset.result==='true';node.style.opacity=result&&q<.44?'.08':'1';if(node.classList.contains('matrix-focus'))node.firstElementChild.setAttribute('stroke',q>.21&&(!result||q>=.44)?'#5ed5d6':'#556777');}el.querySelector('.matrix-formula').style.opacity=q>.23?'1':'0';}if(l.template==='inventory_recipe'){const g=el.querySelector('.recipe-motion');if(g){const t=Math.max(0,local)/(C.fps||30),family=p.family||'';if(['lighting_control','environment_lighting','camera_optics','compositing_grade'].includes(family))g.setAttribute('transform',`scale(${1+.08*Math.sin(t*1.5)})`);else if(family==='vectors_3d')g.setAttribute('opacity',String(.5+.5*Math.sin(t*2)));else if(['atmosphere_vfx','optical_signal_vfx','audio_voice','background_2d_svg'].includes(family))g.setAttribute('transform',`translate(${Math.sin(t*1.2)*24} ${Math.cos(t*.8)*10})`);else g.setAttribute('transform',`translate(${Math.sin(t*1.4)*34} 0)`);}}if(l.template==='pendulum'){let arm=el.querySelector('.pendulum-arm');if(arm){let t=Math.max(0,local)/(C.fps||30),period=Math.max(.4,+p.period_seconds||2.4),decay=Math.exp(-Math.max(0,+p.damping||.08)*t),angle=(+p.angle_degrees||28)*Math.PI/180*decay*Math.cos(2*Math.PI*t/period);arm.setAttribute('transform',`rotate(${angle*180/Math.PI} 200 30)`)}}if(l.template==='robot_mascot'){let body=el.querySelector('.robot-body');if(body){let t=Math.max(0,local)/(C.fps||30),amp=+p.bob_pixels||8;body.setAttribute('transform',`translate(0 ${Math.sin(t*5)*amp})`)}}if(l.template==='transformer_layers'){let n=(p.layers||4),phase=Math.max(0,local/Math.max(1,dur))*n;el.querySelectorAll('.transformer-stage').forEach((g,i)=>{let q=Math.max(0,Math.min(1,phase-i));g.style.opacity=String(.22+q*.78);g.querySelectorAll('.attention-edge').forEach((edge,j)=>edge.setAttribute('stroke-opacity',String(.08+q*(.22+((j+i)%5)*.07))))})}if(l.template==='neural_network'){let net=el.__vfNetwork;if(net){let phase=Math.max(0,Math.min(1,local/Math.max(1,dur)))*3;el.querySelectorAll('.net-node').forEach(n=>{let k=+n.dataset.stage,v=+n.dataset.value,q=Math.max(0,Math.min(1,phase-k));n.setAttribute('fill',q>0?`rgba(139,92,246,${.16+Math.abs(v)*.46*q})`:'#101a2d');n.setAttribute('stroke-width',String(2+q*2))});el.querySelectorAll('.net-edge').forEach(e=>{let q=Math.max(0,Math.min(1,phase-(+e.dataset.stage)));e.setAttribute('stroke-opacity',String(.12+q*.55))})}}if(l.template==='token_sampler'&&el.__vfSampler){const sm=el.__vfSampler,idx=Math.floor(Math.max(0,local)/sm.interval);let state=(sm.seed+Math.imul(idx+1,0x9e3779b1))>>>0;state=(Math.imul(state,1664525)+1013904223)>>>0;const r=state/4294967296;let sum=0,chosen=sm.probs.length-1;for(let i=0;i<sm.probs.length;i++){sum+=sm.probs[i];if(r<sum){chosen=i;break}}sm.bars.attr('fill',d=>d.i===chosen?(p.secondary||'#22d3ee'):(p.accent||'#8b5cf6')).attr('opacity',d=>d.i===chosen?1:.58);el.querySelector('.sample-token').textContent=sm.tokens[chosen];el.querySelector('.sample-counter').textContent=`draw ${idx+1} · p=${sm.probs[chosen].toFixed(3)}`}if(l.template==='wipe_transition'){let q=Math.max(0,Math.min(1,local/Math.max(1,dur))),ease=p.easing==='linear'?q:q*q*(3-2*q),dir=p.direction||'left',w=el.querySelector('.vf-wipe');if(w){let inset=100*(1-ease);w.style.clipPath=dir==='right'?`inset(0 0 0 ${inset}%)`:dir==='up'?`inset(${inset}% 0 0 0)`:dir==='down'?`inset(0 0 ${inset}% 0)`:`inset(0 ${inset}% 0 0)`}}if(l.template==='light_leak'){let leak=el.querySelector('.vf-light-leak');if(leak){let t=Math.max(0,local)/Math.max(1,dur),pulse=Math.pow(Math.max(0,Math.sin(Math.PI*t)),.7);leak.style.opacity=String(pulse*(p.intensity??.65));leak.style.backgroundPosition=`${Math.round((t*130)%100)}% ${Math.round(50+35*Math.sin(t*Math.PI*2))}%`}}if(l.template==='rgb_glitch'){let t=Math.max(0,local),period=Math.max(3,+p.burst_interval_frames||24),phase=(t%period)/period,strength=Math.max(0,1-Math.abs(phase-.38)/.28)*(+p.strength||1);el.querySelectorAll('.glitch-band').forEach((band,i)=>{let h=(Math.sin((frame+1)*12.9898+i*78.233)*43758.5453)%1;if(h<0)h+=1;band.setAttribute('x',String((h-.5)*54*strength));band.setAttribute('opacity',String(Math.max(0,(h>.38?.15+.55*h:0)*strength)));band.setAttribute('height',String(Math.max(2,H/(+p.bands||12)*(.1+.4*h)*strength)))})}}for(const s of threeScenes){if(frame!==0&&(frame<(s.l.start_frame||0)||frame>=(s.l.start_frame||0)+(s.l.duration_frames||1)))continue;let local=Math.max(0,frame-(+(s.l.start_frame||0)))/(C.fps||30),spin=(+(s.l.params||{}).spin||.16);s.group.rotation.y=local*spin;s.group.rotation.x=Math.sin(local*.22)*.12;if(s.kind==='globe_network')s.group.rotation.y=local*spin*.65;s.renderer.render(s.scene,s.camera)}for(const f of threeFallbacks){if(!f.l||frame>=(f.l.start_frame??0)&&frame<(f.l.start_frame??0)+(f.l.duration_frames??1))drawThreeFallback(f,frame);}return true};window.vfRender(0);for(let i=threeScenes.length-1;i>=0;i--){const s=threeScenes[i],gl=s.renderer.getContext(),buf=new Uint8Array(s.renderer.domElement.width*s.renderer.domElement.height*4);gl.finish();gl.readPixels(0,0,s.renderer.domElement.width,s.renderer.domElement.height,gl.RGBA,gl.UNSIGNED_BYTE,buf);let visible=false;for(let k=0;k<buf.length;k+=4)if(buf[k]+buf[k+1]+buf[k+2]>24&&buf[k+3]>3){visible=true;break}if(!visible){s.renderer.dispose();const old=s.renderer.domElement,fb=document.createElement('canvas');fb.width=old.width;fb.height=old.height;fb.className='vf-three-fallback';fb.style.cssText=old.style.cssText;old.style.display='none';old.after(fb);const q={l:s.l,canvas:fb,kind:s.kind,seed:C.seed>>>0,accent:(s.l.params||{}).accent,secondary:(s.l.params||{}).secondary};threeFallbacks.push(q);threeScenes.splice(i,1);drawThreeFallback(q,0)}}
})();</script></body></html>'''
