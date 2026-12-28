# 数据库题库

V0.00053 起，正式题库只从服务器 reviews.db 的 words 表读取。word_aliases 保存别名，queue 保存审核队列。游戏端只缓存通过本机认证通道收到的题目。重启、发布代码和恢复服务均不得清空或用发布包覆盖数据。

1. 在后台提交并审核。审核通过后仍需单独发布。生产数据、别名、待审清单、导出文件和私钥不得进入 Git。测试使用自动生成的样例。
2. 发布前先备份并验证恢复。维护窗口内停止审核进程，在服务器数据库目录运行 python3 publish_bank.py 指定已通过的队列编号，先预览，再加 --apply。每类每档至少 12 道可用题。完成后重启审核进程并核对游戏同步题数。
3. 从密文恢复时用本机私钥在隔离目录解密并比对 SHA-256，执行 PRAGMA integrity_check，核对 words、word_aliases、queue、players、friendships、match_stats 和 relay_stats，验证两个游戏抽题后再替换。保留原数据库及 WAL，勿恢复设备授权。旧版本的审核程序会覆盖题库，禁止用它直接打开新库。

本地运行 python assets/word-bank/test_gate.py 和 python assets/word-bank/gate.py 检查发布包及数据文件。
