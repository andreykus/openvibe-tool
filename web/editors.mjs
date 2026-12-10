import {t} from "/i18n.mjs";
import {actionName,clone,newAction,validShortcut,shortcutFromEvent,macroToCode,macroFromCode,validateActionDraft} from "/model.mjs";

export function node(tag,className,text) {
  const item=document.createElement(tag);
  if(className)item.className=className;
  if(text!==undefined)item.textContent=text;
  return item;
}
export function button(text,callback,className="") {
  const item=node("button",className,text);item.type="button";item.onclick=callback;return item;
}
export function option(select,value,text) {
  const item=node("option","",text);item.value=value;select.append(item);
}
function field(parent,title,element) {
  const label=node("label");label.append(node("span","",title),element);parent.append(label);return element;
}
function input(value,callback,type="text") {
  const item=node("input");item.type=type;item.value=value ?? "";
  item.onchange=()=>callback(type==="number"?Number(item.value):item.value);
  return item;
}
function select(value,options,callback) {
  const item=node("select");
  for(const [v,label] of options)option(item,v,label);
  item.value=value;item.onchange=()=>callback(item.value);return item;
}
const recorders=new Set();
export function stopRecorders() { for(const stop of [...recorders])stop(); }
export function recordShortcut(control,onResult,onError) {
  stopRecorders();
  control.classList.add("recording");const original=control.textContent;control.textContent=t("ui.recording_esc_to_cancel");
  let timeout;
  function finish() {
    clearTimeout(timeout);window.removeEventListener("keydown",capture,true);
    control.classList.remove("recording");control.textContent=original;recorders.delete(finish);
  }
  function capture(event) {
    event.preventDefault();event.stopImmediatePropagation();
    if(event.code==="Escape"){finish();return;}
    if(event.repeat)return;
    const value=shortcutFromEvent(event);
    if(value){finish();onResult(value);}
    else if(!/^(Control|Shift|Alt|Meta)/.test(event.code))onError(t("err.key_unsupported"));
  }
  window.addEventListener("keydown",capture,true);recorders.add(finish);
  timeout=setTimeout(finish,20000);
}

