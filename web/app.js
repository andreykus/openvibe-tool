import {controls, actionName, clone, newAction, setBinding, addProfile, keyGroups, actionLabel, resolveBinding, ensureLibrary, libraryUsage, saveLibraryItem, validShortcut,validateActionDraft,activeVoiceBinding,rotationModes,setRotationMode,rotationModeFor} from "/model.mjs";
import {node,button,option,actionFields,macroEditor,recordShortcut,stopRecorders} from "/editors.mjs";
import {sceneOverview} from "/scenes.mjs";
import {followEditor} from "/follow.mjs";
import {setupLanguage, t, ready as i18nReady} from "/i18n.mjs";

const $ = id => document.getElementById(id);
let presetCatalog = {}, lightEditing = false;
let config, token, state, capabilities, profile, layer = 0, selected = "top";
let dirty = false, rawSignal = null, previewTimer, refreshTimer, noticeTimer;
let dictaphoneState = null, recordings = [], dictaphoneClock = null, dictaphoneStartedAt = 0, recordingQuery = "";
let callrecState = null, calls = [], callrecClock = null, callrecStartedAt = 0, callDeviceData = null;
let gesture="single", category="common", search="", libraryDraft=null, libraryCategory="", macroDraftEditor=null;
const gestureNames={single:"ui.gesture_single",double:"ui.gesture_double",hold:"ui.gesture_hold"};
const categoryIds=["common","chars","function","numpad","combo","terminal","layer","app","macro","media","other"];
const categories=categoryIds;
const ACTION_TYPE_ORDER=["none","inherit","shortcut","text","application","website","shell","exec","volume","scroll","macro","layer","profile","momentary_layer","voice","dictaphone","callrec"];
let currentPage="workspace";
function applyAccent(accent) {
  const value = accent || "amber";
  document.documentElement.dataset.accent = value;
  const select = $("accent");
  if (select && select.value !== value) select.value = value;
}

