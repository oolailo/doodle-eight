# 派对游戏分支与发布

日常开发从最新的 `dev` 拉出短期分支。沿用游戏包的整数版本，V46 之后的下一次功能迭代从 V47 开始。同一迭代可合入多个功能。

- 分支名用 `v47/feature/room-search`、`v47/fix/mobile-layout` 或 `v47/chore/ci`。紧急修复从 `standable` 拉出 `v47/hotfix/问题简述`，发布后合回开发线。
- 提交和 PR 标题用 `V47 [功能名] 改动摘要`。版本号与 `deploy/release.json` 的 version 对齐。纯流程维护不改变游戏版本。
- 常规发布按 `dev → test → stage → gray → standable` 依次晋级。分别用于开发集成、测试、预发布、灰度候选和正式发布。验证通过后快进同一提交，不强推。分支本身不创建服务器或分配灰度流量。
- 发布前核对生产当前 SHA，将 `backup` 快进到该 SHA，保存上一版代码。初始 V46 为共同基线。数据库另做备份。`encrypted-backups` 专用于加密数据，不参与代码合并。
- 保留 `main` 及其历史。部署只取 GitHub 的 `standable`，不从工作区打包。先运行 `python deploy/production.py` 检查，再用 `python deploy/production.py --deploy <SSH目标> --identity <SSH密钥路径>` 发布。不要提交密钥和数据库。
- 每次发布后核对公网首页、游戏入口、后台权限和线上提交。回退时优先恢复上一版服务，在 Git 中用 revert 恢复并重新验证，保留历史。

提交前运行 `python deploy/desk/build_player.py`、`python deploy/desk/test_player.py`、`node deploy/desk/test_reconnect.cjs` 和 `node deploy/desk/test_mobile_awards.cjs`。题库变更另按 `assets/word-bank/README.md` 审核。