// A structured action editor shared by bindings, library items and macro steps.
export function actionFields(parent,action,onChange,context={}) {
  const stack=node("div","field-stack");parent.append(stack);
  const error=message=>context.notice?.(message);
  const commit=patch=>{const next={...clone(action),...patch};delete next.label;delete next.library_id;onChange(next);};
  if(action.type==="shortcut") {
    const row=node("div","field-row");
    const keys=input(action.keys,value=>{
      value=value.toUpperCase().trim();
      if(!validShortcut(value)){error(t("ui.invalid_shortcut_input"));keys.value=action.keys;return;}
      commit({keys:value});
    });
    keys.setAttribute("aria-label",t("ui.shortcut"));row.append(keys);
    const record=button(t("ui.record"),()=>recordShortcut(record,value=>commit({keys:value}),error));
    record.setAttribute("aria-label",t("ui.record_shortcut"));row.append(record);stack.append(row);
  } else if(["text","shell"].includes(action.type)) {
    const value=node("textarea");value.rows=3;value.value=action.value || "";
    value.onchange=()=>commit({value:value.value});
    field(stack,action.type==="text"?t("ui.text_to_enter"):t("ui.shell_command"),value);
  } else if(action.type==="website") {
    const url=input(action.url || "",url=>commit({url}));url.type="url";url.placeholder="https://example.com";
    field(stack,t("ui.website_url_http_https"),url);
  } else if(action.type==="application") {
    field(stack,t("ui.executable"),input(action.argv?.[0] || "",value=>commit({argv:[value,...(action.argv || []).slice(1)]})));
    const args=node("textarea");args.rows=2;args.placeholder=t("ui.one_argument_per_line_no_shell");args.value=(action.argv || []).slice(1).join("\n");
    args.onchange=()=>commit({argv:[action.argv?.[0] || "",...args.value.split("\n").filter(Boolean)]});
    field(stack,t("ui.arguments_one_per_line"),args);
    field(stack,t("ui.x11_window_class_optional"),input(action.wm_class || "",wm_class=>commit({wm_class})));
    stack.append(node("p","muted",t("ui.macro_steps_continue_after_the_launcher_exits_ad")));
  } else if(action.type==="exec") {
    const argv=node("textarea");argv.rows=3;argv.value=(action.argv || []).join("\n");
    argv.onchange=()=>commit({argv:argv.value.split("\n").filter(value=>value.trim())});
    field(stack,t("ui.exec_argv"),argv);
    const payload=node("textarea");payload.rows=3;payload.value=action.payload || "{}";
    payload.onchange=()=>commit({payload:payload.value});
    field(stack,t("ui.exec_payload"),payload);
    field(stack,t("ui.exec_timeout"),input(String(action.timeout_s ?? 5),value=>commit({timeout_s:Number(value)})));
  } else if(action.type==="scroll") {
    field(stack,t("ui.scroll_direction"),select(action.direction,[["up",t("ui.scroll_up")],["down",t("ui.scroll_down")]],direction=>commit({direction})));
  } else if(action.type==="volume") {
    field(stack,t("ui.volume_operation"),select(action.operation,[["up",t("ui.volume_up")],["down",t("ui.volume_down")],["mute",t("ui.toggle_mute")]],operation=>commit({operation})));
  } else if(["layer","momentary_layer"].includes(action.type)) {
    field(stack,t("ui.target_layer"),select(String(action.index),[0,1,2,3].map(i=>[String(i),"Layer "+i]),index=>commit({index:Number(index)})));
  } else if(action.type==="profile") {
    field(stack,t("ui.target_profile"),select(action.id,Object.entries(context.config.profiles).map(([id,p])=>[id,p.name]),id=>commit({id})));
  } else if(action.type==="dictaphone") {
    const stack=node("div","field-stack");
    stack.append(node("p","muted",t("ui.dictaphone_action_hint")));
    parent.append(stack);
  } else if(action.type==="callrec") {
    const stack=node("div","field-stack");
    stack.append(node("p","muted",t("ui.callrec_action_hint")));
    parent.append(stack);
  } else if(action.type==="voice") {
    const operations=[["ptt",t("ui.push_to_talk")],["confirm",t("ui.confirm_text")],["cancel",t("ui.cancel_transcription")]].filter(([op])=>op!=="ptt" || !context.rotation);
    field(stack,t("ui.voice_operation"),select(action.operation,operations,operation=>commit({operation})));
  } else if(action.type==="macro") {
    stack.append(node("p","muted",t("ui.macro_steps_sequential",{count:action.steps.length})));
    const preview=node("ol","macro-preview");
    for(const step of action.steps.slice(0,5))preview.append(node("li","","delay_ms" in step?t("ui.wait_ms",{ms:step.delay_ms}):step.keys || step.label || actionName(step.type)));
    stack.append(preview,button(t("ui.edit_macro_steps"),()=>context.editMacro?.(action)));
  } else if(action.type==="inherit") {
    stack.append(node("p","muted",t("ui.inherit_the_same_gesture_from_lower_layers_an_ex")));
  } else stack.append(node("p","muted",t("ui.no_action_is_assigned_to_this_gesture")));
  return stack;
}

