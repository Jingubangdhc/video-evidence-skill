# video-evidence-skill (`evidence-video`)

用多条实拍视频混剪、真实网页/PDF 原件截图、统计数据或科学研究制作和核验中文知识视频的 Agent Skill。完整工作流见 [SKILL.md](./SKILL.md)。

## 目录结构

- `SKILL.md`：Skill 主入口与核心工作流规范
- `agents/openai.yaml`：Agent 描述元数据
- `assets/lens.js`：证据原件像素级批注跟随组件
- `references/`：剪辑节奏、证据查证、多素材混剪、数据约定与接线说明
- `scripts/`：工程初始化（`studio.py`）、抓图（`screen.cjs` / `pdfshot.py`）、选镜与混剪（`rushes.py` / `montage.py`）、实证清单校验（`cut.py`）、成片解码体检（`verify_media.py`）
- `roots.example.json`：本机依赖路径模板

## 本机安装与配置

1. 将本仓库放入你的 Skill 目录（例如 `~/.codex/skills/evidence-video` 或 `~/.agents/skills/evidence-video`）。
2. 复制 `roots.example.json` 为 `roots.json`，填入本机 `base`（通用 2D/3D 底座仓库路径）和 `companion`（可选扩展知识库路径）：
   ```json
   {
     "base": "/path/to/knowledge-video-2d3d-base",
     "companion": "/path/to/KNOWLEDGE-VIDEO-SKILL-V1"
   }
   ```
3. 运行自检确认依赖路径：
   ```bash
   python scripts/studio.py doctor
   ```

## 如何持续迭代更新本 Skill

- **新增剪辑/查证/渲染脚本**：放入 `scripts/`，同步在 `references/run.md` 补充调用命令。
- **新增制作方法或踩坑复盘**：按主题归位到 `references/` 对应文档（`edit.md` / `montage.md` / `sources.md` / `cut.md` / `library.md`）。
- **新增经验证的参考案例**：只记录方法与验证位置，不要把原片大视频或含私人路径的本地配置提交进仓库。
- **红线**：`roots.json` 含本机路径，已加入 `.gitignore`，严禁提交。
