// Interface language comes from the application settings; catalogs are the same
// JSON files the daemon reads, so wording has a single source.
const english = {};
let patterns = {zh: [], en: [], ru: []};

let language = "ru";
let catalog = {};
export let ready = false;
let bySource = new Map();
let persist = null;
const originals = new WeakMap();

async function getJson(url) {
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok) throw new Error(`HTTP ${response.status} for ${url}`);
  return response.json();
}

async function loadLanguage(next) {
  const nextCatalog = await getJson(`/locales/${next}.json`);
  const nextEnglish = next === "en" ? nextCatalog : await getJson("/locales/en.json");
  const zh = await getJson("/locales/zh.json");
  language = next;
  catalog = nextCatalog;
  Object.keys(english).forEach((key) => delete english[key]);
  Object.assign(english, nextEnglish);
  bySource = new Map(Object.entries(zh).map(([key, text]) => [text, key]));
}

export function t(key, params) {
  let value = catalog[key] ?? english[key] ?? key;
  if (params) {
    value = value.replace(/\{([a-z][a-z0-9_]*)\}/g, (match, name) =>
      Object.prototype.hasOwnProperty.call(params, name) ? String(params[name]) : match);
  }
  return value;
}

function translated(source) {
  if (language === "zh") return source;
  const key = bySource.get(source);
  if (key && catalog[key]) return catalog[key];
  if (key && english[key]) return english[key];
  for (const [pattern, replacement] of patterns[language] || []) {
    if (pattern.test(source)) return source.replace(pattern, replacement);
  }
  return source;
}

function applyStatic() {
  for (const element of document.querySelectorAll("[data-i18n]")) {
    const key = element.getAttribute("data-i18n");
    if (!key) continue;
    if (element.children.length === 0) element.textContent = t(key);
  }
  for (const element of document.querySelectorAll("[data-i18n-placeholder]")) {
    element.setAttribute("placeholder", t(element.getAttribute("data-i18n-placeholder")));
  }
  for (const element of document.querySelectorAll("[data-i18n-aria-label]")) {
    element.setAttribute("aria-label", t(element.getAttribute("data-i18n-aria-label")));
  }
  for (const element of document.querySelectorAll("[data-i18n-title]")) {
    element.setAttribute("title", t(element.getAttribute("data-i18n-title")));
  }
}

export function translateUI() {
  document.documentElement.lang = language === "zh" ? "zh-CN" : language;
  applyStatic();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const text = walker.currentNode;
    if (text.parentElement?.closest("script,style,textarea,pre,code,#profile,.combo-preview,#mapping-label,[data-summary]")) continue;
    const previous = originals.get(text), value = text.textContent;
    const original = previous && (value === previous.original || value === previous.translated) ? previous.original : value;
    const result = translated(original.trim());
    const next = value.replace(value.trim(), result);
    originals.set(text, {original, translated: next});
    if (value !== next) text.textContent = next;
  }
  for (const element of document.querySelectorAll("[placeholder],[aria-label]")) {
    for (const attr of ["placeholder", "aria-label"]) {
      const value = element.getAttribute(attr);
      if (!value) continue;
      const key = "i18n" + attr.replaceAll("-", ""), source = element.dataset[key] || value;
      element.dataset[key] = source;
      const next = translated(source);
      if (value !== next) element.setAttribute(attr, next);
    }
  }
}

export async function setupLanguage(writeLanguage) {
  persist = writeLanguage || null;
  try {
    const table = await getJson("/locales/patterns.json");
    patterns = Object.fromEntries(Object.entries(table).map(([code, items]) =>
      [code, items.map(([source, replacement]) => [new RegExp(source), replacement])]));
    const settings = await getJson("/api/settings");
    await loadLanguage(settings.language || "ru");
  } catch (error) {
    language = "ru";
  }
  const picker = document.getElementById("language");
  if (picker) {
    picker.value = language;
    picker.onchange = async () => {
      const next = picker.value;
      try {
        if (persist) await persist(next);
        await loadLanguage(next);
      } catch (error) {
        picker.value = language;
        return;
      }
      translateUI();
      document.dispatchEvent(new CustomEvent("vibetool:language"));
    };
  }
  ready = true;
  translateUI();
}
