import {t} from "./i18n.mjs";
export const controls = {top:"ui.voice_key", middle:"ui.middle_key", bottom:"ui.bottom_key", knob:"ui.knob_press", cw:"ui.clockwise", ccw:"ui.counterclockwise"};
const ACTION_TYPES = new Set(["none","inherit","shortcut","text","application","website","shell","volume","scroll","macro","layer","profile","momentary_layer","voice","dictaphone","callrec","exec"]);
export function actionName(type) {
  return ACTION_TYPES.has(type) ? t("ui.action_" + type) : t("ui.action_unknown");
}
export function clone(value) { return JSON.parse(JSON.stringify(value)); }
export function newAction(type) {
  switch(type) {
    case "shortcut": return {type, keys:"CTRL+C"};
    case "text": case "shell": return {type,value:""};
    case "website": return {type,url:"https://example.com"};
    case "application": return {type,argv:["/usr/bin/true"]};
    case "scroll": return {type,direction:"down"};
    case "volume": return {type,operation:"up"};
    case "macro": return {type,steps:[{type:"shortcut",keys:"CTRL+C"},{delay_ms:100}]};
    case "layer": case "momentary_layer": return {type,index:0};
    case "profile": return {type,id:"default"};
    case "voice": return {type,operation:"ptt"};
    case "dictaphone": return {type,operation:"toggle"};
    case "callrec": return {type,operation:"toggle"};
    default: return {type:"none"};
  }
}
export function setBinding(config, profile, layer, control, gesture, action) {
  const bindings = config.profiles[profile].layers[layer].bindings;
  bindings[control] ||= {};
  if (action === null) delete bindings[control][gesture];
  else {
    bindings[control][gesture] = clone(action);
    if (action.type === "momentary_layer" || action.type === "voice" || action.type === "dictaphone" || action.type === "callrec" || action.mode === "hold") {
      bindings[control] = {single:clone(action)};
    }
  }
}

