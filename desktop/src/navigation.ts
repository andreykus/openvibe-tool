export const LOCAL_ORIGIN = "http://127.0.0.1:8765"

export type Navigation = "allow" | "external" | "block"

/** The window must never leave the local UI; links go to the system browser. */
export function classifyNavigation(rawUrl: string, origin = LOCAL_ORIGIN): Navigation {
  if (rawUrl === "about:blank") return "allow"
  let url: URL
  try {
    url = new URL(rawUrl)
  } catch {
    return "block"
  }
  if (url.origin === origin) return "allow"
  if (url.protocol === "http:" || url.protocol === "https:") return "external"
  return "block"
}

export function isAllowedNavigation(rawUrl: string, origin = LOCAL_ORIGIN): boolean {
  return classifyNavigation(rawUrl, origin) === "allow"
}
