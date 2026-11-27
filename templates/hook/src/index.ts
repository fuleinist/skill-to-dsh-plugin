import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-session'

export const name = '{{name}}'

export function apply(ctx: Context): void {
  ctx.on('session/created', () => {
    // {{todo_body}}
    console.log('[{{name}}] session created')
  })
}