import type { Context } from '@deepseek-ai/cordis'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = '{{name}}'
export const inject = ['tools']

const tool = defineTool({
  name: '{{tool_name}}',
  description: '{{tool_description}}',
  parameters: {
    input: { type: 'string', required: true, description: '{{input_description}}' },
  },
  output: {
    schema: { type: 'string' },
    render(_args, value) { return [{ type: 'text', text: value }] },
  },
  async execute({ input }) {
    // {{todo_body}}
    return input
  },
})

export function apply(ctx: Context): void {
  ctx.tools.register(tool)
}