import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import type { Context } from '@deepseek-ai/cordis'
import { BUNDLED_SKILL_RANK, type SkillCandidate, type SkillProvider } from '@deepseek-ai/dsh-skill'

const PROVIDER_NAME = '{{name}}'
const RESOURCE_BASE = { kind: 'directory', path: fileURLToPath(new URL('../assets/', import.meta.url)) } as const
const INVOCATION = { modelInvocable: true, userInvocable: true } as const

interface Entry {
  name: string
  description: string
  file: string
}

const entries: Entry[] = [
  {{skill_entries}}
]

const candidates: SkillCandidate[] = entries.map(entry => ({
  name: entry.name,
  description: entry.description,
  invocation: INVOCATION,
  provider: PROVIDER_NAME,
  source: 'bundled',
  resourceBase: RESOURCE_BASE,
  rank: BUNDLED_SKILL_RANK,
  locator: new URL(`../assets/skills/${entry.name}/SKILL.md`, import.meta.url),
}))

const provider: SkillProvider = {
  name: PROVIDER_NAME,
  list: () => Promise.resolve(candidates),
  async get(candidate) {
    const entry = entries.find(item => item.name === candidate.name)
    if (entry === undefined) throw new Error(`unknown skill ${candidate.name}`)
    const url = new URL(`../assets/skills/${entry.name}/SKILL.md`, import.meta.url)
    return { ...candidate, content: await readFile(url, 'utf8') }
  },
}

export const name = '{{name}}'
export const inject = ['skills']

export function apply(ctx: Context): void {
  ctx.skills.registerProvider(() => provider)
}