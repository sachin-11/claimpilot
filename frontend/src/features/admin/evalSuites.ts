/** What each evaluation suite is, in words a reader of the admin page can use. */
const SUITES: Record<string, { label: string; about: string }> = {
  golden: { label: 'Golden', about: '40 claims the system was tuned on, plus 5 attack claims' },
  hard: { label: 'Hard cases', about: 'Claims on the edge of each rule; failures here were fixed' },
  heldout: { label: 'Held-out', about: 'The hard situations with other patients, dates and amounts; never tuned on' },
  hard_scan: { label: 'Bad images', about: 'The hard claims as scan, fax or phone photo only' },
  rag: { label: 'RAG', about: 'Clause retrieval and answers' },
}

const CONFIGS: Record<string, string> = {
  synthetic_wording: 'generated wordings for 2 of the 3 policies',
  default: 'only the real POL-AS wording',
}

export function suiteLabel(suite: string): string {
  return SUITES[suite]?.label ?? suite
}

export function suiteAbout(suite: string): string {
  return SUITES[suite]?.about ?? ''
}

export function configLabel(config: string): string {
  return CONFIGS[config] ?? config
}
