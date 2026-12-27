恢复到独立空目录，私钥放在 Git 之外。以可信的快照版本为准，解密异常时不要解压。
```
openssl cms -decrypt -binary -inform PEM -inkey /safe/DoodleBox-Recovery.pem -in latest.cms -out /safe/data.tar.xz &&
mkdir /safe/check && tar -xJf /safe/data.tar.xz -C /safe/check &&
python3 backup.py restore /safe/check/*.db /safe/check/restored.db
```
核对题量、审核队列和反馈后，停掉审核进程，保留原数据库和 WAL 文件，在干净目录中使用 restored.db 作为 reviews.db，重新配对。恢复相同版本游戏及 aliases.json 后才启动 reviewer.py，避免初始化时题库被不同版本覆盖。