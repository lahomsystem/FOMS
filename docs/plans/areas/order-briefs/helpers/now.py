"""진행 글 맨 위의 '지금 하는 것 · 다음에 할 것'을 새로 쓴다: now.py "<지금>" "<다음>" """
import re,sys
p='docs/plans/areas/order-progress.md'; s=open(p,encoding='utf-8').read()
new=f"## 지금 하는 것 · 다음에 할 것\n\n- 지금 하는 것: {sys.argv[1]}\n- 다음에 할 것: {sys.argv[2]}\n\n"
s=re.sub(r"## 지금 하는 것 · 다음에 할 것\n.*?(?=## )","",s,flags=re.S)
s=s.replace("## 덩이마다 어디까지 왔나",new+"## 덩이마다 어디까지 왔나",1)
open(p,'w',encoding='utf-8').write(s)
