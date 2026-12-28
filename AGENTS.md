# 派对游戏分支与发布

日常开发从最新的 `dev` 拉出短期分支。下一次迭代从 `V0.00048` 开始，后续依次为 `V0.00049`、`V0.00050`。同一迭代可合入多个功能。

使用大写 V，点后固定五位，按整数序号补零。主版本保持 0。正式大版本上线后，必须等项目负责人明确确认，才能将整数位升至 1、2 等。不得自动进位或重置序号。

- 分支名用 `V0.00048/feature/room-search`、`V0.00048/fix/mobile-layout` 或 `V0.00048/chore/ci`。紧急修复从 `standable` 拉出 `V0.00048/hotfix/问题简述`，发布后合回开发线。
- 提交和 PR 标题用 `V0.00048 [功能名] 改动摘要`。发布标签使用相同版本前缀。游戏包 `deploy/release.json` 的 version 仍用整数序号（如 48），不使用浮点数。纯流程维护不改变游戏版本，保留历史版本名。
- 常规发布按 `dev → test → stage → gray → standable` 依次晋级。分别用于开发集成、测试、预发布、灰度候选和正式发布。验证通过后快进同一提交，不强推。分支本身不创建服务器或分配灰度流量。
- 发布前核对生产当前 SHA，将 `backup` 快进到该 SHA，保存上一版代码。初始 V46 为共同基线。数据库另做备份。`encrypted-backups` 专用于加密数据，不参与代码合并。
- 保留 `main` 及其历史。部署只取 GitHub 的 `standable`，不从工作区打包。先运行 `python deploy/production.py` 检查，再用 `python deploy/production.py --deploy <SSH目标> --identity <SSH密钥路径>` 发布。不要提交密钥和数据库。
- 每次发布后核对公网首页、游戏入口、后台权限和线上提交。回退时优先恢复上一版服务，在 Git 中用 revert 恢复并重新验证，保留历史。

提交前运行 `python deploy/desk/build_player.py`、`python deploy/desk/test_player.py`、`node deploy/desk/test_reconnect.cjs` 和 `node deploy/desk/test_mobile_awards.cjs`。题库变更另按 `assets/word-bank/README.md` 审核。
