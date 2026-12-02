TEMPLATES = {
 "title_card": {"required": ["title"], "cues": ["show_title","show_subtitle","show_icon","pulse_icon"]},
 "hook_question": {"required": ["question"], "cues": ["show_question","show_icon","shake_question"]},
 "concept_intro": {"required": ["term","meaning","icon"], "cues": ["show_term","show_icon","show_meaning","underline_term"]},
 "definition": {"required": ["term","definition"], "cues": ["show_term","show_definition","show_example","highlight_words"]},
 "analogy": {"required": ["left","right"], "cues": ["show_left","show_right","draw_arrow","highlight_pair"]},
 "step_by_step": {"required": ["steps"], "cues": ["show_step","activate_step","complete_step"]},
 "compare_two": {"required": ["left_title","right_title","rows"], "cues": ["show_headers","show_row","highlight_row","mark_winner"]},
 "list_reveal": {"required": ["items"], "cues": ["show_item","highlight_item"]},
 "callout_tip": {"required": ["kind","text"], "cues": ["show_callout","mascot_react"]},
 "quiz_question": {"required": ["question","options","correct_index","explanation"], "cues": ["show_question","show_options","start_countdown","reveal_answer","show_explanation"]},
 "recap": {"required": ["points"], "cues": ["show_point","tick_point"]},
 "outro_cta": {"required": ["headline"], "cues": ["show_headline","show_cta","show_next"]},
 "word_card": {"required": ["word","image","example"], "cues": ["show_word","show_pronunciation","show_image","show_example","highlight_word"]},
 "sentence_builder": {"required": ["words"], "cues": ["add_word","color_pos","show_full_sentence"]},
 "grammar_rule": {"required": ["rule","correct","incorrect"], "cues": ["show_rule","show_incorrect","cross_incorrect","show_correct","tick_correct"]},
 "word_family": {"required": ["root","branches"], "cues": ["show_root","show_branch","highlight_branch"]},
 "dialogue": {"required": ["speakers","lines"], "cues": ["say_line","highlight_word"]},
 "equation_steps": {"required": ["steps"], "cues": ["show_step","transform_to","highlight_part","circle_part"]},
 "number_line": {"required": ["min","max","step"], "cues": ["show_line","show_point","do_jump","show_interval"]},
 "fraction_visual": {"required": ["model","numerator","denominator"], "cues": ["show_whole","shade","show_label","show_compare"]},
 "graph_plot": {"required": ["x_range","y_range","functions"], "cues": ["show_axes","draw_function","move_point","label_point"]},
 "shape_geometry": {"required": ["shape","dims"], "cues": ["draw_shape","label_side","show_angle","show_formula","fill_area"]},
 "table_pattern": {"required": ["headers","rows"], "cues": ["show_table","show_row","highlight_row","highlight_col","highlight_cell"]},
 "proof_flow": {"required": ["statements"], "cues": ["show_statement","show_reason","conclude"]},
 "word_problem": {"required": ["story","numbers","equation","answer"], "cues": ["show_story","highlight_number","show_equation","show_answer"]},
 "code_walkthrough": {"required": ["language","code"], "cues": ["show_code","type_line","highlight_lines","show_note","clear_highlight"]},
 "code_trace": {"required": ["language","code","variables","trace"], "cues": ["run_step","show_console","show_variables"]},
 "code_before_after": {"required": ["language","before","after"], "cues": ["show_before","show_after","mark_bug","mark_fix"]},
 "data_structure": {"required": ["kind","values"], "cues": ["show_structure","push","pop","enqueue","dequeue","insert","swap","highlight","traverse"]},
 "flowchart": {"required": ["nodes","edges"], "cues": ["show_node","show_edge","activate_node","follow_path"]},
 "terminal_demo": {"required": ["commands"], "cues": ["type_command","show_output","clear"]},
 "algorithm_sort_search": {"required": ["algorithm","values"], "cues": ["play_steps","set_pointer","mark_sorted","found"]},
 "scene3d": {"required": ["assets"], "cues": ["show_asset","spin_asset"]},
}
UNIVERSAL_CUES = {"show","hide","emphasize","mascot","caption"}