function applyTheme(theme) {
  const value = theme === "system"
    ? (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark")
    : theme;
  document.documentElement.dataset.theme = value;
  const select = $("theme");
  if (select && select.value !== theme) select.value = theme;
}

function showPage(page) {
  stopRecorders();currentPage=page;
  document.querySelectorAll(".page").forEach(section=>section.hidden=section.id!==page);
  document.querySelectorAll("[data-page]").forEach(item=>item.classList.toggle("current",item.dataset.page===page));
  if(page!=="workspace")ensurePageSave();
  if(page==="dictaphone")guarded(refreshDictaphone)();
  else if(page==="calls")guarded(refreshCallsPage)();
  else if(config)homeScenes.update();
  window.scrollTo(0,0);
}
function ensurePageSave() {
  for(const page of ["voice","settings"])if(!$(page).querySelector(".page-save")){
    const bar=node("div","save-bar page-save");bar.append(node("span","muted",t("ui.changes_stay_in_the_draft_until_saved")),button(t("ui.save_to_this_computer"),guarded(save),"primary"));$(page).append(bar);
  }
}
for(const item of document.querySelectorAll("[data-page]"))item.onclick=()=>showPage(item.dataset.page);
document.querySelector(".brand").onclick=event=>{event.preventDefault();showPage("workspace");};
const eventLines = [];
const rotationCounts = {cw:0, ccw:0}, pulseTimers = new Map();
function inputFeedback(data) {
  if (!(data.control in controls)) return;
  const buttons = document.querySelectorAll(`[data-control="${data.control}"]`);
  if (data.pulse && data.pressed) {
    clearTimeout(pulseTimers.get(data.control));
    if (data.control === "cw" || data.control === "ccw") {
      const other = data.control === "cw" ? "ccw" : "cw";
      clearTimeout(pulseTimers.get(other));
      document.querySelectorAll(`[data-control="${other}"]`).forEach(button => button.classList.remove("active"));
      rotationCounts[data.control]++;
      $(data.control+"-count").textContent=String(rotationCounts[data.control]);
    }
    pulseTimers.set(data.control,setTimeout(()=>buttons.forEach(button=>button.classList.remove("active")),250));
  }
  buttons.forEach(button=>button.classList.toggle("active",data.pressed));
  document.querySelectorAll(`[data-block="${data.control}"]`).forEach(block=>block.classList.toggle("active",data.pressed));
  if (data.pressed) $("last-input").textContent=t("ui.last_input_control",{control:t(controls[data.control])});
}
$("reset-input").onclick=()=>{
  rotationCounts.cw=rotationCounts.ccw=0;
  $("cw-count").textContent=$("ccw-count").textContent="0";
};
function notice(message) {
  clearTimeout(noticeTimer);$("notice").textContent=message;$("notice").hidden=!message;
  if(message)noticeTimer=setTimeout(()=>$("notice").hidden=true,8000);
}
function changed() {
  dirty = true;
  $("dirty").textContent = t("ui.unsaved_changes");
  $("config-json").value = JSON.stringify(config,null,2);
  // Бэкенд меняется в этой же форме: статус «Активна» и плашка сверху
  // должны переехать на выбранную модель сразу, а не после перезагрузки.
  if (voiceModelStatus) renderVoiceModels();
}
async function api(path, body, method = "POST") {
  const response = await fetch(path, body === undefined ? {} : {
    method, headers:{"Content-Type":"application/json","X-VibeTool-Token":token},body:JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
function guarded(fn) { return async (...args) => { try { await fn(...args); } catch(e) { notice(e.message); } }; }
function renderProfiles() {
  $("profile").replaceChildren();
  for (const [id,p] of Object.entries(config.profiles)) option($("profile"),id,p.name);
  $("profile").value=profile;$("profile-name").value=config.profiles[profile].name;
  $("layer").replaceChildren();$("layer-tabs").replaceChildren();
  config.profiles[profile].layers.forEach((l,i)=>{
    option($("layer"),String(i),`${i} · ${l.name}`);
    const tab=button(String(i),()=>{layer=i;renderProfiles();renderBindings();},i===layer?"current":"");
    tab.setAttribute("aria-label","Layer "+i);tab.setAttribute("aria-pressed",String(i===layer));$("layer-tabs").append(tab);
  });
  $("layer").value=String(layer);$("layer-name").textContent=config.profiles[profile].layers[layer].name;
  renderActivation();
  followUI.render();
  homeScenes.render();
}
function renderPresets() {
  $("preset-cards").replaceChildren();
  for(const [id,preset] of Object.entries(presetCatalog)) {
    const card=node("article","preset-card"), added=Boolean(config.profiles[id]);
    card.append(node("span","preset-symbol",id==="codex-cli"?">_":id==="claude-code"?"✳":id==="opencode"?"⌨":id.endsWith("default")?"◉":id.endsWith("dispatch")?"↗":"▤"),node("h3","",preset.profile.name),node("p","",preset.description));
    card.append(button(added?t("ui.edit_profile"):t("ui.add_profile"),guarded(()=>{
      if(!config.profiles[id]) {
        if(Object.keys(config.profiles).length>=32)throw new Error(t("err.ui.profiles_limit"));
        const next=clone(preset.profile);
        if($("preset-voice").checked)next.layers[0].bindings.top=activeVoiceBinding(config);
        config.profiles[id]=next;changed();
      }
      profile=id;layer=0;renderProfiles();renderBindings();renderPresets();showPage("workspace");
    }),added?"subtle":""));
    $("preset-cards").append(card);
  }
}
const followUI=followEditor({getConfig:()=>config,getProfile:()=>profile,changed,api,guarded,installCli:()=>{
  if(Object.keys(config.profiles).length+["codex-cli","claude-code","opencode","opencode-desktop"].filter(id=>!config.profiles[id]).length>32)throw new Error(t("err.ui.profiles_limit"));
  if(config.auto_follow.rules.length+["vibetool-codex","vibetool-claude","vibetool-opencode"].filter(role=>!config.auto_follow.rules.some(rule=>rule.role===role)).length>64)throw new Error(t("err.ui.rules_limit"));
  for(const [id,name,role] of [["codex-cli",t("preset.codex.name"),"vibetool-codex"],["claude-code",t("preset.claude.name"),"vibetool-claude"],["opencode","OpenCode","vibetool-opencode"]]) {
    if(!config.profiles[id]){
      if(Object.keys(config.profiles).length>=32)throw new Error(t("err.ui.profiles_limit"));
      config.profiles[id]=clone(presetCatalog[id].profile);config.profiles[id].layers[0].bindings.top=activeVoiceBinding(config);
    }
    if(!config.auto_follow.rules.some(rule=>rule.role===role)) {
      if(config.auto_follow.rules.length>=64)throw new Error(t("err.ui.rules_limit"));
      config.auto_follow.rules.push({id:"follow-"+id,name,wm_class:"",title:"",role,profile:id,layer:0});
    }
  }
  if(!config.profiles["opencode-desktop"] && presetCatalog["opencode-desktop"]) {
    if(Object.keys(config.profiles).length>=32)throw new Error(t("err.ui.profiles_limit"));
    config.profiles["opencode-desktop"]=clone(presetCatalog["opencode-desktop"].profile);
    config.profiles["opencode-desktop"].layers[0].bindings.top=activeVoiceBinding(config);
  }
  if(!config.auto_follow.rules.some(rule=>rule.wm_class==="ai.opencode.desktop") && config.profiles["opencode-desktop"]) {
    if(config.auto_follow.rules.length>=64)throw new Error(t("err.ui.rules_limit"));
    config.auto_follow.rules.push({id:"follow-opencode-desktop",name:"OpenCode Desktop",
      wm_class:"ai.opencode.desktop",title:"",role:"",profile:"opencode-desktop",layer:0});
  }
  config.auto_follow.enabled=true;changed();renderProfiles();renderPresets();
}});
const homeScenes=sceneOverview({getConfig:()=>config,getState:()=>state,getCapabilities:()=>capabilities,getCatalog:()=>presetCatalog,
  onSelect:guarded(selectScene),onFollow:guarded(toggleHomeFollow),onDetails:()=>{
    showPage("settings");$("follow-settings").scrollIntoView({block:"start"});$("follow-settings").focus({preventScroll:true});
  }
});
async function quickSave(mutate) {
  const previous={config:clone(config),profile,layer,dirty,label:$("dirty").textContent};
  stopRecorders();
  try {
    try {mutate();changed();homeScenes.setBusy(true);await api("/api/config",config,"PUT");}
    catch(error){({config,profile,layer,dirty}=previous);$("dirty").textContent=previous.label;$("config-json").value=JSON.stringify(config,null,2);throw error;}
    dirty=false;$("dirty").textContent=t("ui.saved");notice("");
    renderProfiles();renderBindings();renderPresets();await refresh();
  } finally {homeScenes.setBusy(false);followUI.render();}
}
async function selectScene(id) {
  const wasFollowing=config.auto_follow.enabled;
  await quickSave(()=>{
    if(!config.profiles[id]){
      if(!presetCatalog[id])throw new Error(t("err.ui.profile_missing"));
      if(Object.keys(config.profiles).length>=32)throw new Error(t("err.ui.profiles_limit"));
      const next=clone(presetCatalog[id].profile);
      if($("preset-voice").checked)next.layers[0].bindings.top=activeVoiceBinding(config);
      config.profiles[id]=next;
    }
    profile=id;layer=0;config.active_profile=id;config.active_layer=0;config.auto_follow.enabled=false;
  });
  if(wasFollowing)notice(t("ui.selected_profile_activated_automatic_switching_i"));
}
async function toggleHomeFollow(enabled) {
  await quickSave(()=>{config.auto_follow.enabled=enabled;});
}
function renderActivation() {
  if(!config)return;
  $("activate").textContent=config.auto_follow.enabled?t("ui.manual_activate"):t("ui.activate_profile_layer");
  const activeProfile=state?.active_profile ?? config.active_profile;
  const activeLayer=state?.active_layer ?? config.active_layer;
  const different=profile!==activeProfile || layer!==activeLayer;
  $("activate").classList.toggle("primary",different);
  $("activation-warning").hidden=!different;
  if(different)$("activation-warning").textContent=t("ui.activation_warning",{profile:config.profiles[profile].name,layer,active:config.profiles[activeProfile]?.name || activeProfile,activeLayer});
}
function currentAction() { return config.profiles[profile].layers[layer].bindings[selected]?.[gesture]; }
function isRotation() { return ["cw","ccw"].includes(selected); }
function edgeAction(action) { return ["voice","momentary_layer","dictaphone","callrec"].includes(action?.type) || action?.mode==="hold"; }
function selectControl(control,which="single") {
  stopRecorders();selected=control;gesture=["cw","ccw"].includes(control)?"single":which;renderBindings();
}
function assign(action) {
  if(action?.type==="voice" && gesture!=="single")throw new Error(t("err.ui.voice_single"));
  if(action?.type==="momentary_layer" && (gesture!=="single" || isRotation()))throw new Error(t("err.ui.momentary_single"));
  if(action?.type==="voice" && action.operation==="ptt" && isRotation())throw new Error(t("err.ui.rotation_ptt"));
  setBinding(config,profile,layer,selected,gesture,action);changed();renderBindings();
}
function renderMatrix() {
  document.querySelectorAll("[data-control]").forEach(item=>{
    item.classList.toggle("selected",item.dataset.control===selected);item.setAttribute("aria-pressed",String(item.dataset.control===selected));
  });
  for(const matrix of document.querySelectorAll("[data-matrix]")){
    const control=matrix.dataset.matrix;matrix.replaceChildren();
    const single=resolveBinding(config,profile,layer,control,"single");
    for(const [which,key] of Object.entries(gestureNames)){
      const label=t(key);
      const action=config.profiles[profile].layers[layer].bindings[control]?.[which];
      const cell=button("",()=>selectControl(control,which),"gesture-cell"+(selected===control&&gesture===which?" selected":"")+(!action?" unset":""));
      cell.dataset.gesture=which;cell.dataset.gestureControl=control;
      cell.disabled=which!=="single"&&edgeAction(single);
      const inherited=action?.type==="inherit"?resolveBinding(config,profile,layer,control,which):null;
      cell.title=controlName(control)+" · "+label+"："+actionLabel(action)+(inherited?" → "+actionLabel(inherited):"");
      cell.setAttribute("aria-label",controlName(control)+" · "+label);
      cell.append(node("small","",label),node("strong","",actionLabel(action)));matrix.append(cell);
    }
  }
  for(const item of document.querySelectorAll("[data-summary]"))item.textContent=actionLabel(config.profiles[profile].layers[layer].bindings[item.dataset.summary]?.single);
}
function controlName(control) { return t(control==="top"?"ui.top_key":controls[control]); }
function renderBindings() {
  const rotation=$("rotation-mode");
  rotation.replaceChildren();option(rotation,"custom",t("ui.custom"));rotation.options[0].disabled=true;
  for(const [id,mode] of Object.entries(rotationModes))option(rotation,id,t(mode.name));
  rotation.value=rotationModeFor(config,profile,layer);
  $("rotation-hint").textContent=rotation.value==="terminator-panes"?t("ui.rotation_hint_terminator"):rotation.value==="terminal-tabs"?t("ui.rotation_hint_tabs"):"";

  if(gesture!=="single" && edgeAction(resolveBinding(config,profile,layer,selected,"single")))gesture="single";
  renderMatrix();
  $("control-title").textContent=controlName(selected);$("gesture-title").textContent=isRotation()?t("ui.rotation"):t(gestureNames[gesture]);
  const action=currentAction();$("mapping-label").textContent=actionLabel(action);$("binding-kind").textContent=actionName(action?.type);
  const parent=$("bindings");parent.replaceChildren();
  const stack=node("div","field-stack"),label=node("label"),select=node("select");
  select.setAttribute("aria-label",t("ui.action_type"));option(select,"unset",t("ui.action_unknown"));
  for(const kind of ACTION_TYPE_ORDER){
    if(gesture!=="single" && ["voice","momentary_layer","dictaphone","callrec"].includes(kind))continue;
    if(isRotation()&&kind==="momentary_layer")continue;
    option(select,kind,actionName(kind));
  }
  select.value=action?.type || "unset";
  select.onchange=guarded(()=>{
    let next=select.value==="unset"?null:newAction(select.value);
    if(next?.type==="profile")next.id=profile;
    if(next?.type==="voice"&&isRotation())next.operation="confirm";
    assign(next);
  });
  label.append(node("span","",t("ui.action_type")),select);stack.append(label);parent.append(stack);
  if(action)actionFields(parent,action,assign,{config,rotation:isRotation(),notice,editMacro:()=>openLibrary("macros",null,action,true)});
  $("output-options").replaceChildren();
  if(action?.type==="shortcut"){
    const mode=node("select"),options=$("output-options"),wrapper=node("div","output-mode");
    option(mode,"tap",t("ui.tap_repeat"));if(!isRotation()&&gesture==="single")option(mode,"hold",t("ui.hold"));
    mode.value=action.mode || "tap";mode.setAttribute("aria-label",t("ui.output_mode"));
    mode.onchange=guarded(()=>assign({...clone(action),mode:mode.value,repeat:1}));wrapper.append(mode);
    if(mode.value!=="hold"){
      const count=node("input");count.type="number";count.min="1";count.max="20";count.value=action.repeat || 1;count.setAttribute("aria-label",t("ui.repeat_count"));
      count.onchange=guarded(()=>{const repeat=Number(count.value);if(!Number.isInteger(repeat)||repeat<1||repeat>20)throw new Error(t("err.ui.repeat_range"));assign({...clone(action),repeat});});
      wrapper.append(count,node("span","muted",t("ui.times")));
    }
    options.append(wrapper);
  }
  renderPalette();
}
function renderPalette() {
  $("palette-tabs").replaceChildren();
  for(const name of categories){
    const tab=button(t("ui.category_"+name),()=>{stopRecorders();category=name;search="";$("key-search").value="";renderPalette();},name===category?"current":"");
    tab.setAttribute("role","tab");tab.setAttribute("aria-selected",String(name===category));tab.dataset.category=name;$("palette-tabs").append(tab);
  }
  const parent=$("palette-content");parent.replaceChildren();
  if(category==="combo"){renderCombo(parent);return;}
  if(category==="app"||category==="macro"){renderLibrary(parent,category==="app"?"applications":"macros");return;}
  const grid=node("div","key-grid");parent.append(grid);
  const add=(text,action,title=text)=>{
    if(search && ![text,title].some(value=>value.toLowerCase().includes(search)))return;
    const keycap=button(text,guarded(()=>assign(action)),"keycap"+(JSON.stringify(action)===JSON.stringify(currentAction())?" assigned":""));keycap.title=title;keycap.dataset.key=text;grid.append(keycap);
  };
  if(category==="layer")for(let index=0;index<4;index++){
    add(`TO(${index})`,{type:"layer",index},t("ui.switch_to_layer",{index}));
    if(!isRotation()&&gesture==="single")add(`MO(${index})`,{type:"momentary_layer",index},t("ui.hold_layer",{index}));
  }
  else if(category==="terminal"){
    for(const mode of ["terminator-panes","terminal-tabs"])for(const control of ["ccw","cw"]){
      const action=rotationModes[mode][control];add(t(rotationModes[mode].name)+" · "+action.keys,action,t(rotationModes[mode].name)+" · "+action.keys);
    }
  }
  else if(category==="other"){
    add("×",{type:"none"},t("ui.action_none"));add("▽",{type:"inherit"},t("ui.action_inherit"));
    if(gesture==="single" && !isRotation())add("fcitx5-vinput",{type:"shortcut",keys:"RIGHTALT",mode:"hold",label:"fcitx5-vinput"},t("ui.fcitx_hold_hint"));
    add(t("ui.open_website"),newAction("website"));add(t("ui.label_text"),{type:"text",value:""});add("Shell",{type:"shell",value:""});
    if(gesture==="single")for(const operation of ["ptt","confirm","cancel"]){if(isRotation()&&operation==="ptt")continue;add({ptt:t("ui.push_to_talk"),confirm:t("ui.confirm_text"),cancel:t("ui.cancel_transcription")}[operation],{type:"voice",operation});}
    add(t("ui.action_exec"),{type:"exec",argv:[],payload:"{}",timeout_s:5});if(!isRotation())add(t("ui.action_dictaphone"),{type:"dictaphone",operation:"toggle"});if(!isRotation())add(t("ui.action_callrec"),{type:"callrec",operation:"toggle"});add(t("ui.switch_profile"),{type:"profile",id:profile});
  }else{
    if(category==="common"){add("×",{type:"none"},t("ui.action_none"));add("▽",{type:"inherit"},t("ui.action_inherit"));}
    const keys=search?Object.values(keyGroups).flat():keyGroups[category] || [];
    for(const keyspec of new Set(keys))add(keyspec,{type:"shortcut",keys:keyspec});
  }
  if(!grid.children.length)parent.append(node("p","empty-note",t("ui.no_matching_keys")));
}
function renderCombo(parent) {
  const panel=node("div","combo-panel");parent.append(panel);
  const current=currentAction(), initial=current?.type==="shortcut"?current.keys:"CTRL+C";
  let keys=initial;
  const preview=node("div","combo-preview",keys),row=node("div","field-row"),input=node("input");input.value=keys;input.setAttribute("aria-label",t("ui.shortcut_2"));
  const update=value=>{keys=value;input.value=value;preview.textContent=value;};
  input.oninput=()=>{keys=input.value.toUpperCase();preview.textContent=keys;};
  row.append(input,button(t("ui.assign_shortcut"),guarded(()=>{if(!validShortcut(keys))throw new Error(t("err.ui.combo_invalid"));assign({type:"shortcut",keys});}),"primary"));
  const record=button(t("ui.record_shortcut"),()=>recordShortcut(record,update,notice));row.append(record);
  const mods=node("div","combo-modifiers");
  for(const modifier of ["CTRL","SHIFT","ALT","SUPER"])mods.append(button(modifier,()=>{
    let parts=keys.split("+").filter(Boolean);parts=parts.includes(modifier)?parts.filter(p=>p!==modifier):[modifier,...parts];update(parts.join("+"));
  }));
  panel.append(node("p","palette-message",t("ui.record_a_shortcut_or_choose_modifiers_and_enter")),preview,mods,row);
}
function renderLibrary(parent,collection) {
  const library=ensureLibrary(config),items=library[collection],macro=collection==="macros";
  const heading=node("div","library-toolbar");heading.append(node("span","muted",t("ui.library_heading",{kind:macro?t("ui.macro"):t("ui.app"),count:items.length})),button(macro?t("ui.new_macro"):t("ui.add_app"),()=>openLibrary(collection),"primary"));parent.append(heading);
  if(!items.length)parent.append(node("div","library-empty",macro?t("ui.no_macros"):t("ui.no_apps_yet_choose_an_installed_application_or_e")));
  const grid=node("div","library-grid");parent.append(grid);
  items.forEach((item,index)=>{
    if(search&&!item.name.toLowerCase().includes(search))return;
    const card=node("div","library-card"),assignButton=button("",guarded(()=>assign({...clone(item.action),label:item.name,library_id:item.id})),"library-assign");
    assignButton.title=t("ui.assign_item",{name:item.name});assignButton.append(node("span","library-slot",(macro?"M":"A")+index),node("span","",item.name));
    const actions=node("div","library-actions");actions.append(button(t("ui.edit"),()=>openLibrary(collection,item)),button(t("ui.delete_2"),guarded(()=>{
      if(libraryUsage(config,item.id))throw new Error(t("err.ui.action_in_use"));
      library[collection]=items.filter(i=>i.id!==item.id);changed();renderPalette();
    }),"danger"));card.append(assignButton,node("small","",macro?t("ui.macro_steps_count",{count:item.action.steps.length}):(item.action.argv[0] || t("ui.start_command"))),actions);grid.append(card);
  });
  if(currentAction()?.type===(macro?"macro":"application")&&!currentAction()?.library_id)parent.append(button(t("ui.create_from_current_action"),()=>openLibrary(collection,null,currentAction())));
  parent.append(node("p","palette-message",t("ui.click_a_card_to_assign_it_editing_a_library_acti")));
}
async function openLibrary(collection,item=null,initial=null,direct=false) {
  stopRecorders();libraryCategory=collection;
  libraryDraft=item?clone(item):{id:"action-"+Date.now().toString(36),name:"",action:clone(initial || (collection==="macros"?{type:"macro",steps:[]}:newAction("application")))};
  delete libraryDraft.action.label;delete libraryDraft.action.library_id;
  libraryDraft.direct=direct;libraryDraft.target={profile,layer,selected,gesture};
  $("library-title").textContent=collection==="macros"?(direct?t("ui.edit_macro_steps"):item?t("ui.edit_macro"):t("ui.new_macro_2")):(item?t("ui.edit_app"):t("ui.add_app_2"));
  $("library-name").value=libraryDraft.name;$("library-name").required=!direct;$("library-name").closest("label").hidden=direct;
  $("library-error").textContent="";$("library-dialog").showModal();
  await renderLibraryEditor();
}
async function renderLibraryEditor() {
  const parent=$("library-editor");parent.replaceChildren();macroDraftEditor=null;
  const context={config,library:ensureLibrary(config),notice:message=>$("library-error").textContent=message};
  if(libraryCategory==="macros")macroDraftEditor=macroEditor(parent,libraryDraft.action.steps,steps=>libraryDraft.action.steps=steps,context);
  else{
    const draft=libraryDraft;
    const label=node("label"),searchInput=node("input");searchInput.type="search";searchInput.placeholder=t("ui.search_installed_apps");searchInput.setAttribute("aria-label",t("ui.search_installed_apps"));
    label.append(node("span","",t("ui.installed_ubuntu_applications")),searchInput);parent.append(label);
    const list=node("div","library-application-list");parent.append(list);
    try{
      const response=await api("/api/applications");if(libraryDraft!==draft)return;
      const render=()=>{
        list.replaceChildren();const query=searchInput.value.toLowerCase();
        for(const app of response.applications.filter(a=>a.name.toLowerCase().includes(query)).slice(0,30)){
          const item=button("",()=>{libraryDraft.action={type:"application",argv:clone(app.argv),wm_class:app.wm_class || ""};if(!$("library-name").value)$("library-name").value=app.name;renderLibraryEditor();});
          item.append(node("span","",app.name),node("small","",app.argv[0]));list.append(item);
        }
        if(!list.children.length)list.append(node("p","muted",t("ui.no_matching_apps_enter_a_command_manually")));
      };searchInput.oninput=render;render();
    }catch(error){list.append(node("p","muted",t("ui.application_list_unavailable_enter_a_command_man")));}
    actionFields(parent,libraryDraft.action,value=>{libraryDraft.action=value;renderLibraryEditor();},context);
  }
}
function closeLibrary(){stopRecorders();$("library-dialog").close();libraryDraft=null;}
$("close-library").onclick=$("cancel-library").onclick=closeLibrary;
$("library-dialog").addEventListener("cancel",()=>{stopRecorders();libraryDraft=null;});
$("library-form").onsubmit=event=>{
  event.preventDefault();
  try{
    if(macroDraftEditor)libraryDraft.action.steps=macroDraftEditor.getSteps();
    validateActionDraft(libraryDraft.action);
    stopRecorders();
    if(libraryDraft.action.type==="application"&&!libraryDraft.action.argv?.[0]?.trim())throw new Error(t("err.ui.executable_required"));
    if(libraryDraft.action.type==="macro"&&!libraryDraft.action.steps.length)throw new Error(t("err.ui.macro_empty"));
    const {direct,target,...item}=libraryDraft;item.name=$("library-name").value.trim();
    if(direct){setBinding(config,target.profile,target.layer,target.selected,target.gesture,item.action);changed();}
    else{saveLibraryItem(config,libraryCategory,item);changed();}
    closeLibrary();renderBindings();
  }catch(error){$("library-error").textContent=error.message;}
};
$("key-search").oninput=()=>{search=$("key-search").value.toLowerCase();renderPalette();};
const voiceFields = {
  "voice-source":"source", "voice-language":"language", "voice-executable":"whisper_executable",
  "voice-model-path":"model_path", "voice-sherpa-executable":"sherpa_executable",
  "voice-sherpa-model-dir":"sherpa_model_dir",
  "voice-gigaam-model":"gigaam_model", "voice-gigaam-python":"gigaam_python",
  "voice-api-url":"api_url", "voice-api-model":"api_model", "voice-api-env":"api_key_env",
  "voice-vosk-python":"vosk_python", "voice-vosk-model":"vosk_model"
};
function renderForms() {
  $("voice-backend").value = config.voice.backend;
  for (const [id,key] of Object.entries(voiceFields)) $(id).value=config.voice[key];
  $("voice-max").value=config.voice.max_seconds;
  $("voice-timeout").value=config.voice.timeout_seconds;
  $("voice-auto").checked=config.voice.auto_insert;
  const focus = state && state.focus ? state.focus["opencode-desktop"] : undefined;
  const focusLabel = $("voice-focus");
  if (focusLabel) focusLabel.textContent = focus === false ? t("ui.voice_window_inactive") : focus === true ? t("ui.voice_window_active") : "";
  $("voice-command").value=JSON.stringify(config.voice.command);
  $("voice-gigaam-mode").value=config.voice.gigaam_mode || "onnx";
  $("voice-gigaam-device").value=config.voice.gigaam_device || "cpu";
  $("double-ms").value=config.gestures.double_ms;
  $("hold-ms").value=config.gestures.hold_ms;
  $("hold-ms-value").textContent=$("hold-ms").value;
  $("pulse-ms").value=config.gestures.pulse_ms??200;
  $("pulse-ms-value").textContent=$("pulse-ms").value;
  $("device-serial").value=config.device.serial;
  $("device-path").value=config.device.usb_path;
  $("config-json").value=JSON.stringify(config,null,2);
  renderBackend();
  renderDictaphoneBackend();
  // Список моделей зависит от config.voice.backend: без перерисовки
  // «Активна» остаётся на прежней модели после смены бэкенда.
  if (voiceModelStatus) renderVoiceModels();
}
function renderDictaphoneBackend() {
  const select = $("dictaphone-backend");
  if (!select) return;
  const current = config.dictaphone?.backend || "";
  select.replaceChildren();
  option(select, "", t("ui.dictaphone_backend_inherit"));
  for (const [id, key] of [["command","ui.external_program"],["vosk","ui.backend_vosk"],
    ["whisper","ui.offline_whisper_cpp"],["sherpa","ui.backend_sherpa"],
    ["gigaam","ui.backend_gigaam"],["api","ui.compatible_transcription_api"]]) option(select, id, t(key));
  select.value = current;
  select.onchange = guarded(async () => {
    config.dictaphone ||= {backend:"",max_seconds:10800,auto_transcribe:true};
    config.dictaphone.backend = select.value;
    changed();
    await save();
  });
}
function renderBackend() { for (const backend of ["command","vosk","whisper","sherpa","gigaam","api"]) $("backend-"+backend).hidden=backend!==config.voice.backend; }

let voiceModelStatus = null, voiceInstallState = null;

async function loadVoiceModels() {
  try {
    const response = await fetch("/api/voice/models", {cache: "no-store"});
    if (!response.ok) throw new Error("HTTP " + response.status);
    voiceModelStatus = await response.json();
  } catch {
    voiceModelStatus = null;
  }
  renderVoiceModels();
}

function renderVoiceModels() {
  const box = $("voice-model-list");
  if (!box) return;
  const status = $("voice-install-status");
  if (voiceInstallState && voiceInstallState.state === "running") {
    status.textContent = (voiceInstallState.message || t("ui.voice_download")) + " · " + voiceInstallState.progress + "%";
  } else if (voiceInstallState && voiceInstallState.state === "error") {
    status.textContent = voiceInstallState.error || t("ui.voice_models_unavailable");
  } else if (voiceModelStatus) {
    const active = voiceModelStatus.models.find((model) => isActiveModel(model));
    status.textContent = active ? t("ui.voice_active") + ": " + active.label : t("ui.voice_installed");
  } else {
    status.textContent = t("ui.voice_models_unavailable");
  }
  box.replaceChildren();
  if (!voiceModelStatus) return;
  for (const model of voiceModelStatus.models) {
    const row = document.createElement("div");
    row.className = "voice-model";
    const text = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = model.label;
    const meta = document.createElement("small");
    meta.textContent = model.language + " · " + model.size;
    text.append(title, meta);
    const active = isActiveModel(model);
    const badge = document.createElement("span");
    badge.className = "pill";
    badge.textContent = active ? t("ui.voice_active") : model.installed ? t("ui.voice_installed") : "";
    const button = document.createElement("button");
    if (active) {
      button.textContent = t("ui.voice_active");
      button.disabled = true;
    } else if (model.installed) {
      button.textContent = t("ui.voice_use");
      button.onclick = () => useVoiceModel(model);
    } else if (model.downloadable === false) {
      button.textContent = t("ui.voice_local_only");
      button.disabled = true;
    } else {
      button.textContent = t("ui.voice_download");
      button.onclick = () => installVoiceModel(model.id);
    }
    if (voiceInstallState && voiceInstallState.state === "running") button.disabled = true;
    row.append(text, badge, button);
    box.append(row);
  }
}

function isActiveModel(model) {
  if (!config.voice) return false;
  if (model.engine === "vosk") return config.voice.backend === "vosk" && config.voice.vosk_model === model.path;
  if (model.engine === "gigaam") return config.voice.backend === "gigaam" &&
    (config.voice.gigaam_model || voiceModelStatus?.gigaam_model) === model.path;
  return config.voice.backend === "sherpa" && config.voice.sherpa_model_dir === model.path;
}

async function useVoiceModel(model) {
  config.voice.backend = model.engine;
  if (model.engine === "vosk") {
    config.voice.vosk_python = voiceModelStatus.vosk_python || "";
    config.voice.vosk_model = model.path;
  } else if (model.engine === "gigaam") {
    config.voice.gigaam_python = voiceModelStatus.gigaam_python || "";
    config.voice.gigaam_model = model.path;
    config.voice.gigaam_mode = config.voice.gigaam_mode || "onnx";
  } else {
    config.voice.sherpa_executable = voiceModelStatus.sherpa_binary_path || "";
    config.voice.sherpa_model_dir = model.path;
  }
  changed();
  renderForms();
  try {
    await save();
    notice(t("ui.voice_selected", {model: model.label}));
  } catch (error) {
    notice(error.message);
  }
}

async function installVoiceModel(id) {
  try {
    await api("/api/voice/install", {model: id});
  } catch (error) {
    notice(error.message);
  }
}

function clockText(seconds) {
  seconds = Math.max(0, Math.floor(seconds || 0));
  const hours = Math.floor(seconds / 3600), minutes = Math.floor((seconds % 3600) / 60), rest = seconds % 60;
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}` : `${minutes}:${String(rest).padStart(2, "0")}`;
}
function durationText(milliseconds) {
  return clockText(Math.round((milliseconds || 0) / 1000));
}
function bytesText(bytes) {
  if (!bytes) return "—";
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
function dictaphoneLabel(state) {
  return {idle: t("ui.dictaphone_ready"), recording: t("ui.dictaphone_recording"),
    transcribing: t("ui.dictaphone_transcribing"), error: t("ui.dictaphone_error")}[state] || t("ui.dictaphone_ready");
}
function updateDictaphone(snapshot) {
  if (!snapshot || !i18nReady) return;
  dictaphoneState = snapshot;
  const recording = snapshot.state === "recording";
  const toggle = $("dictaphone-toggle");
  if (!toggle) return;
  toggle.classList.toggle("recording", recording);
  $("dictaphone-toggle-label").textContent = recording ? t("ui.dictaphone_stop") : t("ui.dictaphone_start");
  const headerIndicator = $("dictaphone-indicator");
  if (headerIndicator) {
    headerIndicator.hidden = !recording;
    $("dictaphone-indicator-label").textContent = t("ui.dictaphone_recording");
  }
  $("dictaphone-state").textContent = dictaphoneLabel(snapshot.state);
  dictaphoneStartedAt = Date.now() - (snapshot.elapsed || 0) * 1000;
  $("dictaphone-timer").textContent = clockText(snapshot.elapsed || 0);
  clearInterval(dictaphoneClock);
  dictaphoneClock = null;
  if (recording) {
    dictaphoneClock = setInterval(() => {
      $("dictaphone-timer").textContent = clockText((Date.now() - dictaphoneStartedAt) / 1000);
    }, 1000);
  }
  if (snapshot.error) notice(snapshot.error);
}
async function loadRecordings() {
  const data = await api("/api/recordings");
  recordings = data.recordings || [];
  renderRecordings();
}
function renderRecordings() {
  if (!i18nReady) return;
  const parent = $("recordings");
  if (!parent) return;
  parent.replaceChildren();
  const query = recordingQuery.trim().toLowerCase();
  const items = recordings.filter(item => !query ||
    (item.name || "").toLowerCase().includes(query) ||
    (item.transcript || "").toLowerCase().includes(query));
  if (!items.length) {
    parent.append(node("div", "recording-empty", recordings.length ? t("ui.dictaphone_empty") : t("ui.dictaphone_empty")));
    return;
  }
  for (const item of items) {
    const card = node("article", "recording-card");
    const head = node("div", "recording-head");
    const title = node("div", "recording-title");
    title.append(node("strong", "", item.name || item.id));
    const meta = node("div", "recording-meta");
    meta.append(node("span", "", new Date((item.created_at || 0) * 1000).toLocaleString()),
      node("span", "", durationText(item.duration_ms)),
      node("span", "", bytesText(item.size_bytes)));
    title.append(meta);
    const status = node("span", "pill recording-status", dictaphoneLabel(item.status));
    status.dataset.state = item.status || "idle";
    head.append(title, status);
    card.append(head);
    if (item.status !== "recording" && item.audio) {
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = item.audio;
      card.append(audio);
    }
    const transcript = node("p", "recording-transcript" + (item.transcript ? "" : " empty"),
      item.transcript || (item.status === "transcribing" ? t("ui.dictaphone_transcribing") : "—"));
    card.append(transcript);
    const actions = node("div", "recording-actions");
    if (item.transcript) actions.append(button(t("ui.dictaphone_copy"), guarded(async () => {
      await navigator.clipboard.writeText(item.transcript); notice(t("msg.ui.copied"));
    }), "subtle"));
    actions.append(button(t("ui.dictaphone_rename"), guarded(async () => {
      const name = window.prompt(t("ui.dictaphone_rename"), item.name || "");
      if (!name?.trim()) return;
      await api(`/api/recordings/${item.id}`, {name: name.trim()}, "PATCH");
      await loadRecordings();
    }), "subtle"));
    if (item.status !== "recording") {
      const wav = node("a", "button", t("ui.dictaphone_download_wav"));
      wav.href = item.audio; wav.download = `${item.name || item.id}.wav`;
      actions.append(wav);
      if (item.transcript) {
        const txt = node("a", "button", t("ui.dictaphone_download_txt"));
        txt.href = item.text; txt.download = `${item.name || item.id}.txt`;
        actions.append(txt);
      }
      actions.append(button(t("ui.dictaphone_retry"), guarded(async () => {
        await api(`/api/recordings/${item.id}/transcribe`, {});
        await loadRecordings();
      }), "subtle"));
    }
    actions.append(button(t("ui.dictaphone_delete"), guarded(async () => {
      if (!window.confirm(t("ui.dictaphone_confirm_delete"))) return;
      await api(`/api/recordings/${item.id}`, {}, "DELETE");
      await loadRecordings();
    }), "danger"));
    card.append(actions);
    parent.append(card);
  }
}
async function refreshDictaphone() {
  updateDictaphone(await api("/api/dictaphone"));
  if (currentPage === "dictaphone") await loadRecordings();
}
function callrecLabel(state) {
  return {idle: t("ui.call_ready"), recording: t("ui.call_recording"),
    finalizing: t("ui.call_finalizing"), recovered: t("ui.call_recovered"),
    transcribing: t("ui.call_transcribing"), ready: t("ui.call_recorded"),
    error: t("ui.call_error")}[state] || t("ui.call_ready");
}
function updateCallrec(snapshot) {
  if (!snapshot || !i18nReady) return;
  callrecState = snapshot;
  const recording = snapshot.state === "recording";
  const toggle = $("callrec-toggle");
  if (!toggle) return;
  toggle.classList.toggle("recording", recording);
  $("callrec-toggle-label").textContent = recording ? t("ui.call_stop") : t("ui.call_start");
  const headerIndicator = $("callrec-indicator");
  if (headerIndicator) {
    headerIndicator.hidden = !recording;
    $("callrec-indicator-label").textContent = t("ui.call_recording");
  }
  callrecStartedAt = Date.now() - (snapshot.elapsed || 0) * 1000;
  $("callrec-timer").textContent = clockText(snapshot.elapsed || 0);
  clearInterval(callrecClock);
  callrecClock = null;
  if (recording) {
    callrecClock = setInterval(() => {
      $("callrec-timer").textContent = clockText((Date.now() - callrecStartedAt) / 1000);
    }, 1000);
  }
  if (snapshot.error) notice(snapshot.error);
}
function deviceLabel(description, portDescription) {
  if (!portDescription || portDescription === description) return description;
  return portDescription + " · " + description;
}
async function loadCallDevices() {
  callDeviceData = await api("/api/calls/devices");
  const source = $("callrec-source"), sink = $("callrec-sink");
  if (!source || !sink) return;
  const suffix = " · " + t("ui.call_default_suffix");
  const defaultSource = callDeviceData.sources.find(item => item.is_default && !item.is_monitor);
  const defaultSink = callDeviceData.sinks.find(item => item.is_default);
  source.replaceChildren();
  option(source, "", t("ui.call_default_microphone") + (defaultSource
    ? " · " + deviceLabel(defaultSource.description, defaultSource.port_description) : ""));
  for (const item of callDeviceData.sources.filter(item => !item.is_monitor))
    option(source, item.name, deviceLabel(item.description, item.port_description) +
      (item.is_default ? suffix : ""));
  sink.replaceChildren();
  option(sink, "", t("ui.call_default_output") + (defaultSink
    ? " · " + deviceLabel(defaultSink.description, defaultSink.port_description) : ""));
  for (const item of callDeviceData.sinks)
    option(sink, item.name, deviceLabel(item.description, item.port_description) +
      (item.is_default ? suffix : ""));
  source.value = config.callrec.source || "";
  sink.value = config.callrec.sink || "";
}
function renderCallProbe(result) {
  const box = $("callrec-probe-result");
  if (!box) return;
  box.replaceChildren();
  const add = (label, side) => box.append(node("span", "pill " + (side.ok ? "ok" : "error"),
    `${label}: ${side.level_dbfs === null ? t("ui.call_silent") : side.level_dbfs + " dBFS"}`));
  add(t("ui.call_microphone"), result.mic);
  add(t("ui.call_output"), result.system);
  for (const suggestion of result.suggestions || [])
    box.append(node("span", "muted", "→ " +
      deviceLabel(suggestion.description, suggestion.port_description)));
}
async function loadCalls() {
  const data = await api("/api/calls");
  calls = data.calls || [];
  renderCalls();
}
function renderCalls() {
  if (!i18nReady) return;
  const parent = $("call-recordings");
  if (!parent) return;
  parent.replaceChildren();
  if (!calls.length) {
    parent.append(node("div", "recording-empty", t("ui.call_empty")));
    return;
  }
  for (const item of calls) {
    const card = node("article", "recording-card");
    const head = node("div", "recording-head");
    const title = node("div", "recording-title");
    title.append(node("strong", "", item.name || item.id));
    const meta = node("div", "recording-meta");
    meta.append(node("span", "", new Date((item.created_at || 0) * 1000).toLocaleString()),
      node("span", "", durationText(item.duration_ms)),
      node("span", "", bytesText(item.size_bytes)));
    if (item.sources?.mic) meta.append(node("span", "", t("ui.call_microphone") + ": " +
      deviceLabel(item.sources.mic.description || item.sources.mic.name,
        item.sources.mic.port_description)));
    title.append(meta);
    const status = node("span", "recording-status", callrecLabel(item.status));
    status.dataset.state = item.status || "idle";
    if (item.levels && item.levels.mic === null) {
      title.append(node("span", "pill callrec-warning", t("ui.call_mic_silent")));
    }
    if (item.levels && item.levels.system === null) {
      title.append(node("span", "pill callrec-warning", t("ui.call_output_silent")));
    }
    head.append(title, status);
    card.append(head);
    if (item.status !== "recording" && item.audio) {
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "none";
      audio.src = item.audio;
      card.append(audio);
    }
    const transcript = node("p", "recording-transcript" + (item.transcript ? "" : " empty"),
      item.transcript || (item.status === "transcribing" ? t("ui.call_transcribing") : "—"));
    card.append(transcript);
    const actions = node("div", "recording-actions");
    if (item.transcript) actions.append(button(t("ui.call_copy"), guarded(async () => {
      await navigator.clipboard.writeText(item.transcript); notice(t("msg.ui.copied"));
    }), "subtle"));
    actions.append(button(t("ui.call_rename"), guarded(async () => {
      const name = window.prompt(t("ui.call_rename"), item.name || "");
      if (!name?.trim()) return;
      await api(`/api/calls/${item.id}`, {name: name.trim()}, "PATCH");
      await loadCalls();
    }), "subtle"));
    if (item.status !== "recording") {
      const wav = node("a", "button", t("ui.call_download_wav"));
      wav.href = item.audio; wav.download = `${item.name || item.id}.wav`;
      actions.append(wav);
      if (item.transcript) {
        const txt = node("a", "button", t("ui.call_download_txt"));
        txt.href = item.text; txt.download = `${item.name || item.id}.txt`;
        actions.append(txt);
      }
      actions.append(button(t("ui.call_retry"), guarded(async () => {
        await api(`/api/calls/${item.id}/transcribe`, {});
        await loadCalls();
      }), "subtle"));
    }
    actions.append(button(t("ui.call_delete"), guarded(async () => {
      if (!window.confirm(t("ui.call_confirm_delete"))) return;
      await api(`/api/calls/${item.id}`, {}, "DELETE");
      await loadCalls();
    }), "danger"));
    card.append(actions);
    parent.append(card);
  }
}
async function refreshCallsPage() {
  await loadCallDevices();
  updateCallrec(await api("/api/calls/state"));
  await loadCalls();
  if (capabilities?.callrec && capabilities.callrec.available === false) {
    $("callrec-toggle").disabled = true;
    $("callrec-probe").disabled = true;
    $("callrec-probe-result").textContent = t("ui.call_unavailable");
  }
}
function updateMicIndicator(voice) {
  const indicator = $("mic-indicator"), label = $("mic-label");
  if (!indicator) return;
  const state = voice?.state || "idle";
  indicator.className = "mic-status " + state;
  const key = {idle: "ui.mic_idle", recording: "ui.mic_recording",
    transcribing: "ui.mic_transcribing", ready: "ui.mic_ready", delivered: "ui.mic_ready",
    error: "ui.mic_error"}[state] || "ui.mic_idle";
  label.textContent = t(key);
  indicator.title = t("ui.mic_hint");
}

function updateVoice(voice) {
  updateMicIndicator(voice);
  $("voice-status").textContent = {idle:t("ui.idle"),recording:t("ui.recording"),transcribing:t("ui.transcribing"),ready:t("ui.ready"),delivered:t("ui.delivered"),error:t("ui.error")}[voice.state] || voice.state;
  $("voice-result").value=voice.text || "";
  $("record").disabled=["recording","transcribing"].includes(voice.state);
  $("stop-record").disabled=voice.state!=="recording";
  $("confirm-voice").disabled=voice.state!=="ready";
  if (voice.error) notice(voice.error);
}
async function refresh() {
  state = await api("/api/state"); token=state.token;
  applyTheme(state.theme || "dark");
  applyAccent(state.accent || "amber");
  updateMicIndicator(state.voice);
  if (capabilities) {
    const recorder = capabilities.recorder || "—";
    $("voice-recorder").textContent = `${t("ui.recorder")}: ${recorder}`;
  }
  const connected=state.device.connected;
  $("connection").textContent=state.simulate ? t("ui.simulation_2") : connected ? t("ui.connected") : t("ui.waiting_for_device_3");
  $("connection").className="status "+(connected ? "online":"error");
  $("active-state").textContent=t("ui.active_profile_line",{profile:config.profiles[state.active_profile]?.name || state.active_profile,layer:state.active_layer,preview:state.preview?" "+t("ui.preview_suffix"):""});
  renderActivation();
  const battery=state.device.battery;
  $("battery").textContent=battery?.percent!==null&&battery?.percent!==undefined?`${battery.charging?"ϟ ":""}${battery.percent}%`:t("ui.battery_unknown");
  $("battery-fill").style.width=battery?.percent!=null?battery.percent+"%":"0%";
  $("battery-status").classList.toggle("low",battery?.percent!=null&&battery.percent<=20);
  $("battery-status").classList.toggle("charging",Boolean(battery?.charging));
  $("battery-status").title=battery?`${battery.charging?t("ui.battery_charging"):t("ui.battery_idle")} · ${battery.millivolts} mV`:t("ui.waiting_battery");
  $("device-cards").replaceChildren();
  for(const [title,value] of [[t("ui.connection"),!connected?t("ui.waiting_device_short"):state.device.online===false?t("ui.device_asleep"):t("ui.connected")],[t("ui.device_serial"),state.selected?.serial || "—"],[t("ui.battery"),battery?.percent!=null?`${battery.percent}%${battery.charging?" "+t("ui.battery_charging_suffix"):""}`:t("ui.waiting_for_device")]]){
    const card=node("div","device-card");card.append(node("small","",title),node("strong","",value));$("device-cards").append(card);
  }
  $("simulate-input").disabled=!state.simulate;
  if (!state.simulate) $("simulate-input").checked=false;
  const light=state.device.lighting, available=connected&&state.device.online===true&&!state.simulate;
  $("apply-light").disabled=!available||!light||state.device.light_operation?.state==="pending";
  $("light-mode").disabled=!available||!light;
  $("light-brightness").disabled=!available||!light;
  $("read-device").disabled=!connected||state.simulate;
  $("light-status").textContent=state.simulate?t("ui.simulation"):state.device.online===false?t("ui.device_asleep"):light?t("ui.light_read"):t("ui.waiting_for_device_settings");
  if(light&&!lightEditing){$("light-mode").value=String(light.mode);$("light-brightness").value=String(light.brightness);}
  $("light-brightness-value").textContent=light?$("light-brightness").value+" / 20":"—";
  const operation=state.device.light_operation;
  if(operation)$("light-feedback").textContent=operation.message;
  else if(!available)$("light-feedback").textContent=state.simulate?t("ui.light_needs_device"):t("ui.wake_the_device_to_read_and_adjust_lighting");
  $("diagnostics").textContent=JSON.stringify({capabilities,...state,token:undefined},null,2);
  followUI.status(state,capabilities);
  homeScenes.update();
  updateVoice(state.voice);
  if (state.dictaphone) updateDictaphone(state.dictaphone);
  if (state.callrec) updateCallrec(state.callrec);
  if (state.config_error || state.device.error) notice(state.config_error || state.device.error);
}
function scheduleRefresh() { clearTimeout(refreshTimer); refreshTimer=setTimeout(guarded(refresh),100); }
async function load() {
  config=await api("/api/config");
  config.dictaphone ||= {backend:"",max_seconds:10800,auto_transcribe:true};
  config.callrec ||= {source:"",sink:"",max_seconds:10800,backend:"",auto_transcribe:true,beep:true};
  config.auto_follow ||= {enabled:false,default_profile:config.active_profile,default_layer:0,rules:[]};
  profile=config.active_profile; layer=config.active_layer; dirty=false;ensureLibrary(config);
  renderProfiles(); renderBindings(); renderForms();renderPresets(); $("dirty").textContent=t("ui.configuration_loaded");
  await refresh();
  // The deck may have switched profiles since the file was read (tool launch,
  // follow rule or another window). Edit the profile that is actually active.
  if(state && config.profiles[state.active_profile]) {
    config.active_profile=state.active_profile;
    config.active_layer=state.active_layer ?? 0;
    profile=config.active_profile; layer=config.active_layer;
    renderProfiles(); renderBindings(); renderForms();
  }
}
$("light-mode").onchange=()=>{lightEditing=true;};
$("light-brightness").oninput=()=>{lightEditing=true;$("light-brightness-value").textContent=$("light-brightness").value+" / 20";};
$("read-device").onclick=guarded(async()=>{lightEditing=false;await api("/api/device/status",{});$("light-feedback").textContent=t("ui.label_2");});
$("apply-light").onclick=guarded(async()=>{
  await api("/api/device/lighting",{mode:Number($("light-mode").value),brightness:Number($("light-brightness").value)});
  lightEditing=false;await refresh();
});
$("rotation-mode").onchange=guarded(()=>{
  stopRecorders();setRotationMode(config,profile,layer,$("rotation-mode").value);changed();renderBindings();
});
$("profile").onchange=() => { stopRecorders();profile=$("profile").value; renderProfiles(); renderBindings(); };
$("layer").onchange=() => { stopRecorders();layer=Number($("layer").value);renderProfiles(); renderBindings(); };
$("add-profile").onclick=guarded(() => {
  const name=window.prompt(t("ui.new_profile_name")); if (!name?.trim()) return;
  const id="profile-"+Date.now().toString(36);
  addProfile(config,id,name.trim(),profile); profile=id; changed(); renderProfiles(); renderBindings();
});
$("delete-profile").onclick=guarded(async () => {
  for(const item of config.library?.macros || [])if(item.action.steps.some(step=>step.type==="profile" && step.id===profile))throw new Error(t("err.ui.macro_library_ref"));
  if (Object.keys(config.profiles).length===1) throw new Error(t("err.ui.keep_one_profile"));
  const old=profile, next=Object.keys(config.profiles).find(id=>id!==old);
  for (const p of Object.values(config.profiles)) for (const l of p.layers) for (const bindings of Object.values(l.bindings)) {
    for (const action of Object.values(bindings)) {
      if (action.type==="profile" && action.id===old) throw new Error(t("err.ui.profile_in_use"));
      if (action.type==="macro" && action.steps.some(s=>s.type==="profile" && s.id===old)) throw new Error(t("err.ui.macro_ref"));
    }
  }
  // Follow rules are configuration metadata, not deck bindings: drop the
  // rules instead of making the profile impossible to delete.
  if(config.auto_follow.default_profile===old)config.auto_follow.default_profile=next;
  config.auto_follow.rules=config.auto_follow.rules.filter(rule=>rule.profile!==old);
  delete config.profiles[old]; if (config.active_profile===old) {config.active_profile=next;config.active_layer=0;}
  profile=next; changed();renderProfiles();renderBindings();renderPresets();
  await save();
});
$("activate").onclick=guarded(async () => { config.active_profile=profile; config.active_layer=layer; config.auto_follow.enabled=false; changed(); await save(); });
async function save() { await api("/api/config",config,"PUT"); dirty=false; $("dirty").textContent=t("ui.saved"); notice(""); await refresh();followUI.render(); }
$("dictaphone-toggle").onclick=guarded(async()=>{await api("/api/dictaphone",{operation:"toggle"});await refreshDictaphone();});
$("callrec-toggle").onclick=guarded(async()=>{await api("/api/calls",{operation:"toggle"});updateCallrec(await api("/api/calls/state"));await loadCalls();});
$("callrec-probe").onclick=guarded(async()=>{
  const button=$("callrec-probe");button.disabled=true;
  $("callrec-probe-result").textContent=t("ui.call_checking");
  try{
    const data=await api("/api/calls/probe",{source:config.callrec.source,sink:config.callrec.sink});
    renderCallProbe(data.probe);
  }finally{button.disabled=false;}
});
for(const [id,key] of [["callrec-source","source"],["callrec-sink","sink"]])$(id).onchange=guarded(async()=>{
  config.callrec[key]=$(id).value;changed();await save();
});
$("dictaphone-search").oninput=()=>{recordingQuery=$("dictaphone-search").value;renderRecordings();};
$("dictaphone-profile").onclick=guarded(async()=>{
  if(!config.profiles.dictaphone){
    if(!presetCatalog.dictaphone)throw new Error(t("err.ui.profile_missing"));
    config.profiles.dictaphone=clone(presetCatalog.dictaphone.profile);
  }
  config.active_profile="dictaphone";config.active_layer=0;config.auto_follow.enabled=false;
  profile="dictaphone";layer=0;changed();await save();
  renderProfiles();renderPresets();showPage("workspace");
});
$("save").onclick=guarded(save);
function discard(){if(!dirty || window.confirm(t("ui.discard_confirm")))return load();}
$("reload").onclick=$("discard").onclick=guarded(discard);
$("add-profile-top").onclick=()=>$("add-profile").click();
$("delete-profile-top").onclick=()=>$("delete-profile").click();
$("rename-profile").onclick=guarded(()=>{
  const name=$("profile-name").value.trim();if(!name)throw new Error(t("err.ui.profile_name_empty"));
  config.profiles[profile].name=name;changed();renderProfiles();
});
$("rename-layer").onclick=guarded(()=>{
  const name=window.prompt(t("ui.layer_name"),config.profiles[profile].layers[layer].name);if(!name?.trim())return;
  config.profiles[profile].layers[layer].name=name.trim();changed();renderProfiles();
});
for (const [id,key] of Object.entries(voiceFields)) $(id).oninput=() => {config.voice[key]=$(id).value;changed();};
$("voice-backend").onchange=()=>{config.voice.backend=$("voice-backend").value;renderBackend();changed();renderVoiceModels();};
$("voice-gigaam-mode").onchange=()=>{config.voice.gigaam_mode=$("voice-gigaam-mode").value;changed();};
$("voice-gigaam-device").onchange=()=>{config.voice.gigaam_device=$("voice-gigaam-device").value;changed();};
for (const [id,key] of [["voice-max","max_seconds"],["voice-timeout","timeout_seconds"]]) $(id).oninput=()=>{config.voice[key]=Number($(id).value);changed();};
$("voice-auto").onchange=()=>{config.voice.auto_insert=$("voice-auto").checked;changed();};
$("voice-command").onchange=guarded(()=>{const value=JSON.parse($("voice-command").value);if(!Array.isArray(value))throw new Error(t("err.ui.command_array"));config.voice.command=value;changed();});
$("double-ms").oninput=()=>{config.gestures.double_ms=Number($("double-ms").value);changed();};
$("hold-ms").oninput=()=>{config.gestures.hold_ms=Number($("hold-ms").value);$("hold-ms-value").textContent=$("hold-ms").value;changed();};
$("pulse-ms").oninput=()=>{config.gestures.pulse_ms=Number($("pulse-ms").value);$("pulse-ms-value").textContent=$("pulse-ms").value;changed();};
for (const [id,key] of [["device-serial","serial"],["device-path","usb_path"]]) $(id).oninput=()=>{config.device[key]=$(id).value;changed();};
$("theme").onchange=guarded(async()=>{
  const theme=$("theme").value;applyTheme(theme);
  await api("/api/settings",{theme},"PUT");
});
$("accent").onchange=guarded(async()=>{
  const accent=$("accent").value;applyAccent(accent);
  await api("/api/settings",{accent},"PUT");
});
$("preview").onchange=guarded(async()=>{
  clearInterval(previewTimer);
  const on=$("preview").checked;
  await api("/api/preview",{seconds:on ? 15:0});
  if(on) previewTimer=setInterval(guarded(async()=>{await api("/api/preview",{seconds:15});}),5000);
  await refresh();
});
$("learn").onclick=guarded(()=>{
  if (!$("preview").checked || !state.preview || !rawSignal) throw new Error(t("err.ui.preview_first"));
  config.device.mapping[rawSignal]=selected;changed();notice(t("ui.mapping_saved",{signal:rawSignal,control:t(controls[selected])}));
});
$("cancel").onclick=guarded(()=>api("/api/cancel",{}));
$("refresh-device").onclick=guarded(()=>api("/api/device/refresh",{}));
for (const [id,operation] of [["record","start"],["stop-record","stop"],["confirm-voice","confirm"],["cancel-voice","cancel"]]) {
  $(id).onclick=guarded(async()=>{await api("/api/voice/test",{operation});await refresh();});
}
$("copy-result").onclick=guarded(async()=>{await navigator.clipboard.writeText($("voice-result").value);notice(t("msg.ui.copied"));});
$("export").onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(config,null,2)],{type:"application/json"}));
  const link=document.createElement("a");link.href=url;link.download="vibetool-config.json";link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
function importConfig(value) {
  if(value?.version!==1 || !value.profiles || !value.profiles[value.active_profile]) throw new Error(t("err.ui.import_shape"));
  const previous = {config,profile,layer};
  try {
  config=clone(value);config.auto_follow ||= {enabled:false,default_profile:config.active_profile,default_layer:0,rules:[]};ensureLibrary(config);profile=config.active_profile;layer=config.active_layer;
  renderProfiles();renderBindings();renderForms();
  } catch (error) {
    ({config,profile,layer}=previous);
    renderProfiles();renderBindings();renderForms();
    throw new Error(t("ui.fields_incomplete",{detail:error.message}));
  }
  changed();notice(t("msg.ui.config_loaded"));
}
$("import").onchange=guarded(async()=>{
  const file=$("import").files[0];if(!file)return;
  if(file.size>1048576)throw new Error(t("err.ui.file_too_large"));
  importConfig(JSON.parse(await file.text()));$("import").value="";
});
$("apply-json").onclick=guarded(()=>importConfig(JSON.parse($("config-json").value)));
document.querySelectorAll("[data-control]").forEach(button=>{
  let chain=Promise.resolve(), down=false;
  const send=pressed=>{chain=chain.then(()=>api("/api/simulate",{control:button.dataset.control,pressed})).catch(e=>notice(e.message));};
  button.onclick=()=>selectControl(button.dataset.control);
  button.onpointerdown=e=>{
    selectControl(button.dataset.control);
    if(!$("simulate-input").checked)return;
    e.preventDefault();button.setPointerCapture(e.pointerId);down=true;send(true);
  };
  const up=()=>{if(down){down=false;send(false);}};
  button.onpointerup=up;button.onpointercancel=up;button.onlostpointercapture=up;
});
document.addEventListener("vibetool:language",async()=>{
  if(!config)return;
  renderForms();renderProfiles();renderBindings();
  try { presetCatalog=await api("/api/presets"); } catch (error) { console.error("preset catalog failed", error); }
  renderPresets();
  if(dictaphoneState)updateDictaphone(dictaphoneState);
  if(callrecState)updateCallrec(callrecState);
  if(currentPage==="dictaphone")renderRecordings();
  if(currentPage==="calls")renderCalls();
  $("dirty").textContent = dirty ? t("ui.unsaved_changes") : t("ui.configuration_loaded");
});
window.addEventListener("beforeunload",event=>{if(dirty){event.preventDefault();event.returnValue="";}});
(async () => {
  try { await setupLanguage(lang => api("/api/settings", {language: lang}, "PUT")) }
  catch (error) { console.error("i18n failed", error) }
  await guarded(async()=>{
  capabilities=await api("/api/capabilities");
  presetCatalog=await api("/api/presets");
  await load();
  ensurePageSave();await loadVoiceModels();
  if(["workspace","voice","dictaphone","calls","settings"].includes(location.hash.slice(1)))showPage(location.hash.slice(1));
  const stream=new EventSource("/api/events");
  stream.onmessage=event=>{
    const data=JSON.parse(event.data);
    if(data.type==="raw" && data.pressed) {rawSignal=data.signature;$("raw-signal").textContent=rawSignal;}
    if(data.type==="control") inputFeedback(data);
    if(data.type==="voice")updateVoice(data);
    if(data.type==="dictaphone")updateDictaphone(data);
    if(data.type==="call")updateCallrec(data);
    if(data.type==="recordings_changed")guarded(loadRecordings)();
    if(data.type==="calls_changed")guarded(loadCalls)();
    if(data.type==="state_changed" || data.type==="device")scheduleRefresh();
    if(data.type==="error" || data.type==="notice")notice(data.message);
    // Keep transcripts out of the event log.
    if(data.type!=="voice") {eventLines.unshift(JSON.stringify(data));eventLines.length=Math.min(eventLines.length,40);$("events").textContent=eventLines.join("\n");}
  };
  stream.onerror=()=>{$("connection").textContent=t("ui.connection_lost");};
  stream.onopen=()=>scheduleRefresh();
})();
})();
