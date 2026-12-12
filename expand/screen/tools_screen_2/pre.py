from subs import subs
import sys
# print label URL immediately before a date
appl,date=sys.argv[1],sys.argv[2]
L=[r for r in subs(appl) if r[5] and r[0]<date]
for r in L[-2:]: print(r[0],r[2],r[5][0])
