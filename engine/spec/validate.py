from __future__ import annotations
import json, re
from pathlib import Path
from pydantic import ValidationError
from .models import VideoSpec
from .catalog import TEMPLATES, UNIVERSAL_CUES, CONTENT_FIELDS, NESTED_FIELDS, NESTED_REQUIRED_FIELDS

LIMITS={"steps":(2,6),"items":(2,6),"options":(2,4),"rows":(2,6),"branches":(2,6),"statements":(2,6),"lines":(2,8),"speakers":(2,2),"nodes":(2,9)}
ANIMATIONS={"fade_in","slide_in_left","slide_in_right","slide_in_up","slide_in_down","pop","write","type_on","draw","grow_from_center","fade_out","slide_out_left","slide_out_right","shrink","unwrite","highlight","pulse","underline","circle","shake","glow","flash","morph","replace_text","transform_matching","swap","move_to","zoom_in","zoom_out","pan_to"}
CUE_REQUIRED_ARGS={
 "show":"target","hide":"target","emphasize":"target style","mascot":"state","caption":"on",
 "highlight_words":"words","mascot_react":"state","add_word":"index","show_step":"index","activate_step":"index","complete_step":"index",
 "show_row":"index","highlight_row":"index","show_item":"index","highlight_item":"index",
 "show_point":"index","tick_point":"index","show_branch":"index","highlight_branch":"index",
 "say_line":"index","do_jump":"index","show_interval":"index","shade":"count",
 "show_statement":"index","show_reason":"index","highlight_number":"index",
 "type_line":"line","highlight_lines":"from to","show_note":"line","run_step":"step",
 "show_node":"id","show_edge":"from to","activate_node":"id","follow_path":"ids",
 "type_command":"index","show_output":"index","play_steps":"from to","set_pointer":"name index",
 "mark_sorted":"index","found":"index","insert":"index value","swap":"i j","highlight":"index",
 "traverse":"order","push":"value","enqueue":"value","transform_to":"index mode",
 "highlight_part":"step part","circle_part":"step part","mark_winner":"side",
 "color_pos":"index","cross_incorrect":"index","show_incorrect":"index","show_correct":"index","tick_correct":"index",
 "label_side":"index","show_angle":"index","highlight_col":"index","highlight_cell":"row col",
 "move_point":"function x","label_point":"index","mark_bug":"lines","mark_fix":"lines",
 "focus_item":"item","trace_path":"ids"
}

def _target_exists(content: dict, target: str) -> bool:
    parts=target.split("."); cur=content
    try:
        for part in parts:
            if isinstance(cur,list): cur=cur[int(part)]
            elif isinstance(cur,dict): cur=cur[part]
            else: return False
        return True
    except (KeyError,IndexError,ValueError,TypeError): return False

def _asset_registry():
    """Return canonical typed asset IDs from the shared asset manifest loader.

    Source manifests store IDs such as ``lucide/box`` and commonly omit an
    entry-level ``kind``. The spec API uses typed IDs such as
    ``icon:lucide/box``. Use the same loader as rendering so both layers agree.
    """
    from engine.assets.manifest import get_asset_manifest

    manifest = get_asset_manifest(reload=True)
    return {
        asset_id: asset_id.split(":", 1)[0]
        for asset_id in manifest._entries
    }

def _contrast(a: str, b: str) -> float:
    def lum(color):
        vals=[int(color[i:i+2],16)/255 for i in (1,3,5)]
        vals=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in vals]
        return .2126*vals[0]+.7152*vals[1]+.0722*vals[2]
    x,y=sorted([lum(a),lum(b)],reverse=True); return (x+.05)/(y+.05)

