恢复到独立空目录，私钥放在 Git 之外。以可信的快照版本为准，解密异常时不要解压。
```
openssl cms -decrypt -binary -inform PEM -inkey /safe/DoodleBox-Recovery.pem -in latest.cms -out /safe/data.tar.xz &&
mkdir /safe/check && tar -xJf /safe/data.tar.xz -C /safe/check &&
python3 backup.py restore /safe/check/*.db /safe/check/restored.db
```
V0.00053 起，数据库是题库的唯一来源。解密后检查完整性、words、word_aliases、queue 和战绩，再用同版本的数据库版审核服务恢复，重新配对。禁止使用 V0.00052 或更早的审核程序打开恢复库。保留旧库和 WAL。