# Allowed content keys for strict template-specific payload validation.
CONTENT_FIELDS = {
 "title_card":{"title","subtitle","icon"}, "hook_question":{"question","icon"},
 "concept_intro":{"term","meaning","icon"}, "definition":{"term","definition","example","icon"},
 "analogy":{"left","right","relation"}, "step_by_step":{"steps"},
 "compare_two":{"left_title","right_title","rows","left_icon","right_icon"},
 "list_reveal":{"title","items"}, "callout_tip":{"kind","text","icon"},
 "quiz_question":{"question","options","correct_index","explanation","countdown_seconds"},
 "recap":{"title","points"}, "outro_cta":{"headline","subline","next_video_title"},
 "word_card":{"word","pronunciation","part_of_speech","image","example"},
 "sentence_builder":{"words","show_pos_colors"},
 "grammar_rule":{"rule","correct","incorrect"}, "word_family":{"root","branches"},
 "dialogue":{"speakers","lines"}, "equation_steps":{"steps","verify"},
 "number_line":{"min","max","step","points","jumps","intervals"},
 "fraction_visual":{"model","numerator","denominator","compare"},
 "graph_plot":{"x_range","y_range","functions","points","show_grid"},
 "shape_geometry":{"shape","dims","labels","show_angles","formula"},
 "table_pattern":{"headers","rows"}, "proof_flow":{"statements"},
 "word_problem":{"story","numbers","equation","answer"},
 "code_walkthrough":{"language","code","notes","filename","output","title","output_layout"},
 "code_trace":{"language","code","variables","trace","console"},
 "code_before_after":{"language","before","after","changed_before","changed_after","title_before","title_after"},
 "data_structure":{"kind","values"}, "flowchart":{"nodes","edges"},
 "terminal_demo": {"prompt","commands"}, "algorithm_sort_search":{"algorithm","values","target"},
 "scene3d":{"assets","camera","lighting","environment","motion","engine","samples","view_transform","label"}
}
NESTED_FIELDS = {
 "analogy":{"left":{"label","asset"},"right":{"label","asset"}},
 "step_by_step":{"steps":{"title","detail","icon"}},
 "compare_two":{"rows":{"left","right"}}, "list_reveal":{"items":{"text","icon"}},
 "quiz_question":{"options":{"text","icon"}}, "recap":{"points":{"text","icon"}},
 "word_family":{"branches":{"word","relation"}}, "sentence_builder":{"words":{"text","pos"}},
 "dialogue":{"speakers":{"name","avatar"},"lines":{"speaker","text"}},
 "equation_steps":{"steps":{"parts","note"}},
 "number_line":{"points":{"value","label"},"jumps":{"from","to","label"},"intervals":{"from","to","closed_left","closed_right"}},
 "fraction_visual":{"compare":{"numerator","denominator"}},
 "graph_plot":{"functions":{"expr","label","color_token"},"points":{"x","y","label"}},
 "proof_flow":{"statements":{"text","reason"}},
 "word_problem":{"numbers":{"text","label"}},
 "code_trace":{"variables":{"name","initial"}},
 "flowchart":{"nodes":{"id","text","shape"},"edges":{"from","to","label"}},
 "terminal_demo":{"commands":{"input","output"}},
 "scene3d":{"assets":{"ref","name","position","rotation","scale","fit_size"},
            "camera":{"shot","distance","height","orbit_degrees","target_z","fill"},
            "lighting":{"preset","key_color","rim_color","fill_color","energy"},
            "environment":{"color","color_token","ground","ground_color","fog"},
            "motion":{"turntable_degrees","intro","intro_seconds"},
            "label":{"text","position","color","size"}}
}

NESTED_REQUIRED_FIELDS = {
 "analogy":{"left":{"label","asset"},"right":{"label","asset"}},
 "step_by_step":{"steps":{"title"}}, "compare_two":{"rows":{"left","right"}},
 "list_reveal":{"items":{"text"}}, "quiz_question":{"options":{"text"}},
 "recap":{"points":{"text"}}, "word_family":{"branches":{"word"}},
 "sentence_builder":{"words":{"text"}},
 "dialogue":{"speakers":{"name","avatar"},"lines":{"speaker","text"}},
 "equation_steps":{"steps":{"parts"}},
 "number_line":{"points":{"value"},"jumps":{"from","to"},"intervals":{"from","to"}},
 "fraction_visual":{"compare":{"numerator","denominator"}},
 "graph_plot":{"functions":{"expr"},"points":{"x","y"}},
 "proof_flow":{"statements":{"text","reason"}}, "word_problem":{"numbers":{"text","label"}},
 "code_trace":{"variables":{"name"}}, "flowchart":{"nodes":{"id","text"},"edges":{"from","to"}},
 "terminal_demo":{"commands":{"input"}},
 "scene3d":{"assets":{"ref"},"label":{"text"}}
}


# Native 3D templates (engine.viz3d) register themselves here. Their content
# is deliberately forgiving (aliases, loose shapes), so there are no nested
# field schemas and "required" means "at least one of these keys".
def _register_viz3d():
    from engine.viz3d.templates import TEMPLATES_3D
    for name, entry in TEMPLATES_3D.items():
        TEMPLATES[name] = {"required": [], "any_of": list(entry["any_of"]), "cues": list(entry["cues"])}
        CONTENT_FIELDS[name] = set(entry["fields"])


_register_viz3d()
