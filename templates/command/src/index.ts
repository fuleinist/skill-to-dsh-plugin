import type { Context } from '@deepseek-ai/cordis'
import type { CommandInvocation, CommandResult } from '@deepseek-ai/dsh-commands'

export const name = '{{name}}'
export const inject = ['commands']

export function apply(ctx: Context): void {
  ctx.commands.register({
    name: '{{command_name}}',
    description: '{{command_description}}',
    async handler(invocation: CommandInvocation): Promise<CommandResult> {
      // {{todo_body}}
      return { kind: 'success', text: invocation.rawInput }
    },
  })
}