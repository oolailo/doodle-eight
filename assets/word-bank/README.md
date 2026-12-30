# 数据库题库

V0.00053 起，正式题库只从服务器 reviews.db 的 words 表读取。word_aliases 保存别名，queue 保存审核队列。游戏端只缓存通过本机认证通道收到的题目。重启、发布代码和恢复服务均不得清空或用发布包覆盖数据。

1. 在后台提交并审核。审核通过后仍需单独发布。生产数据、别名、待审清单、导出文件和私钥不得进入 Git。测试使用自动生成的样例。
2. 发布前先备份并验证恢复。维护窗口内停止审核进程，在服务器数据库目录运行 python3 publish_bank.py 指定已通过的队列编号，先预览，再加 --apply。每类每档至少 12 道可用题。完成后重启审核进程并核对游戏同步题数。
3. 从密文恢复时用本机私钥在隔离目录解密并比对 SHA-256，执行 PRAGMA integrity_check，核对 words、word_aliases、queue、players、friendships、match_stats 和 relay_stats，验证两个游戏抽题后再替换。保留原数据库及 WAL，勿恢复设备授权。旧版本的审核程序会覆盖题库，禁止用它直接打开新库。

本地运行 python assets/word-bank/test_gate.py 和 python assets/word-bank/gate.py 检查发布包及数据文件。

## 猜猜我是谁

V0.00056 起图牌独立存放在 reviews.db 的 who_groups、who_cards、who_meta 三张表中。备份和恢复时连同原题库一起核对。不要将图牌清单和图片导出到仓库。首次迁移使用 deploy/desk/migrate_who.py 从指定的 V0.00055 提交和当时启用的题库生成，已经迁移过的数据库无需再运行。恢复时应从最新密文还原，切勿重新生成。

管理员在 /admin#who_cards 编辑图牌，在 /admin#who_categories 管理分类。修改后自动同步，进行中的对局沿用开局牌面。每个启用分类至少有 8 张启用牌才可抽取，以满足 8 人不重复。批量导入选择一个分类，使用 UTF-8 无表头的 CSV 或制表符分隔文本，每行一个牌名和可选图标，每次 1–100 张。重名或格式错误时整批不写入。单牌可上传 PNG、JPEG 或 WebP，浏览器生成缩略图后保存。

发布前运行 python deploy/desk/games/who/test_who.py，并用 python deploy/desk/test_admin.py <Chromium路径>、python deploy/desk/games/who/test_browser.py <Chromium路径> 验证管理和游戏页面。部署检查会比对可用牌总数和同步版本。
