# Manifest fields

`package.json` is the only manifest. There is no `dsh.plugin.json`.

| Field | Value | Why it matters |
|---|---|---|
| `name` | `dsh-plugin-<slug>` | Mount ids and patch entries must match it |
| `version` | `0.1.0` | A later bump changes the install target |
| `type` | `module` | The loader imports ESM |
| `main` | `lib/index.js` | A bundle install reads the built file, not `src/` |
| `types` | `lib/index.d.ts` | `tsc` with `declaration: true` writes it |
| `files` | `lib`, `assets`, `cordis.patch.yml` | A publish drops anything absent here |
| `dsh.bundle.patch` | `./cordis.patch.yml` | Joins the package to the profile as one layer |
| `engines.dsh` | `^<runtime version>` | A mismatch stops `dsh plugin add` |
| `peerDependencies` | `@deepseek-ai/cordis: ~<runtime version>` | A mismatch prints an `allow-version` hint |

## Compatibility

`dsh plugin add` reads `engines.dsh` and every `@deepseek-ai/*` peer range. An unsatisfied range stops the install and prints the exact command that would accept the risk. Read the ranges from `packages/boot/plugin-manager/src/types.ts:33`.

## Resolution

A plugin resolves `@deepseek-ai/*` imports in this order.

1. Its own directory.
2. The profile directory.
3. The flat closure at `$DSH_HOME/profiles/node_modules`.

An out-of-tree plugin sits outside all three. Node walks up from the plugin path and finds nothing. Create a `node_modules` link in the plugin directory that points at the flat closure. `scaffold_plugin.py` does this with a symlink, or a junction on Windows.

A bare `cordis` import never resolves, because the closure holds `@deepseek-ai/*` only.

## Type checking a plugin with no install

`tsconfig.json` maps the closure, so `tsc` sees the real types.

```json
{
  "compilerOptions": {
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "paths": { "@deepseek-ai/*": ["<closure>/@deepseek-ai/*"] },
    "typeRoots": ["<closure>/@types", "<checkout>/@types"],
    "types": ["node"]
  }
}
```

Two constraints, both measured.

- `module: NodeNext` rejects `moduleResolution: Bundler`. Use `ESNext` with `Bundler`.
- TypeScript 6 marks `baseUrl` deprecated, and TypeScript 7 rejects it. Use `paths` without it.

`@types/node` is absent from the closure. The `typeRoots` entry that names the checkout supplies it.