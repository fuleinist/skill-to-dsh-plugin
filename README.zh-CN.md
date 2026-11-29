# skill-to-dsh-plugin

[English](README.md) | [简体中文](README.zh-CN.md)

<p align="center">
  <img src="assets/whale-girl-16bit.png" alt="16-bit 鲸鱼娘吉祥物" width="180">
</p>

将 Agent Skill 转换为 DeepSeek Harness (DSH) 插件。来源可以是本地目录、git 仓库、原始文件 URL、压缩归档包、npm 包、技能包（skill pack），或直接粘贴的文本。

本工具包会读取技能内容，将各项功能映射到 DSH 的扩展接入点，生成插件包，并验证 DSH 能够正常加载它。

本项目与 DeepSeek 无关。吉祥物为原创绘制，并非 DeepSeek 标志。

## 功能概览

1. **获取（Acquire）。** 将源内容复制到隔离目录（quarantine），并记录来源信息（provenance）和安全报告。
2. **盘点（Inventory）。** 将 `SKILL.md` 解析为 JSON，识别其中的脚本、参考文档、斜杠命令、钩子（hooks）、MCP 服务器、子代理（subagents）以及工具权限。
3. **对齐报告（Report parity）。** 为检测到的每项功能给出一个判定结果：`native`（原生支持）、`carried`（原样承载）、`rewired`（重新接线）、`emulated`（模拟实现）或 `dropped`（舍弃）。
4. **生成脚手架（Scaffold）。** 根据所选形态的模板写入插件包。
5. **验证（Validate）。** 针对本地安装的 DSH 运行六道验证门禁。

## 环境要求

- Python 3.11 及以上版本。辅助脚本仅使用标准库。
- 可用的 DSH 环境：`PATH` 中的 `dsh`、本地源码检出目录，或 `npx`。
- Node 与 pnpm，用于构建门禁。
- TypeScript。构建门禁会从 DSH 源码检出目录或 `PATH` 中查找。

## 安装

将本目录复制到你的技能根目录，然后按名称加载。

```bash
git clone https://github.com/fuleinist/skill-to-dsh-plugin.git \
  ~/.dsh/skills/skill-to-dsh-plugin
```

同一目录也可以直接作为 Hermes skill 使用：

```bash
git clone https://github.com/fuleinist/skill-to-dsh-plugin.git \
  "$HOME/AppData/Local/hermes/skills/autonomous-ai-agents/skill-to-dsh-plugin"
```

## 快速开始

```bash
SKILL_DIR="$HOME/.dsh/skills/skill-to-dsh-plugin"
WORK="$HOME/dsh-conversions/pdf-audit"

python "$SKILL_DIR/scripts/fetch_skill.py" <source> --out "$WORK/q"
python "$SKILL_DIR/scripts/inventory_skill.py" "$WORK/q/src" --out "$WORK/ir.json"
python "$SKILL_DIR/scripts/parity_report.py" "$WORK/ir.json" --out "$WORK/parity.json"
python "$SKILL_DIR/scripts/scaffold_plugin.py" "$WORK/ir.json" \
  --form tool --out "$WORK/plugin" --provenance "$WORK/q/provenance.json"
cp "$WORK/parity.json" "$WORK/plugin/parity.json"
python "$SKILL_DIR/scripts/validate_plugin.py" "$WORK/plugin"
```

在编写插件主体代码之前，请先阅读 `parity.md`，其中列出了每一项存在行为损失的功能。

## 插件形态

| 形态 | 适用场景 |
|---|---|
| `tool` | 源技能通过带类型约束的输入参数运行脚本。 |
| `command` | 源技能定义了斜杠命令。 |
| `hook` | 源技能响应会话事件。 |
| `bundled-skill` | 源技能将技能文本打包为单一单元分发。 |
| `pack` | 源内容包含两个或更多技能。 |

`client` 形态尚未实现。

## 验证门禁

