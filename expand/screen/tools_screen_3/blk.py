import re,sys
f,sup=sys.argv[1],sys.argv[2]
t=open(f).read()
parts=re.split(r"\n\s*(\d\d/\d\d/\d{4}) \((SUPPL-\d+)\)",t)
for i in range(1,len(parts),3):
    if parts[i+1]==sup: print(parts[i],sup); print(parts[i+2][:int(sys.argv[3]) if len(sys.argv)>3 else 4000])