export function macroEditor(parent,initial,onChange,context) {
  let steps=clone(initial), codeMode=false, recording=false, recordDelays=true,lastTime=null,codeText="";
  const root=node("div");parent.append(root);
  const announce=()=>onChange(clone(steps));
  const append=step=>{
    if(steps.length>=100){context.notice(t("err.ui.macro_limit"));return;}
    steps.push(step);announce();render();
  };
  let recordingHandler,finishRecording;
  function render() {
    root.replaceChildren();
    const tabs=node("div","macro-code-tabs");
    tabs.append(button(t("ui.visual"),()=>{
      if(codeMode) {
        try{steps=macroFromCode(codeText);announce();}
        catch(error){context.notice(error.message);return;}
      }
      codeMode=false;render();
    },!codeMode?"current":""),button("Code",()=>{codeText=macroToCode(steps);codeMode=true;render();},codeMode?"current":""));
    if(recording)for(const tab of tabs.children)tab.disabled=true;
    root.append(tabs);
    if(codeMode) {
      const code=node("textarea","code-editor");code.value=codeText;
      code.oninput=()=>{codeText=code.value;};
      root.append(code,node("p","muted",t("ui.macro_code_help")));
      root.append(button(t("ui.validate_apply_code"),()=>{
        try{steps=macroFromCode(codeText);announce();context.notice(t("msg.ui.macro_applied"));}
        catch(error){context.notice(error.message);}
      }));
      return;
    }
    const toolbar=node("div","macro-toolbar");
    const record=button(recording?t("ui.stop_recording"):t("ui.record_macro"),()=>{
      if(recording){finishRecording?.();return;}
      stopRecorders();recording=true;lastTime=null;render();
      finishRecording=()=>{
        recording=false;recorders.delete(finishRecording);
        window.removeEventListener("keydown",recordingHandler,true);render();
      };
      recordingHandler=event=>{
        event.preventDefault();event.stopImmediatePropagation();
        if(event.code==="Escape"){finishRecording();return;}
        if(event.repeat)return;
        const keys=shortcutFromEvent(event);if(!keys)return;
        const now=performance.now(),delay=lastTime===null?0:Math.min(30000,Math.round(now-lastTime));
        if(steps.length+(recordDelays&&delay>30?2:1)>100){finishRecording();context.notice(t("err.ui.macro_full"));return;}
        if(recordDelays&&delay>30)steps.push({delay_ms:delay});
        steps.push({type:"shortcut",keys});lastTime=now;announce();render();
      };
      window.addEventListener("keydown",recordingHandler,true);recorders.add(finishRecording);
    },recording?"record-button recording":"");
    toolbar.append(record);
    const timing=node("label","check"),checkbox=node("input");checkbox.type="checkbox";checkbox.checked=recordDelays;checkbox.onchange=()=>recordDelays=checkbox.checked;
    timing.append(checkbox,node("span","",t("ui.record_timing")));toolbar.append(timing,node("span","muted",t("ui.steps_of_100",{count:steps.length})));root.append(toolbar);
    if(recording)root.append(node("div","record-focus",t("ui.press_shortcuts_in_sequence_click_stop_or_press")));
    const list=node("div","macro-steps");root.append(list);
    if(!steps.length)list.append(node("p","empty-note",t("ui.no_steps_add_shortcuts_apps_or_delays_or_record")));
    steps.forEach((step,index)=>{
      const row=node("div","macro-step");row.append(node("span","step-number",String(index+1)));
      const editor=node("div");row.append(editor);
      if("delay_ms" in step) {
        const delay=input(step.delay_ms,value=>{
          if(!Number.isInteger(value)||value<0||value>30000){context.notice(t("err.ui.delay_range"));return;}
          steps[index]={delay_ms:value};announce();
        },"number");delay.min="0";delay.max="30000";field(editor,t("ui.delay_ms"),delay);
      } else {
        const options=["shortcut","application","website","text","volume","scroll","shell","layer","profile"].map(type=>[type,actionName(type)]);
        const kind=select(step.type,options,type=>{steps[index]=newAction(type);announce();render();});field(editor,t("ui.step_type"),kind);
        actionFields(editor,step,value=>{steps[index]=value;announce();render();},{...context,editMacro:undefined});
        if(step.type==="application" && context.library?.applications?.length) {
          const apps=select("",[["",t("ui.choose_from_app_library")],...context.library.applications.map(item=>[item.id,item.name])],id=>{
            const item=context.library.applications.find(item=>item.id===id);
            if(item){steps[index]={...clone(item.action),label:item.name,library_id:item.id};announce();render();}
          });editor.prepend(apps);
        }
      }
      const actions=node("div","step-controls");
      const move=direction=>{
        const target=index+direction;if(target<0||target>=steps.length)return;
        [steps[index],steps[target]]=[steps[target],steps[index]];announce();render();
      };
      const up=button("↑",()=>move(-1));up.disabled=index===0;up.setAttribute("aria-label",t("ui.move_up_step",{index:index+1}));
      const down=button("↓",()=>move(1));down.disabled=index===steps.length-1;down.setAttribute("aria-label",t("ui.move_down_step",{index:index+1}));
      const remove=button("×",()=>{steps.splice(index,1);announce();render();},"danger");remove.setAttribute("aria-label",t("ui.delete_step",{index:index+1}));
      actions.append(up,down,remove);row.append(actions);list.append(row);
    });
    const add=node("div","inline-actions");
    add.append(button(t("ui.add_shortcut_step"),()=>append({type:"shortcut",keys:"CTRL+C"})),button(t("ui.add_app_step"),()=>append({type:"application",argv:[""]})),button(t("ui.add_wait_step"),()=>append({delay_ms:500})));
    root.append(add);
    if(recording)for(const item of [...list.querySelectorAll("button,input,select,textarea"),...add.children])item.disabled=true;
  }
  render();
  return {getSteps:()=>{if(codeMode)steps=macroFromCode(codeText);validateActionDraft({type:"macro",steps});return clone(steps);}};
}
