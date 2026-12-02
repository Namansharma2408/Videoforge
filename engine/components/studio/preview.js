function activeScene() {
    return state.solo || state.scene;
}

function postJSON(path, payload) {
    return api(path, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
    });
}

async function loadComponents() {
    const request = ++state.libraryRequest;
    state.libraryAbort?.abort();
    const controller = state.libraryAbort = new AbortController();
    const query = new URLSearchParams();
    for (const [id, key] of [['search', 'q'], ['category', 'category'], ['engine', 'engine']]) {
        if ($('#' + id).value) query.set(key, $('#' + id).value);
    }
    try {
        const response = await api('/api/components?' + query, {signal: controller.signal});
        const {components} = await response.json();
        if (request !== state.libraryRequest) return;
        state.components = components;
        if (!query.size) {
            addOptions($('#category'), [...new Set(components.map(item => item.category))].sort());
            addOptions($('#engine'), [...new Set(components.flatMap(item => Object.keys(item.implementations)))].sort());
        }
        for (const component of components) state.details[component.id] = component;
        drawComponents();
    } catch (error) {
        if (request === state.libraryRequest) status(error.message, true);
    }
}

function maturity(component) {
    return Object.values(component.implementations).some(i => i.template === 'inventory_recipe')
        ? 'prototype' : 'dedicated';
}

function drawComponents() {
    const filter = $('#maturity').value;
    const entries = state.components.filter(component => !filter || maturity(component) === filter);
    $('#result-count').textContent = entries.length + ' results';
    const cards = entries.map(component => {
        const button = document.createElement('button');
        button.className = 'component' + (state.chosen?.id === component.id ? ' active' : '');
        const title = document.createElement('strong');
        title.textContent = component.name;
        const caption = document.createElement('small');
        caption.textContent = component.subcategory.replaceAll('_', ' ') + ' · ' + maturity(component);
        button.append(title, caption);
        button.onclick = () => choose(component.id);
        return button;
    });
    $('#components').replaceChildren(...cards);
}

async function choose(id) {
    const request = ++state.selectionRequest;
    try {
        const response = await api('/api/components/' + encodeURIComponent(id));
        const {component} = await response.json();
        if (request !== state.selectionRequest) return;
        state.chosen = component;
        state.details[id] = component;
        const engine = Object.keys(component.implementations)[0];
        state.solo = {
            id: 'component-preview', width: 960, height: 540, fps: 24,
            duration: ['manim', 'html'].includes(engine) ? 7 : 4,
            seed: 42, background: '#10131a',
            components: [{id: 'sample', component: id, engine, params: {}}]
        };
        $('#scrub').value = 1;
        $('#back-scene').hidden = false;
        $('#add').disabled = false;
        drawComponents();
        renderInspector();
        refreshMeta();
        refreshPreview();
    } catch (error) {
        if (request === state.selectionRequest) status(error.message, true);
    }
}

function field(label, input) {
    const wrapper = document.createElement('label');
    wrapper.className = 'field';
    wrapper.style.display = 'block';
    const caption = document.createElement('span');
    caption.className = 'subtle';
    caption.textContent = label;
    wrapper.append(caption, document.createElement('br'), input);
    return wrapper;
}

function parameterInput(rule, value) {
    if (rule.enum) {
        const select = document.createElement('select');
        rule.enum.forEach((option, index) => select.add(new Option(String(option), index)));
        select.value = rule.enum.findIndex(option => option === value);
        return [select, () => select.value === '' ? undefined : rule.enum[Number(select.value)]];
    }
    if (['array', 'object'].includes(rule.type) || !rule.type) {
        const area = document.createElement('textarea');
        area.className = 'compact';
        area.value = value === undefined ? '' : JSON.stringify(value, null, 2);
        return [area, () => area.value.trim() ? JSON.parse(area.value) : undefined];
    }
    const input = document.createElement('input');
    const numeric = ['number', 'integer'].includes(rule.type);
    input.type = numeric ? 'number' : rule.type === 'boolean' ? 'checkbox' : rule.format === 'color' ? 'color' : 'text';
    input.value = value ?? '';
    if (input.type === 'checkbox') {
        input.checked = Boolean(value);
        return [input, () => input.checked];
    }
    if (numeric) {
        input.step = rule.type === 'integer' ? '1' : 'any';
        if (rule.minimum !== undefined) input.min = rule.minimum;
        if (rule.maximum !== undefined) input.max = rule.maximum;
        return [input, () => input.value === '' ? undefined : input.valueAsNumber];
    }
    if (rule.maxLength !== undefined) input.maxLength = rule.maxLength;
    return [input, () => input.value];
}

