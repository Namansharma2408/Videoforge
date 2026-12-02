from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .base import ShotRenderer
from ..simulations import attention_state, breadth_first_search, event_plan


class HTMLRenderer(ShotRenderer):
    engine = "html"

    def collect_events(self, job: dict[str, Any]) -> list[dict[str, Any]]:
        if job.get("events") is not None:
            return job["events"]
        shot = job.get("shot", {})
        if shot.get("template") == "parallel_workers":
            return [
                {"id": "workers_first_wave", "event": "compute.cores_activated", "time_seconds": 2.1,
                 "position": [.34, .54], "intensity": .32, "material": "digital"},
                {"id": "workers_second_wave", "event": "compute.wave_completed", "time_seconds": 8.8,
                 "position": [.72, .54], "intensity": .38, "material": "digital"},
            ]
        return event_plan(shot)

    def validate(self, shot: dict[str, Any]) -> list[str]:
        errors = []
        if shot.get("template") not in {"parallel_workers", "gpu_memory_hierarchy", "attention_heatmap",
                                         "network_journey", "bfs_frontier"}:
            errors.append(f"unsupported HTML template: {shot.get('template')}")
        params = shot.get("params", {})
        try:
            if shot.get("template") == "network_journey" and params.get("stage") not in {"dns", "handshake", "payload"}:
                errors.append("network_journey stage must be dns, handshake, or payload")
            elif shot.get("template") == "attention_heatmap":
                attention_state(params)
                if params.get("stage") not in {"scores", "weights", "context"}:
                    errors.append("attention_heatmap stage must be scores, weights, or context")
            elif shot.get("template") == "bfs_frontier":
                state = breadth_first_search(params["graph"], params["start"], params["target"])
                if not params.get("positions") or set(state["distance"]) - set(params["positions"]):
                    errors.append("bfs_frontier requires positions for every reachable graph node")
                if params.get("stage") not in {"seed", "expand", "path"}:
                    errors.append("bfs_frontier stage must be seed, expand, or path")
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"invalid {shot.get('template')} simulation parameters: {exc}")
        try:
            import playwright.sync_api  # noqa: F401
        except ImportError:
            errors.append("Playwright is missing; install project dependencies and run `playwright install chromium`")
        if not (shutil.which("google-chrome-stable") or shutil.which("chromium") or Path.home().joinpath(".cache/ms-playwright/chromium-1234/chrome-linux64/chrome").exists()):
            errors.append("Chromium executable not found")
        return errors

    def prepare(self, shot: dict[str, Any], work: Path, width: int, height: int, fps: int) -> dict[str, Any]:
        work.mkdir(parents=True, exist_ok=True)
        html = work / "shot.html"
        html.write_text(self.preview_html(shot), encoding="utf-8")
        return {"shot": shot, "work": work, "html": html, "width": width, "height": height, "fps": fps,
                "duration": float(shot["target_seconds"]), "output": work / "shot.mp4"}

    def preview_html(self, shot: dict[str, Any], size: tuple[int, int] | None = None) -> str:
        """Build the same simulation page for interactive playback or frame capture."""
        params = dict(shot.get("params", {}))
        template = shot.get("template")
        config_data = {"title": params.get("title", "PARALLEL WORK"),
                             "tasks": int(shot.get("params", {}).get("tasks", 64)),
                             "workers_a": int(shot.get("params", {}).get("workers_a", 4)),
                             "workers_b": int(shot.get("params", {}).get("workers_b", 32)),
                             "duration": float(shot["target_seconds"]), "stage": params.get("stage", ""),
                             "events": event_plan(shot)}
        if template == "attention_heatmap":
            config_data["model"] = attention_state(params)
            html_source = _ATTENTION_HTML
        elif template == "network_journey":
            html_source = _NETWORK_HTML
        elif template == "bfs_frontier":
            config_data["model"] = breadth_first_search(params["graph"], params["start"], params["target"])
            config_data["positions"] = params["positions"]
            config_data["graph"] = params["graph"]
            html_source = _BFS_HTML
        else:
            html_source = _HTML
        if size:
            config_data["width"], config_data["height"] = size
        config = json.dumps(config_data, separators=(",", ":"))
        config = config.replace("</", "<\\/")
        return html_source.replace("__CONFIG__", config)

    def render(self, job: dict[str, Any]) -> Path:
        errors = self.validate(job["shot"])
        if errors:
            raise RuntimeError("HTML shot validation failed: " + "; ".join(errors))
        from playwright.sync_api import sync_playwright
        encoder = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe",
                   "-framerate", str(job["fps"]), "-vcodec", "png", "-i", "pipe:0",
                   "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                   "-pix_fmt", "yuv420p", str(job["output"])]
        chrome = shutil.which("google-chrome-stable") or shutil.which("chromium")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, executable_path=chrome, args=["--disable-gpu", "--no-sandbox"] if chrome else ["--no-sandbox"])
            from importlib.metadata import version
            job["engine_version"] = f"Chromium {browser.version} / Playwright {version('playwright')}"
            page = browser.new_page(viewport={"width": job["width"], "height": job["height"]}, device_scale_factor=1)
            browser_log = []
            page.on("console", lambda msg: browser_log.append({"type": msg.type, "text": msg.text}))
            page.on("pageerror", lambda exc: browser_log.append({"type": "pageerror", "text": str(exc)}))
            page.goto(job["html"].resolve().as_uri(), wait_until="load", timeout=15000)
            page.evaluate("document.fonts.ready")
            page.wait_for_function("window.simulation && window.simulation.ready === true", timeout=15000)
            with tempfile.TemporaryFile() as stderr, subprocess.Popen(
                encoder, stdin=subprocess.PIPE, stderr=stderr
            ) as ffmpeg:
                try:
                    for index in range(round(job["duration"] * job["fps"])):
                        page.evaluate("t => window.simulation.renderFrame(t)", index / job["fps"])
                        ffmpeg.stdin.write(page.screenshot(animations="disabled"))
                    ffmpeg.stdin.close()
                    ffmpeg.wait(timeout=120)
                except BrokenPipeError as exc:
                    ffmpeg.wait(timeout=10)
                    stderr.seek(0)
                    raise RuntimeError(stderr.read().decode(errors="replace").strip() or
                                       "HTML encoder closed its frame input early") from exc
                except BaseException:
                    ffmpeg.kill()
                    raise
                if ffmpeg.returncode:
                    stderr.seek(0)
                    raise RuntimeError(stderr.read().decode(errors="replace").strip() or "HTML video encoding failed")
            job["events"] = page.evaluate("window.simulation.getEvents()")
            browser.close()
        (job["work"] / "browser.log").write_text("\n".join(json.dumps(row) for row in browser_log) + "\n", encoding="utf-8")
        return job["output"]