def _template_checks(scene, prefix, warnings):
    c=scene.content; errors=[]
    def err(code,path,msg): errors.append({"code":code,"path":f"{prefix}.content.{path}","message":msg})
    if scene.template=="recap" and not 2<=len(c.get("points",[]))<=6: err("E302","points","recap requires two to six points")
    if scene.template=="compare_two" and not 2<=len(c.get("rows",[]))<=5: err("E302","rows","compare_two requires two to five rows")
    if scene.template=="sentence_builder":
        words=c.get("words",[])
        if not 3<=len(words)<=9: err("E302","words","sentence_builder requires three to nine words")
    if scene.template=="word_card":
        if c.get("word") and c.get("example") and str(c["word"]).lower() not in str(c["example"]).lower(): err("E101","example","example sentence must contain the word")
    if scene.template=="analogy":
        for side in ("left","right"):
            if not isinstance(c.get(side),dict) or not c[side].get("label") or not c[side].get("asset"): err("E101",side,"analogy side requires label and asset")
    if scene.template=="dialogue":
        if len(c.get("speakers",[]))!=2: err("E302","speakers","dialogue requires exactly two speakers")
        for i,line in enumerate(c.get("lines",[])):
            if line.get("speaker") not in (0,1): err("E207",f"lines[{i}].speaker","speaker must be zero or one")
    if scene.template=="fraction_visual":
        den=c.get("denominator"); num=c.get("numerator")
        if c.get("model") not in {"bar","circle","grid"}: err("E102","model","model must be bar, circle, or grid")
        if isinstance(den,int) and not 2<=den<=12: err("E102","denominator","denominator must be between two and twelve")
        if isinstance(num,int) and isinstance(den,int) and not 0<=num<=den: err("E102","numerator","numerator must be between zero and denominator")
    if scene.template=="number_line":
        try:
            if float(c["min"])>=float(c["max"]) or float(c["step"])<=0: err("E102","min","number line requires min < max and positive step")
        except (KeyError,TypeError,ValueError): pass
    if scene.template=="shape_geometry" and c.get("shape") not in {"triangle","rectangle","square","circle","parallelogram","trapezoid","regular_polygon",None}:
        err("E102","shape","unsupported geometry shape")
    if scene.template=="scene3d":
        from engine.render.render3d import (CAMERA_SHOTS, ENGINES, LIGHTING_PRESETS,
                                            MAX_ASSETS, Render3DError, resolve_asset_ref)
        assets=c.get("assets",[])
        if not 1<=len(assets)<=MAX_ASSETS: err("E302","assets",f"scene3d requires one to {MAX_ASSETS} assets")
        for i,asset in enumerate(assets):
            try:
                resolve_asset_ref(asset["ref"])
            except Render3DError as exc:
                err("E202",f"assets[{i}].ref",str(exc))
            except KeyError:
                pass
        camera=c.get("camera") or {}
        if camera.get("shot") and camera["shot"] not in CAMERA_SHOTS:
            err("E102","camera.shot",f"camera.shot must be one of {', '.join(CAMERA_SHOTS)}")
        lighting=c.get("lighting") or {}
        if lighting.get("preset") and lighting["preset"] not in LIGHTING_PRESETS:
            err("E102","lighting.preset",f"lighting.preset must be one of {', '.join(LIGHTING_PRESETS)}")
        if c.get("engine") and c["engine"] not in ENGINES:
            err("E102","engine",f"engine must be one of {', '.join(ENGINES)}")
        motion=c.get("motion") or {}
        if motion.get("intro") and motion["intro"] not in {"none","rise","pop"}:
            err("E102","motion.intro","motion.intro must be none, rise, or pop")
    from engine.viz3d.templates import TEMPLATES_3D
    if scene.template in TEMPLATES_3D:
        any_of=TEMPLATES_3D[scene.template]["any_of"]
        if not any(c.get(k) not in (None,"",[],{}) for k in any_of):
            err("E101",any_of[0],f"{scene.template} needs one of: {', '.join(any_of)}")
        else:
            # Dry-run the planner: layout or parsing problems surface here,
            # long before Blender is started.
            try:
                from engine.viz3d import plan_viz3d
                plan=plan_viz3d(scene.model_dump(),{"theme":{"preset":"midnight_technology"}},540,960,30,300,quality="preview")
                for note in plan.get("notes",[]):
                    warnings.append({"code":"W801","path":f"{prefix}.content","message":note})
            except Exception as exc:
                err("E801","",f"3D scene could not be planned: {exc}")
    if scene.template=="algorithm_sort_search":
        if c.get("algorithm") not in {"bubble_sort","selection_sort","insertion_sort","linear_search","binary_search",None}: err("E102","algorithm","unsupported algorithm")
        if not 4<=len(c.get("values",[]))<=10: err("E302","values","algorithm requires four to ten values")
        if c.get("algorithm") in {"linear_search","binary_search"} and "target" not in c: err("E101","target","search algorithms require target")
    if scene.template=="flowchart":
        nodes=c.get("nodes",[]); ids=[n.get("id") for n in nodes]
        if len(ids)!=len(set(ids)): err("E201","nodes","flowchart node IDs must be unique")
        for i,edge in enumerate(c.get("edges",[])):
            if edge.get("from") not in ids or edge.get("to") not in ids: err("E207",f"edges[{i}]","edge endpoints must reference existing node IDs")
    if scene.template in {"code_trace","code_walkthrough"} and c.get("language")=="python":
        code=c.get("code",[]); source="\n".join(code) if isinstance(code,list) else str(code)
        try: __import__("ast").parse(source)
        except SyntaxError as exc: err("E601","code",f"Python code does not parse: {exc.msg}")
        if scene.template=="code_trace" and c.get("trace")=="auto":
            try:
                from engine.timeline.tracer import trace_python
                trace_python(code)
            except ValueError as exc:
                code="E603" if "E603" in str(exc) else "E601"
                err(code,"code",str(exc))
        if scene.template=="code_trace" and c.get("trace")!="auto" and isinstance(c.get("trace"),list):
            try:
                from engine.timeline.tracer import trace_python
                actual=trace_python(code); expected=c["trace"]
                if len(actual)!=len(expected): err("E602","trace","explicit trace step count does not match program execution")
                else:
                    for i,(actual_step,expected_step) in enumerate(zip(actual,expected)):
                        if any(str(actual_step.get(key))!=str(expected_step.get(key)) for key in ("line","set","output") if key in expected_step):
                            err("E602",f"trace[{i}]","explicit trace values disagree with safe execution"); break
            except ValueError as exc:
                warnings.append({"code":"W602","path":f"{prefix}.content.trace","message":f"trace could not be independently verified: {exc}"})
    if scene.template=="graph_plot":
        import ast
        allowed=(ast.Expression,ast.BinOp,ast.UnaryOp,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow,ast.USub,ast.UAdd,ast.Constant,ast.Name,ast.Call,ast.Load)
        names={"x","pi","e","sin","cos","tan","sqrt","abs","log","exp"}
        for i,item in enumerate(c.get("functions",[])):
            try:
                tree=ast.parse(str(item.get("expr","")),mode="eval")
                if any(not isinstance(n,allowed) for n in ast.walk(tree)) or any(isinstance(n,ast.Name) and n.id not in names for n in ast.walk(tree)) or any(isinstance(n,ast.Call) and (not isinstance(n.func,ast.Name) or n.func.id not in names-{"x","pi","e"}) for n in ast.walk(tree)):
                    err("E703",f"functions[{i}].expr","expression is outside the supported mathematical grammar")
            except SyntaxError: err("E703",f"functions[{i}].expr","invalid mathematical expression")
    if scene.template=="equation_steps":
        if not 2<=len(c.get("steps",[]))<=7: err("E302","steps","equation_steps requires two to seven steps")
        for i,step in enumerate(c.get("steps",[])):
            equation="".join(step.get("parts",[])); depth=0
            for char in equation:
                if char=="{": depth+=1
                elif char=="}": depth-=1
                if depth<0: break
            if depth!=0: err("E701",f"steps[{i}].parts","LaTeX braces are unbalanced")
    return errors

