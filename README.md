# 奥托作业台

本地作业工作台。Electron 外壳 + Element Plus 控制台，Python sidecar 负责浏览器自动化、模型与记忆。

当前进度：计划 1/3（地基）。账号、分区、CDP 真实输入、设置页与冒烟已可用；任务引擎与平台适配在计划 2/3。

![使用截图](docs/assets/screenshot.png)

## 下载

- GitHub Releases：https://github.com/Q-wind520/aotuo-desk-releases/releases
- Gitee Releases：https://gitee.com/q_wind520/aotuo-desk-releases/releases

源码仓库为私有；公开仓库只放安装包、更新日志与说明。

> 开源计划：当 release / issue 累计超过 100 个时，本项目将以 **GPLv3** 开源。

## 环境

- Node 20+
- Python 3.12

```bash
python3 -m venv .venv
.venv/bin/pip install -e backend[dev] keyring
npm install
```

## 运行

```bash
npm run dev        # Electron + 自动启动 Python sidecar
npm run build      # 构建到 out/
npm test           # Vitest + pytest
npm run smoke      # 启动中的 Electron 上做 CDP 真实点击冒烟
```

`npm run smoke` 需要一个已经启动的 Electron 实例（`npm run dev` 或 `electron .`），它会从 `~/.config/exam-console/DevToolsActivePort` 读取动态调试端口。

## 打包（Linux）

```bash
npm run build:sidecar   # PyInstaller 生成 backend/dist/exam-sidecar
npm run dist:linux      # electron-builder 生成 dist-app/*.AppImage
```

AppImage 会把 sidecar 放进 `resources/sidecar/exam-sidecar`，主进程优先使用它。

## 使用流程

1. **设置**：填 API 地址、Key、模型，保存。
2. **账号**：添加账号，在右侧浏览器里扫码登录平台。
3. **任务**：选账号、粘贴作业链接、选提交模式，点「开始」。
4. 右侧浏览器会打开作业页并自动作答；日志面板显示每题来源与置信度。
5. 选「答完确认」时，任务会停在 `awaiting_confirm`，点「确认交卷」才会提交；「全自动」直接交。

本地没有真实平台可测时，可用 `EXAM_CONSOLE_ADAPTER=qingline` 启动应用并配合 `backend/fixtures/qingline_exam.html` 演练完整流程。

## 布局

```
electron/       主进程：窗口、账号分区视图、sidecar 生命周期、CDP 端口
src/            Vue 3 + Element Plus 渲染进程
backend/app/    FastAPI sidecar：鉴权、SQLite 设置、CDP 客户端、keyring
scripts/        CDP 冒烟与 fixture
docs/superpowers/  设计与实现计划
```

## 安全

- sidecar 只监听 127.0.0.1，每个请求带一次性 token。
- API key 存系统 keyring，SQLite 只存非敏感设置。
- 账号数据在 `~/.config/exam-console/`，DB 文件 0600、目录 0700。
