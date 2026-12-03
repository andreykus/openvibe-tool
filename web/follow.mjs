import {t} from "/i18n.mjs";
import {node,button,option} from "/editors.mjs";

export function followEditor({getConfig,getProfile,changed,api,guarded,installCli}) {
  const $=id=>document.getElementById(id);
  let openWindows=[];
  const settings=()=>getConfig().auto_follow;
  function profiles(select,value) {
    for(const [id,profile] of Object.entries(getConfig().profiles))option(select,id,profile.name);
    select.value=value;
  }
  function render() {
    const follow=settings();
    $("follow-enabled").checked=follow.enabled;
    $("follow-default").replaceChildren();profiles($("follow-default"),follow.default_profile);
    $("follow-default-layer").value=String(follow.default_layer);
    $("follow-rules").replaceChildren();
    follow.rules.forEach((rule,index)=>{
      const card=node("article","follow-rule"),head=node("div","card-heading"),fields=node("div","form-grid");
      head.append(node("strong","",String(index+1).padStart(2,"0")));
      const actions=node("div","follow-row-actions");
      for(const [label,offset] of [["↑",-1],["↓",1]]) {
        const move=button(label,()=>{[follow.rules[index],follow.rules[index+offset]]=[follow.rules[index+offset],follow.rules[index]];changed();render();},"subtle");
        move.disabled=index+offset<0||index+offset>=follow.rules.length;
        move.setAttribute("aria-label",offset<0?t("ui.move_rule_up"):t("ui.move_rule_down"));actions.append(move);
      }
      actions.append(button(t("ui.delete_2"),()=>{follow.rules.splice(index,1);changed();render();},"subtle danger"));head.append(actions);card.append(head);
      const field=(label,control)=>{const wrapper=node("label");wrapper.append(node("span","",label),control);fields.append(wrapper);};
      for(const [key,label] of [["name",t("ui.application_name")],["wm_class",t("ui.window_class")],["title",t("ui.title_contains")],["role",t("ui.window_role_optional")]]) {
        const input=node("input");input.value=rule[key];input.maxLength=512;input.dataset.ruleField=key;
        input.oninput=()=>{rule[key]=input.value;changed();};field(label,input);
      }
      const profile=node("select");profiles(profile,rule.profile);profile.dataset.ruleField="profile";
      profile.onchange=()=>{rule.profile=profile.value;changed();};field(t("ui.profile"),profile);
      const layer=node("select");for(let i=0;i<4;i++)option(layer,String(i),"Layer "+i);
      layer.value=String(rule.layer);layer.onchange=()=>{rule.layer=Number(layer.value);changed();};field(t("ui.layer"),layer);
      card.append(fields);$("follow-rules").append(card);
    });
    $("follow-empty").hidden=follow.rules.length>0;
  }
  function addRule(window={}) {
    const follow=settings();if(follow.rules.length>=64)throw new Error(t("err.ui.rules_limit"));
    follow.rules.push({id:"app-"+Date.now().toString(36)+"-"+follow.rules.length,
      name:window.title || t("ui.app"),wm_class:window.wm_class || "",title:"",role:window.role || "",
      profile:getProfile(),layer:0});changed();render();
  }
  $("follow-enabled").onchange=()=>{settings().enabled=$("follow-enabled").checked;changed();};
  $("follow-default").onchange=()=>{settings().default_profile=$("follow-default").value;changed();};
  $("follow-default-layer").onchange=()=>{settings().default_layer=Number($("follow-default-layer").value);changed();};
  $("follow-add").onclick=guarded(()=>addRule());
  $("follow-refresh").onclick=guarded(async()=>{
    openWindows=(await api("/api/windows")).windows;
    $("follow-window").replaceChildren();option($("follow-window"),"",t("ui.select_an_open_application_window"));
    openWindows.forEach((window,index)=>option($("follow-window"),String(index),`${window.title || window.wm_class} · ${window.wm_class}`));
  });
  $("follow-bind").onclick=guarded(()=>{
    const value=$("follow-window").value;
    if(value===""||!openWindows[Number(value)])throw new Error(t("err.ui.select_window"));
    addRule(openWindows[Number(value)]);
  });
  $("follow-cli").onclick=guarded(()=>{installCli();render();});
  for(const tool of ["codex","claude","opencode","opencode-desktop"])$("launch-"+tool).onclick=guarded(()=>api("/api/cli/launch",{tool}));
  function status(state,capabilities) {
    const follow=state.auto_follow;
    $("follow-status").textContent=follow?.enabled?(follow.error || (follow.rule?t("ui.application_profile_active"):t("ui.default_profile_active"))):t("ui.off");
    $("follow-current").textContent=follow?.window?.title || t("ui.updates_when_the_focused_application_changes");
    $("follow-enabled").disabled=!capabilities.auto_follow?.available&&!settings().enabled;
    $("follow-availability").textContent=capabilities.auto_follow?.reason || "";
  }
  return {render,status};
}
