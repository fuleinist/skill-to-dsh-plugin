# DSH plugin forms

Five forms, each with a source path in the DSH checkout. Audit baseline `dsh-v0.2.3-alpha.2` at commit `4b399c39a6`.

## 1. Bundle

`package.json` declares `dsh.bundle.patch`. The patch file holds one `insert` list.

```yaml
- insert:
    - id: <slug>
      name: '<package-name>'
```

Source: `packages/experimental/badge-skill-bundle/package.json` and its `cordis.patch.yml`.

A bundle needs a `dsh web` restart. A `--patch` overlay does not.

## 2. Tool

```ts
import { defineTool } from '@deepseek-ai/dsh-tools'

const tool = defineTool({
  name: 'scan_pdf',
  description: 'One sentence that says when to call it.',
  parameters: { input: { type: 'string', required: true, description: 'pdf path' } },
  output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
  async execute({ input }) { return input },
})
```

Register it with `ctx.tools.register(tool)` inside `apply`, and declare `inject = ['tools']`.

Source: `packages/core/tools/src/schema.ts:555`.

## 3. Skill provider

```ts
export const inject = ['skills']

export function apply(ctx: Context): void {
  ctx.skills.registerProvider(() => provider)
}
```

The provider returns `SkillCandidate` objects with `name`, `description`, `invocation`, `provider`, `source`, `resourceBase`, `rank`, and `locator`. Read the body from a package asset in `get()`.

Source: `packages/experimental/skill-badge/src/index.ts`.

## 4. Slash command

```ts
ctx.commands.register({
  name: 'audit',
  description: 'Run the audit.',
  async handler(invocation) { return { kind: 'success', text: invocation.rawInput } },
})
```

Declare `inject = ['commands']`. The handler returns `{ kind: 'success', text }` or `{ kind: 'error', text }`.

The `ctx.commands` property arrives through the module augmentation of `@deepseek-ai/dsh-commands`. Import a type from that package, or TypeScript reports `Property 'commands' does not exist on type 'Context'`.

Source: `packages/interaction/commands/src/index.ts:95,285` and `src/types.ts:34`.

## 5. Event hook

```ts
export const inject = []

export function apply(ctx: Context): void {
  ctx.on('session/created', () => { /* work */ })
}
```

`@deepseek-ai/dsh-session` declares `session/created`. Import a type from that package, or TypeScript rejects the event name.

An existing Claude Code `hooks.json` needs no new code. Mount `@deepseek-ai/dsh-hooks-claude-code`, which maps SessionStart, prompt and tool pre and post, Stop, and subagent start and stop onto DSH seams.

Source: `packages/core/session/src/index.ts:49` and `packages/experimental/hooks-claude-code/src/index.ts`.

## Out of scope

The client form (`dsh.client` plus `exports["./client"]`) adds a browser half. This skill does not build it. See `packages/client/ui-skill`.