export const keyGroups = {
  common:["ESC","TAB","ENTER","SPACE","BACKSPACE","DELETE","INSERT","HOME","END","PAGEUP","PAGEDOWN","UP","DOWN","LEFT","RIGHT","CTRL","SHIFT","ALT","SUPER"],
  chars:[..."ABCDEFGHIJKLMNOPQRSTUVWXYZ",..."1234567890","MINUS","EQUAL","LEFTBRACE","RIGHTBRACE","BACKSLASH","SEMICOLON","APOSTROPHE","GRAVE","COMMA","DOT","SLASH"],
  function:Array.from({length:24},(_,i)=>"F"+(i+1)).concat(["PRINTSCREEN","PAUSE","CAPSLOCK","NUMLOCK","SCROLLLOCK"]),
  numpad:Array.from({length:10},(_,i)=>"KP"+i).concat(["KPDOT","KPPLUS","KPMINUS","KPASTERISK","KPSLASH","KPENTER"]),
  media:["VOLUMEUP","VOLUMEDOWN","MUTE","PLAYPAUSE","NEXTSONG","PREVIOUSSONG","BTN_LEFT","BTN_RIGHT","BTN_MIDDLE"],
};
export const allKeys = new Set(Object.values(keyGroups).flat().concat(["RIGHTCTRL","RIGHTSHIFT","RIGHTALT","META"]));
export function validShortcut(value) {
  if(typeof value!=="string")return false;
  const parts=value.toUpperCase().split("+").map(s=>s.trim());
  return parts.length>0 && parts.length<=12 && parts.every(k=>allKeys.has(k)) && new Set(parts).size===parts.length;
}
export function validateActionDraft(action,macroStep=false) {
  if(!action || typeof action!=="object" || !ACTION_TYPES.has(action.type))throw new Error(t("err.ui.unknown_action"));
  const string=(value,label)=>{if(typeof value!=="string" || value.includes("\0"))throw new Error(t("err.field_invalid",{field:label}));};
  if(action.type==="shortcut"){
    if(!validShortcut(action.keys))throw new Error(t("err.shortcut_invalid"));
    if(!["tap","hold"].includes(action.mode || "tap"))throw new Error(t("err.output_mode_invalid"));
    if(!Number.isInteger(action.repeat ?? 1) || (action.repeat ?? 1)<1 || (action.repeat ?? 1)>20)throw new Error(t("err.ui.repeat_range"));
    if(action.mode==="hold" && (macroStep || (action.repeat ?? 1)!==1))throw new Error(t("err.hold_not_supported"));
  }
  if(action.type==="website"){
    string(action.url,t("ui.website_address"));
    let url;try{url=new URL(action.url);}catch{throw new Error(t("err.url_invalid"));}
    if(!/^https?:\/\/[^/?#]/i.test(action.url) || !["http:","https:"].includes(url.protocol) || !url.hostname || /[\s\x00-\x1f\x7f\\]/.test(action.url) || action.url.length>8192)throw new Error(t("err.url_invalid"));
  }
  if(action.type==="application"){
    if(!Array.isArray(action.argv)||!action.argv.length||!action.argv[0]?.trim()||action.argv.length>128)throw new Error(t("err.app_invalid"));
    for(const arg of action.argv)string(arg,t("ui.app_args"));
  }
  if(["text","shell"].includes(action.type))string(action.value ?? "",t("ui.text_or_command"));
  if(["layer","momentary_layer"].includes(action.type)&&(!Number.isInteger(action.index)||action.index<0||action.index>3))throw new Error(t("ui.layer_range"));
  if(action.type==="profile")string(action.id,t("err.profile_invalid"));
  if(action.type==="dictaphone" && !["toggle","start","stop"].includes(action.operation || "toggle"))throw new Error(t("err.ui.dictaphone_operation"));
  if(action.type==="callrec" && !["toggle","start","stop"].includes(action.operation || "toggle"))throw new Error(t("err.ui.callrec_operation"));
  if(action.type==="exec"){
    if(!Array.isArray(action.argv)||!action.argv.length||action.argv.length>128)throw new Error(t("err.app_invalid"));
    for(const arg of action.argv)string(arg,t("ui.app_args"));
    if("payload" in action)string(action.payload,t("ui.exec_payload"));
    const timeout=action.timeout_s ?? 5;
    if(!Number.isInteger(timeout)||timeout<1||timeout>30)throw new Error(t("ui.exec_timeout"));
  }
  if(action.type==="scroll"&&!["up","down"].includes(action.direction))throw new Error(t("err.scroll_invalid"));
  if(action.type==="volume"&&!["up","down","mute"].includes(action.operation))throw new Error(t("err.volume_invalid"));
  if(action.type==="voice"&&!["ptt","confirm","cancel"].includes(action.operation))throw new Error(t("err.voice_invalid"));
  if(macroStep && ["macro","voice","dictaphone","callrec","momentary_layer","inherit"].includes(action.type))throw new Error(t("ui.unsupported_macro_step"));
  if(action.type==="macro") {
    if(!Array.isArray(action.steps)||action.steps.length>100)throw new Error(t("err.ui.macro_limit"));
    for(const step of action.steps){
      if(step&&"delay_ms" in step){if(!Number.isInteger(step.delay_ms)||step.delay_ms<0||step.delay_ms>30000)throw new Error(t("err.ui.delay_range"));}
      else validateActionDraft(step,true);
    }
  }
  return action;
}
export function shortcutFromEvent(event) {
  const aliases={Escape:"ESC",Space:"SPACE",ArrowUp:"UP",ArrowDown:"DOWN",ArrowLeft:"LEFT",ArrowRight:"RIGHT",Backspace:"BACKSPACE",PageUp:"PAGEUP",PageDown:"PAGEDOWN",BracketLeft:"LEFTBRACE",BracketRight:"RIGHTBRACE",Backquote:"GRAVE",Quote:"APOSTROPHE",Period:"DOT",NumpadDecimal:"KPDOT",NumpadAdd:"KPPLUS",NumpadSubtract:"KPMINUS",NumpadMultiply:"KPASTERISK",NumpadDivide:"KPSLASH",NumpadEnter:"KPENTER"};
  if (/^(Control|Shift|Alt|Meta)/.test(event.code)) return null;
  const code=event.code.replace(/^Key/,"").replace(/^Digit/,"").replace(/^Numpad(\d)$/,"KP$1");
  const key=aliases[event.code] || code.toUpperCase();
  if (!allKeys.has(key)) return null;
  return [event.ctrlKey&&"CTRL",event.shiftKey&&"SHIFT",event.altKey&&"ALT",event.metaKey&&"SUPER",key].filter(Boolean).join("+");
}
export function actionLabel(action) {
  if (!action) return "—";
  if (action.label) return /^(preset|ui)\./.test(action.label) ? t(action.label) : action.label;
  switch(action.type) {
    case "none":return "×";
    case "inherit":return "▽";
    case "shortcut":return action.keys+(action.mode==="hold"?" ↓":action.repeat>1?" ×"+action.repeat:"");
    case "scroll":return t(action.direction==="up"?"ui.scroll_up":"ui.scroll_down");
    case "volume":return {up:"Vol +",down:"Vol −",mute:"Mute"}[action.operation];
    case "layer":return "TO("+action.index+")";
    case "momentary_layer":return "MO("+action.index+")";
    case "application":return (action.argv?.[0] || t("ui.label_1")).split("/").pop();
    case "macro":return "Macro · "+(action.steps?.length || 0);
    case "voice":return {ptt:t("ui.push_to_talk"),confirm:t("ui.confirm_text"),cancel:t("ui.cancel_transcription")}[action.operation];
    case "dictaphone":return t("ui.action_dictaphone");
    case "callrec":return t("ui.action_callrec");
    case "exec":return action.argv?.[0]?.split("/").pop() || t("ui.action_exec");
    case "profile":return action.id;
    case "text":return action.value || t("ui.label_text");
    case "website":return action.url || t("ui.website_label");
    case "shell":return "Shell";
    default:return "—";
  }
}
export function resolveBinding(config,profile,layer,control,gesture) {
  let action=config.profiles[profile].layers[layer].bindings[control]?.[gesture];
  while (action?.type==="inherit" && layer>0) action=config.profiles[profile].layers[--layer].bindings[control]?.[gesture];
  return action?.type==="inherit" ? {type:"none"} : action;
}
export function activeVoiceBinding(config) {
  const profile=config.active_profile, layer=config.active_layer;
  const bindings=config.profiles[profile].layers[layer].bindings.top || {};
  return Object.fromEntries(Object.keys(bindings).map(trigger=>[
    trigger,clone(resolveBinding(config,profile,layer,"top",trigger) || {type:"none"})
  ]));
}
export function ensureLibrary(config) { return config.library ||= {applications:[],macros:[]}; }
export function libraryUsage(config,id) {
  let count=0;
  const visit=action=>{if(action?.library_id===id)count++;action?.steps?.forEach(visit);};
  for(const p of Object.values(config.profiles))for(const l of p.layers)for(const b of Object.values(l.bindings))Object.values(b).forEach(visit);
  for(const item of config.library?.macros || [])item.action.steps.forEach(visit);
  return count;
}
export function saveLibraryItem(config,category,item) {
  const library=ensureLibrary(config), items=library[category];
  const index=items.findIndex(i=>i.id===item.id);
  if(index<0 && items.length>=16)throw new Error(t("err.library_limit"));
  if(!item.name.trim())throw new Error(t("err.action_name_required"));
  if(index<0)items.push(clone(item));else items[index]=clone(item);
  const replace=action=>{
    if(action?.library_id===item.id)Object.assign(action,clone(item.action),{label:item.name,library_id:item.id});
    else action?.steps?.forEach(replace);
  };
  for(const p of Object.values(config.profiles))for(const l of p.layers)for(const b of Object.values(l.bindings))Object.values(b).forEach(replace);
  for(const macro of library.macros)if(macro.id!==item.id)macro.action.steps.forEach(replace);
}
const qmkAliases={ENT:"ENTER",BSPC:"BACKSPACE",SPC:"SPACE",DEL:"DELETE",INS:"INSERT",PGUP:"PAGEUP",PGDN:"PAGEDOWN",LCTL:"CTRL",LSFT:"SHIFT",LALT:"ALT",LGUI:"SUPER"};
export function macroToCode(steps) {
  return steps.map(step=>{
    if("delay_ms" in step)return `wait_ms(${step.delay_ms});`;
    if(step.type==="shortcut" && !step.repeat && !step.mode) {
      const parts=step.keys.split("+");
      const mods={CTRL:"LCTL",SHIFT:"LSFT",ALT:"LALT",SUPER:"LGUI"};
      if(parts.slice(0,-1).every(p=>mods[p])) {
        let value="KC_"+parts.pop();
        for(const mod of parts.reverse())value=mods[mod]+"("+value+")";
        return "tap_code16("+value+");";
      }
    }
    return "VIBETOOL_ACTION("+JSON.stringify(step)+");";
  }).join("\n");
}
export function macroFromCode(source) {
  const steps=[];
  for (const line of source.split("\n")) {
    const value=line.trim();
    if(!value || value.startsWith("//"))continue;
    let match=value.match(/^wait_ms\((\d+)\);$/);
    if(match){const ms=Number(match[1]);if(ms>30000)throw new Error(t("err.delay_limit"));steps.push({delay_ms:ms});continue;}
    match=value.match(/^VIBETOOL_ACTION\((.*)\);$/);
    if(match) {
      const step=JSON.parse(match[1]);
      if(!step || typeof step!=="object" || Array.isArray(step) ||
        !["shortcut","application","website","text","volume","scroll","shell","layer","profile"].includes(step.type) ||
        step.mode==="hold")throw new Error(t("ui.unsupported_macro_step"));
      if(step.type==="shortcut" && !validShortcut(step.keys || ""))throw new Error(t("err.shortcut_invalid"));
      steps.push(step);continue;
    }
    match=value.match(/^tap_code16\((.*)\);$/);
    if(!match)throw new Error(t("err.macro_code_unknown",{code:value}));
    let key=match[1], mods=[];
    while(true) {
      const nested=key.match(/^(LCTL|LSFT|LALT|LGUI)\((.*)\)$/);
      if(!nested)break;
      mods.push(qmkAliases[nested[1]]);key=nested[2];
    }
    if(!/^KC_[A-Z0-9_]+$/.test(key))throw new Error(t("err.qmk_invalid"));
    const name=key.slice(3), keys=mods.concat(qmkAliases[name] || name).join("+");
    if(!validShortcut(keys))throw new Error(t("err.shortcut_unsupported_value",{keys}));
    steps.push({type:"shortcut",keys});
  }
  if(steps.length>100)throw new Error(t("err.ui.macro_limit"));
  validateActionDraft({type:"macro",steps});
  return steps;
}
export function addProfile(config, id, name, source) {
  if (!id || config.profiles[id]) throw new Error(t("err.profile_duplicate"));
  if (Object.keys(config.profiles).length >= 32) throw new Error(t("err.ui.profiles_limit"));
  config.profiles[id] = clone(config.profiles[source]);
  config.profiles[id].name = name;
}

// Rotation modes change only the two directions in the edited profile and layer.
export const rotationModes = {
  volume:{name:"ui.rotation_volume",cw:{type:"volume",operation:"up"},ccw:{type:"volume",operation:"down"}},
  "terminator-panes":{name:"ui.rotation_terminator",cw:{type:"shortcut",keys:"CTRL+SHIFT+N"},ccw:{type:"shortcut",keys:"CTRL+SHIFT+P"}},
  "terminal-tabs":{name:"ui.rotation_tabs",cw:{type:"shortcut",keys:"CTRL+PAGEDOWN"},ccw:{type:"shortcut",keys:"CTRL+PAGEUP"}}
};
export function setRotationMode(config,profile,layer,mode) {
  const pair=rotationModes[mode];
  if(!Object.hasOwn(rotationModes,mode))throw new Error(t("err.ui.rotation_unknown"));
  for(const control of ["cw","ccw"])setBinding(config,profile,layer,control,"single",pair[control]);
}
export function rotationModeFor(config,profile,layer) {
  return Object.keys(rotationModes).find(mode=>["cw","ccw"].every(control=>{
    const action=resolveBinding(config,profile,layer,control,"single"),expected=rotationModes[mode][control];
    return action?.type===expected.type && (action.type==="volume"?action.operation===expected.operation:
      action.keys===expected.keys && (action.mode || "tap")==="tap" && (action.repeat ?? 1)===1);
  })) || "custom";
}
