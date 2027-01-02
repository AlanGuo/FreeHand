# FreeHand 个人版维护记录

适用于 [AlanGuo/FreeHand 的 personal 分支](https://github.com/AlanGuo/FreeHand/tree/personal) 和 macOS 交互式 CLI。
个人版保留默认模式的模型指令和工具。Plan 和 Side 都限制项目写入，只有 Plan 添加规划指令。

**Freehand v0.2.2 · personal v33（上游 `83a7733`）。**
已包含[官方 v0.2.2](https://github.com/microsoft/FreeHand/releases/tag/v0.2.2) 的发布提交 `3650ace` 和此后 22 个 main 提交。
启动横幅显示实际安装的个人版号。`freehand --version` 只显示上游版本。

## 功能与验证入口

| 功能 | 用法和预期行为 | 自动验证 |
| --- | --- | --- |
| 用户消息 | 普通消息和问答使用相同的背景，上下各留一行。问题与回答之间不加空行。用 `/theme auto` 重新探测背景，终端无响应时可手动选 light 或 dark | [终端主题](tests/test_terminal_theme.py) |
| 中文选区 | 拖选或单击起点，滚动后 Shift+单击终点，松开自动复制 | [选区](scripts/freehand-update/selection.py) |
| 推理等级 | 空闲时按 Shift+↑ / ↓，在当前模型支持的等级间切换 | [快捷键](scripts/freehand-update/check.py) |
| 方向键 | 空输入框按 ↑ 浏览历史或取回队列。编辑时 ↑/↓ 按屏幕行移动，支持中文自动折行 | [方向键测试](tests/test_arrows_personal.py) |
| 输入框复制 | 全屏模式下用鼠标选中草稿，松开即复制 | [复制](scripts/freehand-update/input_copy.py) |
| 滚动条 | 向上回看时显示低对比度滚动条，保留新消息提示，回到底部隐藏 | [滚动](scripts/freehand-update/scrollbar.py) |
| 图片预览 | Ctrl+V 粘贴截图或 Finder 图片文件。优先读取图片原件，缩略图与草稿之间留一行 | [预览](scripts/freehand-update/previews.py) |
| 公式 | 常见 LaTeX 公式转为可复制的 Unicode，支持跨行公式和结论框，未知命令保留原文 | [公式](scripts/freehand-update/formulas.py) |
| Plan | Shift+Tab 或 `/plan` 手动切换。底栏常驻 Plan，菜单、帮助和临时提示均保留标识 | [交互与权限](tests/test_plan_personal.py) |
| Side | 主任务运行时用 `/side 问题` 开启独立对话，Alt+S 切换焦点 | [分屏测试](tests/test_side_personal.py) |
| 消息排队 | 忙时 Tab 排队，空输入框按 ↑ 取回编辑 | [队列测试](tests/test_tab_personal.py) |
| 追加消息 | 主会话流式输出时，服务端开始续答后，追问显示在续答前。新记录按相同顺序回放 | [时间轴](tests/test_steering.py) |
| Token 用量 | 底栏显示上一轮消耗，`/usage` 看明细，`/usage today` 看当天汇总 | [用量测试](tests/test_usage_personal.py) |
| 个人版号 | 启动横幅显示上游版本和个人构建号，升级日志另列提交号 | [横幅](tests/test_terminal.py) |

### 消息排队

主窗口工作时，Enter 追加到当前任务，Tab 将普通消息留到当前任务完成后单独发送。
多条 Tab 消息按顺序逐轮执行。主窗口与 Side 分开排队。空闲时 Tab 直接发送普通消息。
补全菜单打开时 Tab 仍用于补全。Tab 不执行斜杠命令和 Shell 命令。

输入框为空时，按 ↑ 取回队尾消息，编辑期间原稿不会发送。改好后按 Tab 重新排队。
中断或失败时，未发送的消息退回输入框，排在正在输入的草稿前。队列只保存在当前进程内。

### Token 用量

- 底栏显示上一轮的未缓存输入 `↑`、输出 `↓` 和缓存命中率。输出包含推理，不另加一次。
  屏幕较窄时优先保留模式和上下文信息。未缓存输入至少 50,000 且命中率低于 50% 时突出显示命中率。
- 在 Main 或 Side 输入 `/usage` 查看所在会话的最近一轮、会话累计和最近 8 个有用量记录的请求。
  一轮从用户发起新任务算起，包括后续工具调用和中途追加的消息。同一请求的流式续答合并计数，累加各段用量。
- `/usage today` 按本机日期汇总所有仍保留日志的主会话和 Side。分叉复制的相同用量记录只计一次。
  清空 Side 后不再计入其已删除的记录。未写入会话日志的调用（如自动标题）不在统计内。
- 监控读取本地日志，不发起模型请求。缓存命中率按缓存输入除以总输入计算。数据不代表套餐扣费。

### 跨屏选区

开启 `/mouse on` 后，在回复区单击一个字，滚动到目标位置，按住 Shift 单击或拖动来调整终点。
起点和终点都包含在复制内容中。普通单击重设起点。主窗口和 Side 分别保留起点，全文重排时清除。
终端需要把带 Shift 的鼠标事件传给 FreeHand。如果终端接管了该组合键，将使用终端自身的选区行为。

### Side 分屏对话

在 macOS 全屏 CLI 的主会话发出第一条消息后，即使主任务仍在运行，也可以打开 Side。

| 操作 | 行为 |
| --- | --- |
| `/side` 或 `/side 问题` | 新建或恢复当前主会话的 Side 并聚焦，可同时提问 |
| Alt+S | 打开或切换焦点。宽度不足 96 列时一次显示一侧，恢复宽度后重新分屏 |
| 左键拖动分隔线 | 拖动时裁剪可见行，松开后重新换行。每侧至少 40 列。双击恢复平分。隐藏再打开保留比例，重启后重置 |
| 点击对话或输入框 | 切换焦点。两侧的草稿、选区、滚动位置和上下文用量各自独立 |
| Esc | Side 运行中停止该侧回答。空闲且输入为空时隐藏，重开后可继续讨论 |
| `/side sync` | Side 空闲时手动引入主会话新增的文字和工具活动。不会自动请求模型 |
| `/side close` | 停止并关闭分屏，保留 Side 历史 |
| `/side clear` | 关闭并删除当前主会话的 Side 历史。分屏未打开时也可执行，下次打开从当前主会话重新取快照 |

每个主会话的 Side 单独保存在本地会话目录的 `.state/side/`。退出或切换主会话时关闭分屏。
恢复同一主会话后，输入 `/side` 继续讨论。不会自动展开分屏、发送消息或恢复未发送的草稿。
首次打开时继承主会话已有的上下文、模型和推理等级。尚未写入历史的流式片段不在快照内。
后续讨论不会写回主会话。Side 独立消耗模型额度。恢复时沿用 Side 已保存的配置和同步位置。
主会话压缩或改写历史后，同步可能重新引入整段可见文本。更新后的图片请直接附在 Side 问题中。
Side 的 Bash 限制项目和主会话目录写入。两侧仍读取同一份工作区文件，外部服务和用户钩子不受此限制。
验证见[分屏测试](tests/test_side_personal.py)及[安装自检](scripts/freehand-update/side.py)。

### 使用边界

- **图片**　Ghostty 和 Rex 可用 Kitty 图形协议。Orca 取决于终端能力及配置。
  不支持该协议时使用字符预览。Cmd+V 由终端处理文本。Finder 文件引用另有[剪贴板测试](tests/test_tui.py)。
- **公式**　支持常见符号、分数、根式、上下标和对齐行。无法完整表示的下标会显示为 `R_5D` 等文本。
  分数指数如 `x^{20/n}` 显示为 x⁽²⁰⁄ⁿ⁾。没有对应上标的字符保留在括号中，例如 x^(α+1)。
  独立成行的 `\boxed{…}` 会按终端宽度换行并加框，选中复制时只取内容。行内显示为 `【…】`。
  支持直接书写或放在常见公式定界符中。代码示例保留原文。CLI 不提供完整 TeX 排版。
- **Plan**　模型先查项目，关键需求仍不清楚时可直接提问。自然语言回答即可。
  模型用独立成行的 `<proposed_plan>` 和 `</proposed_plan>` 包住最终方案时，CLI 显示计划卡片。
  没有执行菜单。聊天内容不会解除只读。确认后先手动切回 Agent，再发送执行请求。重启默认回到 Agent。
- **只读范围**　macOS `sandbox-exec` 限制模型的 Bash 及子进程写入 Git 根目录，非 Git 项目则保护工作目录。
  项目内的缓存同样只读。项目外的临时文件、外部服务、已有进程、钩子和手动 `!` 命令不在保护范围内。

## 兼容性记录

| 上游基线 | 个人版 | 合并与验证结果 |
| --- | --- | --- |
| 0.1.5 开发线 | v1–v7 | 历史构建。v6 的界面改动在合入上游前通过 127 项测试，没有逐版完整测试记录 |
| v0.1.6 发布提交 `e4bfb39` | v8 `0e7ab3a` | 发布提交已在分支历史中。已安装包六组自检全部通过 |
| v0.1.6 后的 main `deb5893` | v8 加 4 个上游提交 | 仅在临时副本试合并。无文本冲突，六组自检和 158 项定向测试通过，未安装 |
| v0.1.6 后的 main `7baf3e5` | v11 | 已解决两处文件冲突。非编辑安装包通过七组自检和 294 项定向测试 |
| v0.1.6 后的 main `e8dfbed` | v17 | 合并后通过七组自检和 320 项定向测试，6 项跳过 |
| v0.2.0 后的 main `6812004` | v26 | 解决 `ui.py` 的导入冲突，同时保留更新提醒和用量监控。上游模型切换排队在 control 层，CLI 仍由 Tab 排队。346 项定向测试及七组个人版自检通过 |
| v0.2.1 后的 main `ca4b4ec` | v28 | 解决终端选区、问答与更新机制三处文件冲突。382 项定向测试和七组个人版自检通过 |
| v0.2.2 后的 main `83a7733` | v30 | 四个文件的冲突已解决。定向回归 676 项通过、2 项跳过，七组自检通过。桌面端构建依赖和更新测试通过，npm 审计报告上游 js-yaml 的 GHSA-2xrw-5p2q-h55j |

v8 的六组自检指上表前六个脚本。v10 起另加 Side 自检。其中 `check.py` 还覆盖 Plan 的只读限制、卡片和底栏。
v8 的 158 项测试来自下方命令中的前六个测试文件。结果仅适用于表中提交和测试环境，
不代表对每个终端的真机验证，也不覆盖完整 Web 和桌面端。

## 个人版更新日志

构建号按 `b5486f9` 之后的第一父链提交数计算。普通提交、文档提交和上游合并各计一次。
重复安装同一提交不增号。一次升级可能跨过多个编号，表中的构建不一定都单独安装过。

| 个人版 | 提交 | 变化 |
| --- | --- | --- |
| v33 | 空闲刷新 | Main 和 Side 空闲时停止定时重绘，提示到期和暂停输入按需唤醒，仅在工作时播放动画 |
| v32 | 问答样式 | 与普通消息统一背景和外侧留白，问题保留引用竖线，下一行直接显示加粗回答 |
| v31 | 问答样式 | 已发送的问答恢复官方配色和紧凑排版，普通消息保留个人版留白和配色 |
| v30 | 上游 `83a7733` | 合入 0.2.2、问答卡片、终端链接和工具中途保存，保留 Finder 原图、分屏、Plan 和时间轴顺序 |
| v29 | 公式 | 支持分数指数和复合指数，无法完整上标时用括号表示指数范围 |
| v28 | 上游 `ca4b4ec` | 采用官方中文选区修复和问答解析，保留 Shift 扩选、草稿编辑、分屏和个人版升级流程 |
| v27 | 输入框方向键 | 草稿首尾不再切换历史。浏览历史时移动光标或修改文字会返回编辑模式 |
| v26 | 上游 `6812004` | 升级至 v0.2.0，保留所有个人版功能，已安装个人版的更新提醒指向 `freehand-update` |
| v25 | 上游 `faaeec5` | 合并上游异步主题探测和链接去重，保留个人版消息样式、tmux 探测和公式 |
| v24 | 消息样式 | 配套前景色和底色，增加留白，按提问记录区分引用和回答，增强自动主题探测 |
| v23 | 消息排队 | Tab 排队，↑ 取回编辑，中断或失败退回草稿 |
| v22 | 上游 `d1b0e38` | 合入上游 33 个提交，保留分屏、追问顺序及用量监控 |
| v21 | Token 用量 | 新增底栏、会话请求明细及按本地日期汇总的 Main 和 Side 用量 |
| v20 | Side 持久化 | 每个主会话保存一个 Side，关闭保留历史，`/side clear` 删除 |
| v19 | 跨屏选区 | 支持 Shift+单击和 Shift+拖动，从之前的起点向前或向后选择并复制 |
| v18 | Side | 拖动时保留原换行，松开后按最终宽度重排。回看历史时保持阅读位置 |
| v17 | 上游 `e8dfbed` | 保留 Finder 图片读取、Plan 和 Side 只读保护、追问顺序与可拖动分隔线 |
| v16 | `7790234` | 支持拖动分隔线和双击恢复平分 |
| v15 | 上游 `d9feaa6` | 合入会话快照相关修复 |
| v14 | 追加消息 | 修复流式追问在回答之后显示的问题。旧日志不回写 |
| v13 | 上游 `6c7f58f` | 合入上游 8 个提交，保留公式框 |
| v12 | 公式 | 新增 `\boxed{…}`，覆盖中英混排、窄屏重排、复制和行内显示 |
| v11 | 上游 `7baf3e5` | 合入上游 9 个提交，保留状态行、技能补全和个人版底栏 |
| v10 | `ad79cd2` | 新增独立的只读分屏会话、手动同步和安装自检 |
| v9 | 仅文档 | 新增中文维护记录和兼容性检查步骤，运行代码与 v8 相同 |
| v8 | `0e7ab3a` | 合入官方 v0.1.6 发布提交 `e4bfb39` |
| v7 | `489e8b0` | Plan 引导模型先探索项目，再就关键疑问直接提问 |
| v6 | `280274f` | 合入上游 `14444cb`，包含本地图片不完整时的对话回放修复 |
| v5 | `8a2db38` | Plan 移至推理等级后方，底栏空间不足时优先保留标识 |
| v4 | `402dc40` | Plan 移至上分隔线右端，取消额外空行 |
| v3 | `2fb0d89` | Plan 标识与输入框之间增加一行留白 |
| v2 | `c6cc263` | Plan 从底栏移至输入框上分隔线，避免被临时提示遮挡 |
| v1 | `f8e5608` | 启动横幅开始使用简短个人构建号 |

编号前已加入中文选区、推理等级、自动复制、滚动条、图片预览、Unicode 公式、
Plan 只读保护和计划卡片。相关提交可用 `git log --first-parent --oneline a5e3ebe..b5486f9` 查看。

## 上游冲突与功能退役

- **v30**　解决 `inputs.py`、`runtime/agent.py`、`tui.py`、`ui.py` 的冲突。Ctrl+V 和终端传入的空粘贴事件共用 Finder 原图读取和官方错误提示。
  将分屏焦点方法与问答选项索引分开，暂时收起的问题也不再和历史搜索共用草稿字段。
  保留 Plan 和 Side 的命令只读限制、官方命令启动失败清理、工具执行前保存，以及追问续答去重。

- **v28**　`tui.py` 改用官方 #952 的显示列换算和鼠标释放处理，删除个人版的行缓存和重复换算。
  保留 Shift 扩选与滚动条。答题时 Tab 和 Shift+Tab 切换问题，普通草稿仍用 Tab 排队、Shift+Tab 切换 Plan。
  `ui.py` 采用官方 #1153 的问答配对与等待计时，删除独立的题目缓存。全屏保留引用竖线、回答加粗和上下留白。
  `updates.py` 允许检查新版，带个人构建号的安装包只提示 `freehand-update`，不触发官方后台安装。

- **v11**　合并 `7baf3e5` 时，`tui.py` 和 `ui.py` 在导入、状态行、Plan 切换和退出清理处冲突。
  合并时保留技能补全、用户状态行和个人版的 Plan 常驻底栏。关闭时清理 Side 及状态行后台任务。

- **v0.1.6**　无需解决合并冲突。试合并 `deb5893` 时，双方都改过
  [runtime/agent.py](src/freehand/runtime/agent.py)。上游新增 `invalid_prompt` 不重试规则，
  个人版修改 Bash 启动参数，两处自动合并，重试和 Plan 测试通过。
- **已退役**　`8df4bfd` 移除五个独立补丁文件，改用分支合并。对应的功能和测试继续保留。
  v3、v4 的旧 Plan 布局已被 v5 取代。截至 v11，尚无因上游完全覆盖而删除的个人功能。
- **以后遇到重叠功能**　先用上表的测试对比官方行为，核对快捷键、终端支持和权限边界。
  完全覆盖时删除重复实现，保留必要的回归测试，记录上游提交、退役版本和用户可见变化。

## 升级和故障处理

官方 `freehand update` 不执行个人分支合并。个人版使用带连字符的 `freehand-update`。
首次安装见[安装说明](scripts/freehand-update/README.md)。日常运行 `freehand-update`，成功后重启 CLI。
[升级脚本](scripts/freehand-update/freehand-update) 在专用目录同步 fork，再合并微软的 **main**，
因此可能包含最新发布标签之后的提交。它先用 Python 3.12 和锁定依赖完成七组自检，
有新合并时推送到 fork 的 `personal`，最后安装本机工具。不会自动改写本文或运行完整定向测试。

**只检查兼容性时**，在独立副本中试合并，避免运行会推送和安装的升级命令。
以下示例检查上游开发线。复查官方发布版时可把 `upstream` 改成 `refs/tags/v0.2.2`。
合并失败时先查看 `git status`，不要继续测试带冲突标记的代码。

```sh
(
  set -e
  tmp=$(mktemp -d)
  echo "$tmp"
  git clone --branch personal --single-branch https://github.com/AlanGuo/FreeHand.git "$tmp/repo"
  cd "$tmp/repo"
  upstream=refs/heads/main
  git fetch --no-tags https://github.com/microsoft/FreeHand.git "$upstream"
  git rev-parse HEAD 'FETCH_HEAD^{commit}'
  git merge --no-commit --no-ff FETCH_HEAD
  uv sync --locked --python 3.12 --extra dev --no-editable
  for check in selection check input_copy scrollbar previews formulas side; do
    .venv/bin/python -IB "scripts/freehand-update/$check.py"
  done
  env -u NO_COLOR .venv/bin/python -m pytest -q tests/test_plan_personal.py tests/test_tui.py \
    tests/test_tui_fixes.py tests/test_terminal.py tests/test_terminal_theme.py tests/test_retry.py \
    tests/test_side_personal.py tests/test_terminal_safety.py tests/test_interactive.py tests/test_tui_details.py \
    tests/test_status_line_command.py tests/test_usercommands.py tests/test_inputs.py
)
```

| 现象 | 处理 |
| --- | --- |
| 更新目录有改动、分支错误或有未推送提交 | 先核对 `~/.local/share/freehand-personal/repo` 的状态和提交，保留本地工作 |
| 合并冲突或自检失败 | 脚本会中止未完成的合并。用独立副本复现并修复，验证后推送到 personal，再运行升级 |
| 推送成功但安装失败 | 对照升级日志和启动横幅，排除依赖或安装错误后重跑。远端可能已领先本机 |
| 升级后发现回归 | 记录最后可用提交、失败测试和复现条件。在独立副本修复或回退相关改动，避免重写共享分支历史 |

每次验证新上游版本后，在兼容性表追加上游提交、个人版基线、验证范围和结果，
注明是试合并还是已安装。若发生冲突或移除功能，同步更新对应记录。