function renderInspector() {
    const component = state.chosen, layer = state.solo.components[0], inspector = $('#inspector');
    $('#inspector-title').textContent = component.name;
    $('#inspector-sub').textContent = component.id + ' · ' + maturity(component);
    inspector.replaceChildren();
    const description = document.createElement('p');
    description.className = 'meta';
    description.textContent = component.description;
    inspector.append(description);
    const engine = document.createElement('select');
    engine.id = 'engine-pick';
    Object.keys(component.implementations).forEach(name => engine.add(new Option(name, name)));
    engine.value = layer.engine;
    engine.onchange = () => {
        layer.engine = engine.value;
        renderInspector();
        refreshPreview();
    };
    inspector.append(field('Renderer', engine));
    const background = document.createElement('input');
    background.type = 'color';
    background.value = state.solo.background;
    background.onchange = () => {
        state.solo.background = background.value;
        refreshPreview();
    };
    inspector.append(field('Preview background', background));
    const error = document.createElement('p');
    error.className = 'error';
    error.setAttribute('role', 'alert');
    const inputs = [];
    const defaults = {...component.implementations[layer.engine].defaults, ...component.defaults};
    for (const [key, rule] of Object.entries(component.parameters.properties)) {
        if (rule.enum?.length === 1) continue;
        const [input, read] = parameterInput(rule, layer.params[key] ?? defaults[key]);
        inputs.push({input, read, key});
        inspector.append(field(rule.title || key.replaceAll('_', ' '), input));
        input.onchange = () => refreshPreview();
    }
    state.readParameters = () => {
        const params = {};
        for (const {input, read, key} of inputs) {
            try {
                if (!input.checkValidity()) throw Error(input.validationMessage);
                const value = read();
                if (value !== undefined && JSON.stringify(value) !== JSON.stringify(defaults[key])) params[key] = value;
            } catch (problem) {
                error.textContent = key + ': ' + problem.message;
                return false;
            }
        }
        error.textContent = '';
        layer.params = params;
        return true;
    };
    const reset = document.createElement('button');
    reset.textContent = 'Reset parameters';
    reset.onclick = () => {
        layer.params = {};
        renderInspector();
        refreshPreview();
    };
    const limits = document.createElement('p');
    limits.className = 'meta';
    limits.textContent = component.limitations.join('\n');
    inspector.append(reset, error, limits);
    if (component.preview) {
        const gallery = document.createElement('a');
        gallery.href = component.preview;
        gallery.target = '_blank';
        gallery.rel = 'noopener';
        gallery.textContent = 'Open saved default preview';
        inspector.append(gallery);
    }
}

function leaveSolo() {
    ++state.selectionRequest;
    state.solo = null;
    state.chosen = null;
    state.selected = null;
    $('#back-scene').hidden = true;
    $('#add').disabled = true;
    drawComponents();
    renderSceneSettings();
    refreshMeta();
    refreshPreview();
}

async function addComponent() {
    if (!state.solo || !state.readParameters()) return;
    const scene = state.scene, solo = state.solo;
    $('#add').disabled = true;
    const layer = {...solo.components[0]};
    let n = scene.components.length + 1;
    while (scene.components.some(item => item.id === 'component_' + n)) n++;
    layer.id = 'component_' + n;
    layer.z = Math.max(0, ...scene.components.map(item => item.z || 0)) + 1;
    try {
        await postJSON('/api/export', {...scene, components: [...scene.components, layer]});
    } catch (error) {
        if (state.solo === solo) $('#add').disabled = false;
        return status(error.message, true);
    }
    if (state.solo !== solo || state.scene !== scene) return;
    scene.components.push(layer);
    leaveSolo();
    state.selected = layer.id;
    renderSceneInspector(layer);
}