def validate_file(path: str|Path, strict: bool=False) -> dict:
    source_path=Path(path)
    if source_path.stat().st_size>2*1024*1024: return {"ok":False,"errors":[{"code":"E101","path":"$","message":"spec exceeds the two megabyte size limit"}],"warnings":[]}
    try: raw=json.loads(source_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError,UnicodeDecodeError) as exc: return {"ok":False,"errors":[{"code":"E101","path":"$","message":f"invalid UTF-8 JSON: {exc}"}],"warnings":[]}
    try: spec=VideoSpec.model_validate(raw)
    except ValidationError as exc:
        problems=[]
        for e in exc.errors():
            loc=e.get("loc",()); code="E103" if loc and loc[0]=="spec_version" else ("E102" if e.get("type")=="literal_error" else "E101")
            problems.append({"code":code,"path":".".join(map(str,loc)),"message":e["msg"]})
        return {"ok":False,"errors":problems,"warnings":[]}
    errors=[]; warnings=[]; scene_ids=[s.id for s in spec.scenes]; assets=_asset_registry()
    # Long-form tutorials follow different editorial limits than short reels:
    # a scene may run for minutes, the code panel is wider, and the narration
    # can carry the vocabulary of a real technical walkthrough.
    long_form = spec.meta.video_type == "long_form_tutorial"
    max_scene_seconds = 180 if long_form else 45
    # The code panel shrinks the mono font until the longest line fits. On a
    # 1080 pixel wide portrait frame a fifty-six character line still lands
    # near twenty-five pixels, which is readable on a phone; the landscape
    # panel is wider and fits more.
    max_code_chars = 72 if long_form else 56
    max_code_lines = 24 if long_form else 12
    # The reading grade limit keeps child directed teaching material simple.
    # Technical material for a developer audience needs words like
    # "dictionary" and "iteration", so programming subjects get a wider band.
    if long_form:
        max_grade = 8.0
    elif spec.meta.subject == "coding":
        max_grade = 9.0
    else:
        max_grade = 6.0
    allowed_tokens={"bg_1","bg_2","bg_3","text_primary","text_secondary","text_muted","accent_1","accent_2","accent_3","accent_4","success","error","highlight","code_bg","code_text"}
    for token in [spec.thumbnail.background_token,*[scene.background.color_token for scene in spec.scenes]]:
        if token not in allowed_tokens: errors.append({"code":"E307","path":"theme","message":f"unknown theme token {token}"})
    for token,color in spec.theme.overrides.items():
        if token not in allowed_tokens: errors.append({"code":"E307","path":f"theme.overrides.{token}","message":"unknown theme token"})
    preset_colors={"bright_classroom":("#F7F8FC","#172033"),"dark_code":("#101522","#F3F5FA"),"chalkboard":("#173B32","#F5F1E8"),"paper_notes":("#FBF6E9","#252525"),"neon_tech":("#090B1A","#F5F7FF")}
    base_bg,base_text=preset_colors.get(spec.theme.preset,preset_colors["bright_classroom"])
    bg=spec.theme.overrides.get("bg_1",base_bg); text_color=spec.theme.overrides.get("text_primary",base_text)
    if _contrast(bg,text_color)<4.5:
        errors.append({"code":"E307","path":"theme.overrides","message":"text_primary/background contrast must be at least 4.5:1"})
    for aid, expected in [(spec.thumbnail.icon,"icon"),(spec.mascot.id if spec.mascot else None,"mascot"),(spec.audio.music.id if spec.audio.music else None,"music")]:
        if aid:
            actual=assets.get(aid)
            if actual is None: errors.append({"code":"E202","path":"assets","message":f"asset {aid} is not present in an ingested manifest"})
            elif actual!=expected: errors.append({"code":"E203","path":"assets","message":f"asset {aid} has kind {actual}, expected {expected}"})
    if len(scene_ids)!=len(set(scene_ids)): errors.append({"code":"E201","path":"scenes","message":"duplicate scene id"})
    all_beats=[b for s in spec.scenes for b in s.beats]; beat_ids=[b.id for b in all_beats]
    if len(beat_ids)!=len(set(beat_ids)): errors.append({"code":"E201","path":"scenes.beats","message":"duplicate beat id"})
    scene_position={sid:i for i,sid in enumerate(scene_ids)}
    for i,scene in enumerate(spec.scenes):
        p=f"scenes[{i}]"; template=TEMPLATES.get(scene.template)
        if template is None:
            errors.append({"code":"E206","path":f"{p}.template","message":f"unknown template {scene.template}"}); continue
        for field in template["required"]:
            if field not in scene.content: errors.append({"code":"E101","path":f"{p}.content.{field}","message":"required template content missing"})
        unknown_content=set(scene.content)-CONTENT_FIELDS.get(scene.template,set())
        for field in sorted(unknown_content): errors.append({"code":"E101","path":f"{p}.content.{field}","message":"unknown field for this template (extra fields are forbidden)"})
        for field,allowed in NESTED_FIELDS.get(scene.template,{}).items():
            value=scene.content.get(field)
            entries=value if isinstance(value,list) else ([value] if isinstance(value,dict) else [])
            required_nested=NESTED_REQUIRED_FIELDS.get(scene.template,{}).get(field,set())
            for j,entry in enumerate(entries):
                if isinstance(entry,dict):
                    for extra in sorted(set(entry)-allowed): errors.append({"code":"E101","path":f"{p}.content.{field}[{j}].{extra}","message":"unknown nested template field"})
                    for missing in sorted(required_nested-set(entry)): errors.append({"code":"E101","path":f"{p}.content.{field}[{j}].{missing}","message":"required nested template field missing"})
        text_limits={"title_card":{"title":60,"subtitle":90},"hook_question":{"question":90},"concept_intro":{"term":30,"meaning":90},"definition":{"term":30,"definition":140,"example":100},"analogy":{"relation":30},"callout_tip":{"text":140},"quiz_question":{"question":90,"explanation":140},"word_card":{"word":40,"example":140},"grammar_rule":{"rule":100},"word_family":{"relation":20},"dialogue":{"text":80},"code_walkthrough":{"filename":80,"title":60},"outro_cta":{"headline":80,"subline":100,"next_video_title":100}}
        for field,limit in text_limits.get(scene.template,{}).items():
            value=scene.content.get(field)
            if isinstance(value,str) and len(value)>limit: errors.append({"code":"E301","path":f"{p}.content.{field}","message":f"text exceeds {limit} characters"})
        asset_slots={"title_card":["icon"],"hook_question":["icon"],"concept_intro":["icon"],"definition":["icon"],"word_card":["image"],"callout_tip":["icon"]}
        for slot in asset_slots.get(scene.template,[]):
            value=scene.content.get(slot)
            if value is not None and (not isinstance(value,str) or not re.match(r"^(icon|illus|img|emoji|mascot|music|sfx):[a-z0-9_.-]+(/[a-z0-9_.-]+)?$",value)):
                errors.append({"code":"E101","path":f"{p}.content.{slot}","message":"asset slot must contain a valid asset ID"})
        if scene.template=="analogy":
            for side in ("left","right"):
                asset=scene.content.get(side,{}).get("asset") if isinstance(scene.content.get(side),dict) else None
                if asset is not None and (not isinstance(asset,str) or not re.match(r"^(icon|illus|img|emoji|mascot|music|sfx):[a-z0-9_.-]+(/[a-z0-9_.-]+)?$",asset)):
                    errors.append({"code":"E101","path":f"{p}.content.{side}.asset","message":"asset slot must contain a valid asset ID"})
        def inspect_assets(value, field_path):
            if isinstance(value, dict):
                for k,v in value.items(): inspect_assets(v,f"{field_path}.{k}")
            elif isinstance(value, list):
                for j,v in enumerate(value): inspect_assets(v,f"{field_path}[{j}]")
            elif isinstance(value,str) and re.match(r"^(icon|illus|img|emoji|mascot|music|sfx):",value):
                expected=value.split(":",1)[0]; actual=assets.get(value)
                if actual is None: errors.append({"code":"E202","path":field_path,"message":f"asset {value} is not present in an ingested manifest"})
                elif actual!=expected: errors.append({"code":"E203","path":field_path,"message":f"asset {value} has kind {actual}, expected {expected}"})
        inspect_assets(scene.content,f"{p}.content")
        errors.extend(_template_checks(scene,p,warnings))
        for field,(lo,hi) in LIMITS.items():
            value=scene.content.get(field)
            if isinstance(value,list) and not lo<=len(value)<=hi:
                errors.append({"code":"E302","path":f"{p}.content.{field}","message":f"must contain between {lo} and {hi} items"})
        if scene.template=="quiz_question":
            opts=scene.content.get("options",[]); correct=scene.content.get("correct_index")
            if isinstance(correct,int) and not 0<=correct<len(opts): errors.append({"code":"E207","path":f"{p}.content.correct_index","message":"correct_index must reference an existing option"})
        if scene.template=="code_walkthrough":
            code=scene.content.get("code",[])
            if isinstance(code,list) and len(code)>max_code_lines: errors.append({"code":"E302","path":f"{p}.content.code","message":f"code_walkthrough supports at most {max_code_lines} lines"})
            for n,line in enumerate(code if isinstance(code,list) else []):
                if len(str(line))>max_code_chars: errors.append({"code":"E303","path":f"{p}.content.code[{n}]","message":f"code line exceeds {max_code_chars} characters"})
        if scene.template=="code_trace":
            code=scene.content.get("code",[]); variables=scene.content.get("variables",[])
            if not 1<=len(code)<=10: errors.append({"code":"E302","path":f"{p}.content.code","message":"code_trace requires one to ten lines"})
            if not 1<=len(variables)<=5: errors.append({"code":"E302","path":f"{p}.content.variables","message":"code_trace requires one to five variables"})
            if scene.content.get("trace")!="auto" and not isinstance(scene.content.get("trace"),list): errors.append({"code":"E101","path":f"{p}.content.trace","message":"trace must be auto or an explicit list"})
            if scene.content.get("language") not in {"python",None}: warnings.append({"code":"W601","path":f"{p}.content.language","message":"automatic trace is supported only for Python"})
        if scene.template=="code_before_after":
            if not 1<=len(scene.content.get("before",[]))<=10: errors.append({"code":"E302","path":f"{p}.content.before","message":"before block requires one to ten lines"})
            if not 1<=len(scene.content.get("after",[]))<=10: errors.append({"code":"E302","path":f"{p}.content.after","message":"after block requires one to ten lines"})
        code_lines=[]
        if scene.template in {"code_walkthrough","code_trace"}: code_lines=scene.content.get("code",[])
        elif scene.template=="code_before_after": code_lines=scene.content.get("before",[])+scene.content.get("after",[])
        for line_no,line in enumerate(code_lines,1):
            if len(str(line))>max_code_chars: errors.append({"code":"E303","path":f"{p}.content.code[{line_no-1}]","message":f"code line exceeds {max_code_chars} characters"})
        if scene.template=="data_structure":
            if scene.content.get("kind") not in {"array","stack","queue","dict","linked_list","binary_tree",None}: errors.append({"code":"E102","path":f"{p}.content.kind","message":"unsupported data structure kind"})
            if len(scene.content.get("values",[]))>8: errors.append({"code":"E302","path":f"{p}.content.values","message":"data_structure supports at most eight values"})
        if scene.template=="terminal_demo" and not 1<=len(scene.content.get("commands",[]))<=5: errors.append({"code":"E302","path":f"{p}.content.commands","message":"terminal_demo requires one to five commands"})
        narration=scene.narration
        if "[pause=" in narration and re.search(r"\[pause=(?:0\.[1-9]\d*|1(?:\.\d+)?|2(?:\.0)?)\]",narration) is None:
            errors.append({"code":"E101","path":f"{p}.narration","message":"pause marker must be between 0.1 and 2.0 seconds"})
        speech_text=re.sub(r"\[pause=(?:0\.[1-9]\d*|1(?:\.\d+)?|2(?:\.0)?)\]","",narration)
        if re.search(r"\d",speech_text): errors.append({"code":"E406","path":f"{p}.narration","message":"digits must be spelled out for speech"})
        words=re.findall(r"\b[\w'-]+\b",speech_text)
        sentences=[x for x in re.split(r"(?<=[.!?])\s+",speech_text.strip()) if x]
        sentence_lengths=[len(re.findall(r"\b[\w'-]+\b",sentence)) for sentence in sentences]
        if words:
            estimate=len(words)/140*60
            if estimate>max_scene_seconds: errors.append({"code":"E504","path":f"{p}.narration","message":f"scene estimated duration exceeds {max_scene_seconds} seconds"})
            if sentence_lengths and max(sentence_lengths)>22: errors.append({"code":"E402","path":f"{p}.narration","message":"sentence exceeds twenty-two words"})
            if sentence_lengths and sum(sentence_lengths)/len(sentence_lengths)>14: warnings.append({"code":"W403","path":f"{p}.narration","message":"average sentence length exceeds fourteen words"})
            passive=len(re.findall(r"\b(?:am|is|are|was|were|be|been|being)\s+\w+(?:ed|en)\b",speech_text,re.I))/max(1,len(sentences))
            if passive>.25: warnings.append({"code":"W405","path":f"{p}.narration","message":"passive voice share may exceed twenty-five percent"})
            try:
                import textstat
                grade=float(textstat.flesch_kincaid_grade(speech_text))
                if grade>max_grade: errors.append({"code":"E401","path":f"{p}.narration","message":f"reading grade {grade:.1f} exceeds grade {max_grade:g}"})
            except ImportError: pass
        previous_beats=set()
        for beat in scene.beats:
            bp=f"{p}.beats.{beat.id}"
            if beat.cue not in template["cues"] and beat.cue not in UNIVERSAL_CUES:
                errors.append({"code":"E206","path":f"{bp}.cue","message":f"cue {beat.cue} is not defined for {scene.template}"})
            anchor=beat.at
            anchor_shapes={"word":{"word","occurrence"},"phrase":{"phrase","occurrence"},"time":{"time"},"after":{"after","offset"}}
            if isinstance(anchor,str):
                if anchor not in {"scene_start","scene_end"}: errors.append({"code":"E101","path":f"{bp}.at","message":"unsupported edge anchor"})
            else:
                if len(anchor)!=1 and not ("after" in anchor and set(anchor).issubset(anchor_shapes["after"])):
                    errors.append({"code":"E101","path":f"{bp}.at","message":"anchor must match exactly one supported anchor shape"})
                elif anchor:
                    shape=next(iter(anchor))
                    if shape not in anchor_shapes or not set(anchor).issubset(anchor_shapes.get(shape,set())):
                        errors.append({"code":"E101","path":f"{bp}.at","message":"unsupported anchor keys"})
                    if "occurrence" in anchor and int(anchor["occurrence"])<1: errors.append({"code":"E101","path":f"{bp}.at.occurrence","message":"occurrence must be at least one"})
                    if "time" in anchor and float(anchor["time"])<0: errors.append({"code":"E101","path":f"{bp}.at.time","message":"time must be non-negative"})
                    if "offset" in anchor and not 0<=float(anchor["offset"])<=10: errors.append({"code":"E101","path":f"{bp}.at.offset","message":"after offset must be between zero and ten seconds"})
            if beat.animation and beat.animation not in ANIMATIONS:
                errors.append({"code":"E102","path":f"{bp}.animation","message":f"unknown animation {beat.animation}"})
            required_args=CUE_REQUIRED_ARGS.get(beat.cue,"").split()
            if scene.template=="dialogue" and beat.cue=="highlight_word": required_args=["line","word"]
            missing_args=[key for key in required_args if key not in beat.args]
            if missing_args: errors.append({"code":"E207","path":f"{bp}.args","message":f"cue is missing required args: {', '.join(missing_args)}"})
            index_targets={"show_step":"steps","activate_step":"steps","complete_step":"steps","show_row":"rows","highlight_row":"rows","show_item":"items","highlight_item":"items","show_point":"points","tick_point":"points","show_branch":"branches","highlight_branch":"branches","say_line":"lines","do_jump":"jumps","show_interval":"intervals","show_statement":"statements","show_reason":"statements","highlight_number":"numbers","add_word":"words","color_pos":"words","cross_incorrect":"incorrect","show_incorrect":"incorrect","show_correct":"correct","tick_correct":"correct","draw_function":"functions","label_point":"points","type_command":"commands","show_output":"commands"}
            if beat.cue in index_targets and "index" in beat.args:
                target_list=scene.content.get(index_targets[beat.cue],[]); index_value=beat.args["index"]
                if not isinstance(index_value,int) or not isinstance(target_list,list) or not 0<=index_value<len(target_list):
                    errors.append({"code":"E207","path":f"{bp}.args.index","message":f"index must reference an item in {index_targets[beat.cue]}"})
            if beat.cue=="emphasize" and beat.args.get("style") not in {"highlight","pulse","underline","circle","shake","glow"}:
                errors.append({"code":"E207","path":f"{bp}.args.style","message":"unsupported emphasis style"})
            if beat.cue in {"mascot","mascot_react"} and beat.args.get("state") not in {"idle","talking","thinking","happy","sad","surprised","celebrate"}:
                errors.append({"code":"E207","path":f"{bp}.args.state","message":"unsupported mascot state"})
            if beat.cue=="show" or beat.cue=="hide":
                target=beat.args.get("target")
                if isinstance(target,str) and not _target_exists(scene.content,target):
                    errors.append({"code":"E207","path":f"{bp}.args.target","message":f"target {target!r} does not exist in scene content"})
            if beat.cue=="caption" and not isinstance(beat.args.get("on"),bool):
                errors.append({"code":"E207","path":f"{bp}.args.on","message":"caption on must be a boolean"})
            if beat.cue=="highlight_words":
                value=beat.args.get("words")
                if not isinstance(value,list) or not value or not all(isinstance(x,str) for x in value):
                    errors.append({"code":"E207","path":f"{bp}.args.words","message":"words must be a non-empty list of strings"})
            if isinstance(anchor,dict) and "word" in anchor:
                word=str(anchor["word"]).lower()
                occurrence=int(anchor.get("occurrence",1))
                found=[m.start() for m in re.finditer(rf"\b{re.escape(word)}\b",narration,re.I)]
                if len(found)<occurrence:
                    errors.append({"code":"E204","path":f"{bp}.at.word","message":f"anchor word {word!r} occurrence {occurrence} not found in narration"})
            if isinstance(anchor,dict) and "phrase" in anchor and str(anchor["phrase"]).lower() not in narration.lower():
                errors.append({"code":"E204","path":f"{bp}.at.phrase","message":f"anchor phrase {anchor['phrase']!r} not found in narration"})
            if isinstance(anchor,dict) and "after" in anchor and anchor["after"] not in previous_beats:
                errors.append({"code":"E204","path":f"{bp}.at.after","message":"after anchor must reference a previous beat in the same scene"})
            previous_beats.add(beat.id)
    # Timeline validation
    try:
        from engine.timeline.compiler import compile_timeline
        timeline=compile_timeline(raw)
        errors.extend(timeline.get("errors",[])); warnings.extend(timeline.get("warnings",[]))
    except Exception as exc:
        errors.append({"code":"E101","path":"scenes","message":f"timeline compilation failed: {exc}"})
    if strict and warnings:
        errors.extend({**w,"code":w["code"].replace("W","E",1)} for w in warnings); warnings=[]
    return {"ok":not errors,"errors":errors,"warnings":warnings,"scene_count":len(spec.scenes)}