_HTML = r'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:VFInter;src:local("Inter"),local("Inter Display")}*{box-sizing:border-box}
html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#080b10;color:#f3f2ed;font:500 24px VFInter,Arial,sans-serif}
canvas{width:100%;height:100%;display:block}
</style></head><body><canvas id="c"></canvas><script>
const cfg=__CONFIG__,canvas=document.querySelector('#c'),ctx=canvas.getContext('2d');canvas.width=cfg.width??innerWidth;canvas.height=cfg.height??innerHeight;
const events=[{id:'workers_first_wave',event:'compute.cores_activated',time_seconds:2.1,position:[.34,.54],intensity:.32,material:'digital'},
{id:'workers_second_wave',event:'compute.wave_completed',time_seconds:8.8,position:[.72,.54],intensity:.38,material:'digital'}];
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const ease=x=>{x=clamp(x);return x*x*(3-2*x)};
function text(s,x,y,size,color,weight=500,tracking=0){ctx.fillStyle=color;ctx.font=`${weight} ${size}px VFInter,Arial`;ctx.letterSpacing=`${tracking}px`;ctx.fillText(s,x,y);ctx.letterSpacing='0px'}
function line(x1,y1,x2,y2,color,width=1){ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke()}
function glowDot(x,y,r,color,alpha=1){ctx.globalAlpha=alpha;ctx.shadowColor=color;ctx.shadowBlur=r*3;ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();ctx.shadowBlur=0;ctx.globalAlpha=1}
function renderFrame(t){const w=canvas.width,h=canvas.height;ctx.clearRect(0,0,w,h);
const bg=ctx.createLinearGradient(0,0,w,h);bg.addColorStop(0,'#101922');bg.addColorStop(.48,'#0a0e13');bg.addColorStop(1,'#080a0e');ctx.fillStyle=bg;ctx.fillRect(0,0,w,h);
// Low-contrast technical grid falls away into darkness; it is texture, not a dashboard.
ctx.save();ctx.globalAlpha=.075;for(let x=0;x<w;x+=Math.max(24,w*.035))line(x,0,x,h,'#b7c6c9',1);for(let y=0;y<h;y+=Math.max(24,h*.055))line(0,y,w,y,'#b7c6c9',1);ctx.restore();
const vignette=ctx.createRadialGradient(w*.51,h*.48,h*.04,w*.51,h*.48,h*.8);vignette.addColorStop(0,'rgba(8,11,16,0)');vignette.addColorStop(1,'rgba(2,4,7,.68)');ctx.fillStyle=vignette;ctx.fillRect(0,0,w,h);
const intro=ease(t/1.0), phase=clamp((t-1.6)/Math.max(1,cfg.duration-3.8)), p4=ease(phase), p32=ease(phase*1.15);
text('A THOUGHT EXPERIMENT',w*.075,h*.12,Math.max(15,Math.round(h*.022)),'#91a4a8',600,2.1);
text('64',w*.073,h*.27,Math.round(h*.116),'#f2eee5',650);
text('independent tasks',w*.205,h*.25,Math.round(h*.035),'#d8d7d0',500);
text('Same work. Two ways to schedule it.',w*.207,h*.30,Math.round(h*.021),'#88989b',400);
const fieldX=w*.25, fieldW=w*.68, rowY=[h*.48,h*.70], colors=['#dc5145','#59c6c0'], workerCounts=[cfg.workers_a,cfg.workers_b];
for(let row=0;row<2;row++){
 const workers=workerCounts[row], cols=workers===4?4:16, rows=Math.ceil(workers/cols), y=rowY[row], col=colors[row], p=row?p32:p4, totalW=Math.min(fieldW*.68,cols*h*.050), cellW=totalW/cols, cellH=Math.min(h*.028,cellW*.48), gapX=cellW*.14;
 text(String(workers).padStart(2,'0'),w*.075,y+h*.02,Math.round(h*.058),row?'#dce9e4':'#e8d9d3',600);
 text('workers',w*.077,y+h*.055,Math.max(15,Math.round(h*.020)),'#849397',500);
 const waveCount=Math.ceil(cfg.tasks/workers), waveProgress=p*waveCount, activeWave=Math.min(waveCount-1,Math.floor(waveProgress));
 for(let i=0;i<workers;i++){
   const x=fieldX+(i%cols)*(cellW+gapX), yy=y+Math.floor(i/cols)*(cellH*1.65), active=(phase>0 && (row===0?waveProgress:waveProgress)>=0);
   const fill=active&&i<cfg.tasks-activeWave*workers?col:'#263138';
   ctx.globalAlpha=active?.93:.72;ctx.fillStyle=fill;ctx.beginPath();ctx.roundRect(x,yy,cellW,cellH,cellH*.42);ctx.fill();ctx.globalAlpha=1;
   if(active&&i<cfg.tasks-activeWave*workers){const q=(phase*3.7+i*.071+row*.21)%1;glowDot(x+cellW*q,yy+cellH/2,Math.max(1.5,h*.003),row?'#d9fbf2':'#ffe5da',.8)}
 }
 const cycles=Math.max(0,Math.min(waveCount,Math.floor(waveProgress)));
 text(`${cycles} / ${waveCount} waves`,fieldX,y+rows*cellH*1.65+h*.045,Math.max(15,Math.round(h*.020)),'#a4b0ad',500);
 if(row===0)line(w*.075,h*.605,w*.925,h*.605,'rgba(190,205,200,.16)',1);
}
// A shared stream of work flows into each schedule. Particles are deterministic at arbitrary seeks.
const flowT=clamp((t-2.0)/3.2);for(let i=0;i<18;i++){const phaseDot=(flowT*1.7+i/18)%1,x=w*.18+(fieldX-w*.18)*phaseDot,y=h*.385+(i%3-1)*h*.012;glowDot(x,y,Math.max(1.2,h*.0024),i%2?'#d5e0da':'#a2bab9',.2+.45*ease(flowT))}
const footY=h*.90;line(w*.075,footY,w*.925,footY,'rgba(190,205,200,.24)',1);
if(w<=720){
 text('Equal-duration tasks · no scheduling overhead',w*.075,h*.935,10,'#a5b0ad',500);
 text('This model does not predict speedup.',w*.075,h*.973,10,'#c0c7c2',500);
}else{
 text('ILLUSTRATION · equal task duration · no scheduling overhead',w*.075,h*.945,Math.max(14,Math.round(h*.018)),'#a5b0ad',500,1.1);
 ctx.textAlign='right';text('Capacity shown; speedup is not predicted.',w*.925,h*.945,Math.max(14,Math.round(h*.018)),'#c0c7c2',500);ctx.textAlign='left';
}
}
window.simulation={ready:true,initialize:async()=>{},reset:()=>{},step:()=>{},seek:async t=>renderFrame(t),renderFrame:async t=>renderFrame(t),getState:()=>({}),getEvents:()=>events,dispose:()=>{}};renderFrame(0);
</script></body></html>'''

_NETWORK_HTML = r'''<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#07111a;color:#eaf2f1;font:500 22px Inter,Arial,sans-serif}canvas{display:block;width:100%;height:100%}
</style></head><body><canvas id="c"></canvas><script>
const cfg=__CONFIG__,c=document.querySelector('#c'),x=c.getContext('2d');c.width=cfg.width??innerWidth;c.height=cfg.height??innerHeight;
const C={bg:'#07111a',ink:'#edf4f1',muted:'#839aa0',line:'#28424d',cyan:'#52d7dc',blue:'#568fd3',gold:'#e8b86d'};
const clamp=(a)=>Math.max(0,Math.min(1,a)),ease=(a)=>{a=clamp(a);return a*a*(3-2*a)};
function label(s,xp,yp,size,color=C.ink,weight=500){x.fillStyle=color;x.font=`${weight} ${size}px Inter,Arial`;x.fillText(s,xp,yp)}
function route(points,active,color,alpha=.45,width=2){for(let j=1;j<points.length;j++){const a=points[j-1],b=points[j],p=ease(active*points.length-j+1);x.globalAlpha=alpha;x.strokeStyle=color;x.lineWidth=width;x.beginPath();x.moveTo(a[0],a[1]);x.lineTo(b[0],b[1]);x.stroke();x.globalAlpha=1;if(p>0){x.strokeStyle=color;x.lineWidth=width+1;x.globalAlpha=.85;x.beginPath();x.moveTo(a[0],a[1]);x.lineTo(a[0]+(b[0]-a[0])*p,a[1]+(b[1]-a[1])*p);x.stroke();x.globalAlpha=1}}}
function node(cx,cy,r,title,sub,color,lit){x.save();x.globalAlpha=lit?1:.62;x.shadowColor=color;x.shadowBlur=lit?22:0;x.strokeStyle=lit?color:'#3a4c53';x.lineWidth=2;x.beginPath();x.arc(cx,cy,r,0,Math.PI*2);x.fillStyle='#101e27';x.fill();x.stroke();x.shadowBlur=0;x.textAlign='center';label(title,cx,cy+r+28,17,C.ink,600);label(sub,cx,cy+r+49,14,C.muted,400);x.restore()}
function renderFrame(t){const w=c.width,h=c.height;x.clearRect(0,0,w,h);const g=x.createLinearGradient(0,0,w,h);g.addColorStop(0,'#10232c');g.addColorStop(.5,C.bg);g.addColorStop(1,'#04080d');x.fillStyle=g;x.fillRect(0,0,w,h);
for(let i=0;i<60;i++){const px=(i*139.7%w),py=(i*73.9%h);x.globalAlpha=.10;x.fillStyle=C.cyan;x.fillRect(px,py,1.5,1.5)}x.globalAlpha=1;
const stage=cfg.stage,dns=stage==='dns',handshake=stage==='handshake',p=clamp(t/cfg.duration);const title=dns?'A name becomes an address':handshake?'A connection is established':'A request travels and returns';label('ONE POSSIBLE HTTPS JOURNEY',w*.075,h*.12,16,C.muted,600);label(title,w*.075,h*.20,Math.max(25,h*.043),C.ink,600);
const points=dns?[[w*.16,h*.53],[w*.50,h*.53],[w*.84,h*.53]]:[[w*.17,h*.55],[w*.50,h*.55],[w*.83,h*.55]];
if(dns){route(points,clamp(p*2.5),C.cyan);route(points.slice().reverse(),clamp((p-.48)*2.4),C.gold,.48,2);node(...points[0],h*.055,'BROWSER','needs an address',C.cyan,p>.02);node(...points[1],h*.055,'RESOLVER','checks its cache',C.blue,p>.18);node(...points[2],h*.055,'DNS AUTHORITY','only on a cache miss',C.gold,p>.46);}
else if(handshake){route(points,clamp(p*2.1),C.cyan);route(points.slice().reverse(),clamp((p-.22)*2.1),C.blue,.5);node(...points[0],h*.07,'CLIENT','new connection',C.cyan,p>.02);node(...points[1],h*.07,'NETWORK','illustrative path',C.blue,p>.3);node(...points[2],h*.07,'SERVER','HTTPS endpoint',C.gold,p>.55);
const labels=['TCP opens an ordered stream','TLS 1.3 negotiates connection keys','Application data can now be protected'];const idx=Math.min(2,Math.floor(p*3));label(labels[idx],w*.22,Math.max(h*.78,h*.62+72),Math.max(h<=360?14:17,h*.027),idx===2?C.gold:C.cyan,500);
}else {route(points,clamp(p*2.2),C.cyan);route(points.slice().reverse(),clamp((p-.48)*2.2),C.gold,.5,2);node(...points[0],h*.07,'BROWSER','request + response',C.cyan,p>.02);node(...points[1],h*.07,'ROUTERS','each hop can differ',C.blue,p>.3);node(...points[2],h*.07,'WEB SERVER','returns page data',C.gold,p>.60);
const direction=p<.55?p*1.8:(p-.48)*1.8,pts=p<.55?points:points.slice().reverse(),q=ease(direction);const seg=Math.min(pts.length-2,Math.floor(q*(pts.length-1))),u=q*(pts.length-1)-seg,a=pts[seg],b=pts[seg+1];x.shadowColor=C.cyan;x.shadowBlur=18;x.fillStyle=p<.55?C.cyan:C.gold;x.beginPath();x.arc(a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u,8,0,Math.PI*2);x.fill();x.shadowBlur=0;}
if(dns){const q=ease(p<.52?p*1.9:(1-p)*2.1),returning=p>=.52;label(returning?'ADDRESS RESPONSE':'DNS LOOKUP',w*.075,h*.78,16,returning?C.gold:C.cyan,600);x.fillStyle=returning?C.gold:C.cyan;x.beginPath();x.arc(returning?points[2][0]-(points[2][0]-points[0][0])*q:points[0][0]+(points[2][0]-points[0][0])*q,points[0][1],7,0,Math.PI*2);x.fill()}
const caveat=dns?'A warm cache may skip upstream DNS queries.':handshake?'Illustration assumes a fresh TCP connection and ordinary TLS 1.3 handshake.':'A simplified path; persistence, caching and transport choices change the trip.';label(caveat,w*.075,h*.91,Math.max(14,h*.021),C.muted,400);window.simulation.state={stage,p};}
window.simulation={ready:true,renderFrame:async t=>renderFrame(t),seek:async t=>renderFrame(t),step:()=>{},reset:()=>{},getState:()=>window.simulation.state,getEvents:()=>cfg.events,dispose:()=>{}};renderFrame(0);
</script></body></html>'''

_ATTENTION_HTML = r'''<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#100e19;color:#f5f1fb;font:500 22px Inter,Arial,sans-serif}canvas{display:block;width:100%;height:100%}
</style></head><body><canvas id="c"></canvas><script>
const cfg=__CONFIG__,c=document.querySelector('#c'),x=c.getContext('2d'),m=cfg.model;c.width=cfg.width??innerWidth;c.height=cfg.height??innerHeight;
const colors={ink:'#f5f1fb',muted:'#aaa1b8',violet:'#a78bfa',pink:'#e879b8',surface:'#252033',line:'#524a61',blocked:'#db6574'};const clamp=a=>Math.max(0,Math.min(1,a)),ease=a=>{a=clamp(a);return a*a*(3-2*a)};
function txt(s,a,b,z,col=colors.ink,weight=500){x.fillStyle=col;x.font=`${weight} ${z}px Inter,Arial`;x.fillText(s,a,b)}
function renderFrame(t){const w=c.width,h=c.height;x.clearRect(0,0,w,h);const bg=x.createRadialGradient(w*.5,h*.5,5,w*.5,h*.5,w*.8);bg.addColorStop(0,'#221b31');bg.addColorStop(1,'#100e19');x.fillStyle=bg;x.fillRect(0,0,w,h);
const p=clamp(t/cfg.duration),stage=cfg.stage,query=m.query_index,n=m.tokens.length;txt('A TOY ATTENTION CALCULATION',w*.075,h*.115,16,colors.muted,600);txt(stage==='scores'?'Compare query with keys':stage==='weights'?'Mask the future, then normalize':'Combine the value vectors',w*.075,h*.20,Math.max(25,h*.043),colors.ink,600);
const x0=w*.10,cellW=Math.min(w*.16,190),gap=w*.025,y=h*.33;
// A query fans toward earlier keys. Arc brightness resolves with the measured attention weights.
const queryX=x0+query*(cellW+gap)+cellW/2, arcProgress=stage==='scores'?ease(p*1.6):stage==='weights'?ease(p*1.5):1;
for(let i=0;i<=query;i++){const keyX=x0+i*(cellW+gap)+cellW/2,weight=m.weights[i];x.beginPath();x.moveTo(queryX,y);x.bezierCurveTo(queryX,y-h*.12,keyX,y-h*.12,keyX,y);x.strokeStyle=colors.violet;x.lineWidth=1.5+weight*5;x.globalAlpha=.16+arcProgress*(.24+weight*.8);x.stroke();x.globalAlpha=1}
for(let i=0;i<n;i++){const xx=x0+i*(cellW+gap),future=i>query,weight=m.weights[i];let intensity=stage==='scores'?ease(p*1.7):stage==='weights'?weight:weight;
const rectY=y,rectH=h*.12;x.globalAlpha=future?.56:1;x.fillStyle=future?colors.surface:`rgba(167,139,250,${.14+.72*intensity})`;x.beginPath();x.roundRect(xx,rectY,cellW,rectH,12);x.fill();x.strokeStyle=future?colors.blocked:colors.violet;x.lineWidth=future?2:1.4;x.stroke();x.globalAlpha=1;
txt(m.tokens[i],xx+16,rectY+rectH*.48,Math.max(17,h*.027),future?colors.muted:colors.ink,600);txt(i===query?'QUERY':i>query?'MASKED FUTURE':'KEY / VALUE',xx+16,rectY+rectH*.79,Math.max(12,h*.017),future?colors.blocked:colors.muted,500);
if(stage==='scores'){const score=m.scaled_scores[i];txt(future?'blocked':score.toFixed(2),xx+16,rectY+rectH+34,Math.max(15,h*.021),future?colors.blocked:colors.violet,500)}
else {const bw=(cellW-28)*weight;if(!future){x.fillStyle=colors.violet;x.beginPath();x.roundRect(xx+14,rectY+rectH+12,Math.max(2,bw),Math.max(6,h*.014),6);x.fill()}txt(future?'0.000':weight.toFixed(3),xx+14,rectY+rectH+48,Math.max(14,h*.019),future?colors.blocked:colors.ink,500)}
}
const lineY=h*.66;x.strokeStyle='rgba(167,139,250,.3)';x.setLineDash([4,8]);x.beginPath();x.moveTo(w*.10,lineY);x.lineTo(w*.90,lineY);x.stroke();x.setLineDash([]);
const stageCopy=stage==='scores'?'score = q · k / √dₖ':stage==='weights'?'softmax(masked scores)':'output = Σ weightᵢ × valueᵢ';txt(stageCopy,w*.10,lineY+42,Math.max(17,h*.027),colors.violet,600);
if(stage==='context'){txt('CONTEXT VECTOR',w*.55,h*.745,14,colors.muted,600);const max=Math.max(...m.context_vector.map(Math.abs),.01),base=h*.89,bw=Math.max(28,w*.024),space=Math.max(72,w*.07);m.context_vector.forEach((value,i)=>{const xx=w*.55+i*space,bh=Math.abs(value)/max*h*.055;x.fillStyle=colors.violet;x.globalAlpha=.55+ease(p)*.45;x.beginPath();x.roundRect(xx,base-bh,bw,bh,6);x.fill();x.globalAlpha=1;txt(`v${i}`,xx,base+15,13,colors.muted,500);txt(value.toFixed(2),xx,base-bh-8,14,colors.ink,600)})}
else txt(stage==='scores'?'Made-up values · scaled dot products':'Weights sum to one over allowed positions',w*.10,h*.82,Math.max(15,h*.022),colors.muted,400);
txt(stage==='context'?'TOY VALUES · SINGLE QUERY ROW':'ONE QUERY ROW · SIMPLIFIED NUMERIC EXAMPLE',w*.10,stage==='context'?h*.82:h*.94,Math.max(13,h*.018),colors.muted,500);window.simulation.state={stage,p,weights:m.weights};}
window.simulation={ready:true,renderFrame:async t=>renderFrame(t),seek:async t=>renderFrame(t),step:()=>{},reset:()=>{},getState:()=>window.simulation.state,getEvents:()=>cfg.events,dispose:()=>{}};renderFrame(0);
</script></body></html>'''

_BFS_HTML = r'''<!doctype html><html><head><meta charset="utf-8"><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#17130f;color:#eee5d4;font:500 22px Inter,Arial,sans-serif}canvas{display:block;width:100%;height:100%}
</style></head><body><canvas id="c"></canvas><script>
const cfg=__CONFIG__,c=document.querySelector('#c'),x=c.getContext('2d'),m=cfg.model,pos=cfg.positions,graph=cfg.graph;c.width=cfg.width??innerWidth;c.height=cfg.height??innerHeight;
const C={ink:'#eee5d4',muted:'#a79b86',gold:'#d6a65e',rust:'#a9583e',line:'#5a4a38',paper:'#292219'};const clamp=a=>Math.max(0,Math.min(1,a)),ease=a=>{a=clamp(a);return a*a*(3-2*a)};
function txt(s,a,b,z,col=C.ink,weight=500){x.fillStyle=col;x.font=`${weight} ${z}px Inter,Arial`;x.fillText(s,a,b)}
function renderFrame(t){const w=c.width,h=c.height;x.clearRect(0,0,w,h);x.fillStyle='#17130f';x.fillRect(0,0,w,h);x.globalAlpha=.06;x.strokeStyle='#d8c7a8';for(let i=0;i<w;i+=32){x.beginPath();x.moveTo(i,0);x.lineTo(i,h);x.stroke()}x.globalAlpha=1;
const p=clamp(t/cfg.duration),stage=cfg.stage,trace=m.trace,phase=stage==='seed'?p*.34:stage==='expand'?.34+p*.48:.82+p*.18,processed=Math.min(trace.length,Math.floor(phase*trace.length)+1),visited=new Set(trace.slice(0,processed).map(r=>r.node));
txt('BREADTH-FIRST SEARCH',w*.075,h*.12,15,C.muted,600);txt(stage==='seed'?'Begin at A':stage==='expand'?'Search one layer at a time':'The first discovery fixes the distance',w*.075,h*.20,Math.max(24,h*.04),C.ink,600);
const xy={};for(const [id,v] of Object.entries(pos))xy[id]=[w*v[0],h*v[1]];
const pathMode=stage==='path'&&p>.32;
for(const [a,neighbors] of Object.entries(graph))for(const b of neighbors)if(a<b){const u=xy[a],v=xy[b],on=visited.has(a)&&visited.has(b),path=m.path.includes(a)&&m.path.includes(b)&&Math.abs(m.path.indexOf(a)-m.path.indexOf(b))===1&&pathMode;
x.strokeStyle=path?C.rust:pathMode?C.line:on?C.gold:C.line;x.lineWidth=path?5:pathMode?1.4:on?2.5:1.5;x.beginPath();x.moveTo(u[0],u[1]);x.lineTo(v[0],v[1]);x.stroke();}
for(const [id,[nx,ny]] of Object.entries(xy)){const found=visited.has(id),path=stage==='path'&&m.path.includes(id)&&p>.32,col=path?C.rust:id===m.start?C.gold:found&&!pathMode?C.gold:'#514638';x.shadowColor=col;x.shadowBlur=found?12:0;x.fillStyle=found?'#34291c':'#211b14';x.strokeStyle=col;x.lineWidth=found?3:1.6;x.beginPath();x.arc(nx,ny,Math.max(18,h*.032),0,Math.PI*2);x.fill();x.stroke();x.shadowBlur=0;x.textAlign='center';txt(id,nx,ny+6,Math.max(17,h*.026),C.ink,600);x.textAlign='left';if(found)txt(String(m.distance[id]),nx+20,ny-18,14,C.gold,500)}
const current=trace[Math.max(0,processed-1)],q=current?current.queue_after:[];txt('QUEUE',w*.10,h*.78,14,C.muted,600);txt(`[ ${q.join('   ')} ]`,w*.10,h*.83,Math.max(18,h*.028),C.gold,500);
if(stage==='path'&&p>.58){txt(`ONE SHORTEST ROUTE   ${m.path.join('  →  ')}`,w*.10,h*.90,Math.max(16,h*.025),C.rust,600)}else{txt('TOY UNWEIGHTED GRAPH · EACH EDGE COSTS ONE STEP',w*.10,h*.90,Math.max(14,h*.020),C.muted,500)}
window.simulation.state={stage,p,visited:[...visited],queue:q,path:m.path};}
window.simulation={ready:true,renderFrame:async t=>renderFrame(t),seek:async t=>renderFrame(t),step:()=>{},reset:()=>{},getState:()=>window.simulation.state,getEvents:()=>cfg.events,dispose:()=>{}};renderFrame(0);
</script></body></html>'''