function showPreview(mode, note = '') {
    const frame = $('#preview-frame');
    frame.hidden = mode !== 'live';
    if (frame.hidden && frame.hasAttribute('srcdoc')) {
        frame.onload = null;
        frame.removeAttribute('srcdoc');
    }
    $('#rendered-preview').hidden = mode !== 'video';
    if (mode !== 'video') $('#rendered-preview').pause();
    $('#preview-audio').hidden = mode !== 'audio';
    if (mode !== 'audio') $('#preview-audio').pause();
    $('#preview-still').hidden = mode !== 'still';
    $('#preview-note').hidden = mode !== 'note';
    $('#preview-note').textContent = note;
    $('#play').disabled = mode !== 'live';
    $('#scrub').disabled = mode !== 'live' && $('#still').hidden;
}

async function refreshPreview() {
    const request = ++state.previewRequest;
    if (state.solo && !state.readParameters()) return;
    const layer = state.solo?.components[0];
    const blender = ['blender', 'blender_assets'].includes(layer?.engine);
    $('#still').hidden = !blender;
    if (blender) {
        if (state.chosen.preview && !Object.keys(layer.params).length) {
            const video = $('#rendered-preview');
            if (video.getAttribute('src') !== state.chosen.preview) video.src = state.chosen.preview;
            showPreview('video');
            status('Saved default preview. Use Render frame to check the current timestamp.');
        } else {
            showPreview('note', 'Choose a time and click Render frame to check the Blender settings.');
            status('Blender frame preview');
        }
        return;
    }
    try {
        if (layer?.engine === 'audio') {
            const response = await postJSON('/api/audition', activeScene());
            const audio = await response.blob();
            if (request !== state.previewRequest) return;
            setPreviewBlob($('#preview-audio'), audio);
            showPreview('audio');
            status('Audio preview');
            return;
        }
        const res = await postJSON('/api/preview', activeScene());
        const html = await res.text();
        if (request !== state.previewRequest) return;
        const frame = $('#preview-frame');
        frame.onload = () => frame.contentWindow.postMessage({type:'studio-seek', time:Number($('#scrub').value)}, '*');
        frame.srcdoc = html;
        showPreview('live');
        const silent = !state.solo && (state.scene.score || state.scene.narration ||
            state.scene.components.some(item => item.engine === 'audio' || item.component.startsWith('audio.')));
        const message = layer?.engine === 'manim' ? 'Live matrix preview. Manim timing and appearance differ.' :
            silent ? 'Live visual preview. Render video to hear the composition.' : 'Live preview';
        status(message);
    } catch (error) {
        if (request !== state.previewRequest) return;
        showPreview('note', error.message);
        status(error.message, true);
    }
}

async function startRender() {
    if (state.solo && !state.readParameters()) return;
    const request = ++state.previewRequest;
    try {
        showPreview('note', 'Rendering preview…');
        const response = await postJSON('/api/render', activeScene());
        const {id} = await response.json();
        while (request === state.previewRequest) {
            const response = await api('/api/jobs/' + id);
            const job = await response.json();
            if (request !== state.previewRequest) return;
            if (job.status === 'error') throw Error(job.error || 'Render failed');
            if (job.status === 'done') {
                $('#rendered-preview').src = job.url;
                showPreview('video');
                status('Render ready');
                return;
            }
            status(job.status === 'queued' ? 'Queued' : 'Rendering…');
            await new Promise(resolve => setTimeout(resolve, 700));
        }
    } catch (error) {
        if (request !== state.previewRequest) return;
        showPreview('note', 'Adjust the settings or try the render again.');
        status(error.message, true);
    }
}

function setPreviewBlob(element, blob) {
    if (element.src.startsWith('blob:')) URL.revokeObjectURL(element.src);
    element.src = URL.createObjectURL(blob);
}

async function renderStill() {
    if (!state.solo || !state.readParameters()) return;
    const request = ++state.previewRequest, button = $('#still');
    button.disabled = true;
    try {
        showPreview('note', 'Rendering one Blender frame…');
        const response = await postJSON('/api/still', {
            scene: activeScene(), time: Number($('#scrub').value)
        });
        const image = await response.blob();
        if (request !== state.previewRequest) return;
        setPreviewBlob($('#preview-still'), image);
        showPreview('still');
        status('Blender frame ready');
    } catch (error) {
        if (request === state.previewRequest) status(error.message, true);
    } finally {
        button.disabled = false;
    }
}
