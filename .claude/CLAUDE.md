# AI服装设计大师课官网 · 长期维护规则

本仓库是 AI服装设计大师课正式官网的源代码。收到任何课程官网更新需求时，都要自动走完下面的完整流程，不需要用户重复说明。

## 一、基本信息

- 正式官网：https://course.lidesheng.art （访问根路径会 302 跳转到 `/course/`）
- 课程页源码：仓库内 `course/` 目录（主页面 `course/index.html`）
- GitHub 仓库：lidesheng-lab/-lidesheng-lab.github.io，发布分支 `main`
- 正式部署平台：腾讯云（中国大陆），通过 GitHub Actions 自动同步
- 最终发布平台始终以腾讯云国内正式站点为准，GitHub Pages（lidesheng.art/course/）不算上线

## 二、每次更新的完整流程（必须全部完成）

1. 修改仓库中对应的源代码。
2. 本地检查修改后的内容、视觉效果和功能：用 Playwright 分别截取电脑端（1440×900）和手机端（iPhone 13）。页面打开时会弹出开场影片 `<dialog>`，截图前要先关掉它。
3. 提交到 `main` 分支并推送。
4. 用 `gh run list` 检查 GitHub Actions：
   - `Deploy course to Tencent Cloud`（`.github/workflows/deploy-course-tencent.yml`）：`course/**` 有改动时自动触发，通过 SSH + rsync 同步到腾讯云服务器（覆盖前先备份到服务器的 `~/course-deploy-backups/`，从不删除文件），部署后自动核对正式官网是否已返回新的 `index.html`。服务器登录信息保存在 GitHub Secrets（`COURSE_TENCENT_HOST` / `COURSE_TENCENT_USER` / `COURSE_TENCENT_PASSWORD`），没配置时只给出警告、不部署。也可以用 `gh workflow run deploy-course-tencent.yml -f mode=check|dry-run|deploy` 手动执行（check 只读检查服务器）。
   - 绝对不要让用户在聊天里发送密码，密钥只由用户本人填写到 GitHub Secrets。
   - `Deploy to Tencent Cloud COS (mainland China)`（`deploy-cos.yml`）：未配置 COS 密钥时会跳过上传，但仍显示“成功”，必须看日志确认是否真的上传了。
   - **“success”或“skipped”不等于已上线**，一定要看日志并到正式官网核实。
5. 部署失败时主动排查并修复。
6. 必要时刷新 CDN 缓存（正式官网前面是腾讯云 EdgeOne；HTML 返回 `Cache-Control: no-cache`，图片和视频改了同名文件时需要刷新）。
7. 访问 https://course.lidesheng.art/course/ （加 `?v=时间戳`），确认改动确实生效（核对内容、`Last-Modified`、`ETag`），并检查电脑端和手机端的显示效果。
8. 不要只改完 GitHub 源代码就结束任务，必须确认正式官网实际更新成功；如果因为权限或密钥无法上线，要明确告诉用户卡在哪一步、需要用户做什么。

## 三、维护要求

- 优先保障中国大陆用户的访问速度和稳定性。
- 保留现有域名、DNS 解析、部署架构和网站功能。
- 未经允许，不得购买新服务或更换服务器。
- 不得把密钥、密码写进仓库。
- 部署前先比对线上 `course/index.html` 和仓库版本（`curl` 拉取后 diff）。服务器上曾经有过仓库里没有的修改（例如 og 分享链接改成 course.lidesheng.art、图片加 `loading="lazy"`），这些修改必须先合并进仓库，避免部署时覆盖、造成回退。

## 四、线上架构（2026-12-17 实测）

- course.lidesheng.art → 腾讯云 EdgeOne → 源站 nginx/1.24.0（Ubuntu 服务器），静态文件，对应仓库 `course/` 目录。
- lidesheng.art / www.lidesheng.art → EdgeOne，源站为 GitHub Pages。
- 云端会话的网络白名单中需要有 `course.lidesheng.art`，才能直接核实正式官网。
