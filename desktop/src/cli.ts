export type Options = {
  hidden: boolean
  open: boolean
  version: boolean
  help: boolean
}

export type ParseResult = { ok: true; options: Options } | { ok: false; error: string }

export const USAGE = "Usage: vibetool-desktop [--hidden] [--open] [--version] [--help]"

export function parseArgs(argv: string[]): ParseResult {
  const options: Options = { hidden: false, open: false, version: false, help: false }
  for (const argument of argv) {
    switch (argument) {
      case "--hidden":
        options.hidden = true
        break
      case "--open":
        options.open = true
        break
      case "--version":
        options.version = true
        break
      case "--help":
        options.help = true
        break
      default:
        return { ok: false, error: `Unknown argument: ${argument}` }
    }
  }
  return { ok: true, options }
}
