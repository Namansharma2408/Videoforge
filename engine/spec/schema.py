from __future__ import annotations
from copy import deepcopy
from .models import VideoSpec
from .catalog import TEMPLATES, CONTENT_FIELDS, NESTED_FIELDS, NESTED_REQUIRED_FIELDS

ASSET_PATTERN=r"^(icon|illus|img|emoji|mascot|music|sfx):[a-z0-9_.-]+(/[a-z0-9_.-]+)?$"
ASSET_FIELDS={"icon","image","avatar","asset"}
STRING_FIELDS={"title","subtitle","question","term","meaning","definition","example","relation","kind","text","headline","subline","next_video_title","word","pronunciation","part_of_speech","rule","root","label","name","reason","story","answer","language","filename","prompt","input","output","output_layout","expr","color_token","formula","shape","left_title","right_title","title_before","title_after","initial","id","from","to","pos"}
INTEGER_FIELDS={"correct_index","speaker","numerator","denominator"}
NUMBER_FIELDS={"min","max","step","value","from","to","x","y","time","offset"}
BOOLEAN_FIELDS={"show_pos_colors","verify","console","show_grid","show_angles","closed_left","closed_right"}
ARRAY_OBJECT_FIELDS={"steps","items","options","rows","branches","statements","speakers","lines","points","jumps","intervals","functions","numbers","nodes","edges","commands","variables"}
REQUIRED_NESTED=NESTED_REQUIRED_FIELDS


def _scalar_schema(name: str, template: str):
    if name in ASSET_FIELDS: return {"type":"string","pattern":ASSET_PATTERN}
    if template=="code_walkthrough" and name=="output": return {"type":"array","items":{"type":"string"}}
    if template=="number_line" and name in {"from","to","value"}: return {"type":"number"}
    if template=="number_line" and name=="value": return {"type":"number"}
    if template=="flowchart" and name in {"from","to","id"}: return {"type":"string"}
    if template=="flowchart" and name=="shape": return {"type":"string","enum":["start","process","decision","end"]}
    if template=="sentence_builder" and name=="pos": return {"type":"string","enum":["noun","verb","adjective","adverb","pronoun","preposition","conjunction","article"]}
    if template=="dialogue" and name=="speaker": return {"type":"integer","enum":[0,1]}
    if template=="fraction_visual" and name=="model": return {"type":"string","enum":["bar","circle","grid"]}
    if template=="callout_tip" and name=="kind": return {"type":"string","enum":["tip","warning","remember","fun_fact"]}
    if template=="data_structure" and name=="kind": return {"type":"string","enum":["array","stack","queue","dict","linked_list","binary_tree"]}
    if template=="algorithm_sort_search" and name=="algorithm": return {"type":"string","enum":["bubble_sort","selection_sort","insertion_sort","linear_search","binary_search"]}
    if template in {"code_walkthrough","code_before_after","code_trace"} and name=="language": return {"type":"string","enum":["python","notebook","javascript","java","c","cpp","html","css","sql","bash"]}
    if name in STRING_FIELDS: return {"type":"string"}
    if name in INTEGER_FIELDS: return {"type":"integer"}
    if name in NUMBER_FIELDS: return {"type":"number"}
    if name in BOOLEAN_FIELDS: return {"type":"boolean"}
    if name in {"code","before","after","headers","correct","incorrect","equation","parts","tags","ids"}:
        return {"type":"array","items":{"type":"string"}}
    if name=="rows" and template=="table_pattern": return {"type":"array","items":{"type":"array","items":{"type":"string"}}}
    if name=="values" and template=="data_structure": return {"oneOf":[{"type":"array","maxItems":8},{"type":"object"}]}
    if name=="values" and template=="algorithm_sort_search": return {"type":"array","items":{"type":"integer"},"minItems":4,"maxItems":10}
    if name=="words" and template=="sentence_builder": return {"type":"array","items":_nested_schema(template,"words"),"minItems":3,"maxItems":9}
    if name in {"notes"}: return {"type":"object","additionalProperties":{"type":"string"}}
    if name in {"dims","x_range","y_range"}: return {"type":"array","items":{"type":"number"}}
    if name in {"trace"}: return {"oneOf":[{"type":"string","const":"auto"},{"type":"array","items":{"type":"object"}}]}
    if name in {"values"}: return {"oneOf":[{"type":"array"},{"type":"object"}]}
    return {}

def _nested_schema(template: str, field: str):
    allowed=NESTED_FIELDS.get(template,{}).get(field)
    if not allowed: return _scalar_schema(field,template)
    required=REQUIRED_NESTED.get(template,{}).get(field,set())
    props={key:_scalar_schema(key,template) for key in sorted(allowed)}
    obj={"type":"object","properties":props,"required":sorted(required),"additionalProperties":False}
    if template=="analogy" or (template=="fraction_visual" and field=="compare"): return obj
    return {"type":"array","items":obj}

def build_video_spec_schema() -> dict:
    schema=deepcopy(VideoSpec.model_json_schema())
    scene=schema["$defs"]["Scene"]
    scene["properties"]["template"]={"type":"string","enum":sorted(TEMPLATES)}
    scene["properties"]["content"]={"type":"object"}
    branches=[]
    for name,info in sorted(TEMPLATES.items()):
        props={field:_nested_schema(name,field) for field in sorted(CONTENT_FIELDS[name])}
        content={"type":"object","properties":props,"required":sorted(info["required"]),"additionalProperties":False}
        if info.get("any_of"): content["anyOf"]=[{"required":[k]} for k in info["any_of"]]
        branches.append({"type":"object","properties":{"template":{"const":name},"content":content},"required":["template","content"]})
    scene["allOf"]=[{"oneOf":branches}]
    schema["$defs"]["Scene"]=scene
    return schema