| 门禁 | 验证内容 |
|---|---|
| A | 清单文件（manifest）包含所有必填字段。 |
| B | 补丁配置（patch）中包含该插件包名称。 |
| C | `tsc` 能成功构建 `lib/index.js`。 |
| D | `--dump-config --patch` 的输出中显示该插件 id。 |
| E | 启动后的 `dsh web` 能加载该插件且没有任何激活警告。 |
| F | 每条对齐判定均属于五种合法判定之一，且每条 `dropped` 记录都附有原因说明。 |

默认运行门禁 A、B、C、D 和 F。门禁 E 需要启动应用，因此需通过 `--gates E --wait 40` 单独运行。

如果本地未安装 DSH，校验器会以退出码 3 结束并输出 `unvalidated: no local DSH found`。请将其视为“尚未验证”，而不要视为通过。

## DSH 查找顺序

辅助脚本会按以下顺序依次查找 DSH：

1. `PATH` 中的 `dsh`。
2. `--checkout <path>`。
3. `$DSH_SOURCE`。
4. 当前工作目录及其父目录，随后是 `$DSH_HOME` 及其父目录。
5. `npx --yes @deepseek-ai/dsh`。

## 验证记录

于 2026-11-27 基于 `dsh-v0.2.3-alpha.2`（commit `4b399c39a6`）实测。

| 测试项 | 结果 |
|---|---|
| 单元测试 | 14 项通过 |
| 插件形态 | 5/5 种形态均成功构建并挂载 |
| 门禁 D | 5/5 种形态通过 |
| 门禁 E | 2/5 种形态通过，应用启动且无激活警告 |
| 外部样例（Foreign fixture） | 7 条对齐记录，形态为 `command` |
| 来源类型 | 已测本地目录、压缩归档包、标准输入（stdin）；Git、原始文件 URL 和 npm 需联网测试 |

## 安全性

请将来源不明的技能视为不可信输入。`fetch_skill.py` 会报告六种风险模式：将 `curl` 通过管道传给 shell、与 `eval` 相邻的 `base64 -d`、`rm -rf /`、读取 `~/.ssh` 或 `~/.aws`、环境变量外泄（env exfil），以及混淆代码块。

该扫描仅用于告警，并不能证明脚本安全。本工具包绝不会执行已获取的文件。

## 目录结构

```
SKILL.md                    the procedure an agent follows
references/                 source forms, parity map, plugin forms, manifest, gates
scripts/fetch_skill.py      source -> quarantine, provenance, safety
scripts/inventory_skill.py  SKILL.md -> IR JSON
scripts/parity_report.py    IR -> verdicts and form choice
scripts/scaffold_plugin.py  IR + form -> plugin package
scripts/validate_plugin.py  gates A to F
scripts/dsh_paths.py        DSH home, checkout, version, tsc lookup
templates/_shared/          manifest, patch, tsconfig template
templates/<form>/src/       the plugin body per form
assets/whale-girl-16bit.png the logo used at the top
assets/whale-girl.svg       an earlier hand-drawn variant
tests/                      unittest suite
```

## 测试

```bash
python -m unittest discover -s tests
```

## 吉祥物

顶部徽标为 `assets/whale-girl-16bit.png`，最初通过本地 Krea2 渲染生成，再经由 128 px 像素化与 24 色调色板处理而成。原始像素图保存在 `assets/whale-girl-16bit-128.png`。

该设计沿用社区的“大肥鱼”鲸鱼娘形象。原始角色版权归属 上善无形，采用 CC BY-NC-SA 4.0 许可协议。请将此文件视为非商业用途，并保留署名。

`assets/whale-girl.svg` 为较早期的手绘版本。作者已依据 CC0 1.0 协议将该文件献给公有领域。

这两个文件均非 DeepSeek 标志。本仓库与 DeepSeek 无关。

## 许可证

代码采用 MIT 许可证。吉祥物文件适用 `assets/LICENSE` 中的条款。
