set -eo pipefail
cd /var/lib/sentinelx/review/snapshots
umask 077
f=$(ls -1t 20*.db|head -1)
tar -c "$f" "${f%.db}.sha256" | xz -2 | openssl cms -encrypt -binary -aes-256-gcm -outform PEM -out latest.tmp ../backup.crt
mv latest.tmp latest.cms
wc -c latest.cms;sha256sum latest.cms