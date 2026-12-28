from gate import check,root
import subprocess,sys
check()
subprocess.run([sys.executable,str(root/'deploy/desk/test_bank.py')],check=True)
