import sys,os,subprocess,hashlib,re
sys.path.insert(0,'/home/frost/ls3tools')
from fetch import get
TX='/home/frost/label-audit/expand/cache/screen_3/txt'
os.makedirs(TX,exist_ok=True)
def pdftext(url):
    url=url.replace('http://','https://').replace(' ','%20').replace(';','%3B')
    h=hashlib.sha1(url.encode()).hexdigest()
    tp=f'{TX}/{h}.txt'
    if os.path.exists(tp): return open(tp).read()
    b=get(url)
    if b==b'__404__' or not b.startswith(b'%PDF'): return ''
    pp=f'/tmp/ls3_{h}.pdf'; open(pp,'wb').write(b)
    subprocess.run(['pdftotext','-q',pp,tp]); os.remove(pp)
    # remove binary pdf from cache to save space
    return open(tp).read() if os.path.exists(tp) else ''
def norm(t):
    t=t.replace('≥','≥').replace(' ',' ')
    return re.sub(r'\s+',' ',t)
if __name__=='__main__':
    print(norm(pdftext(sys.argv[1]))[:int(sys.argv[2]) if len(sys.argv)>2 else 3000])
