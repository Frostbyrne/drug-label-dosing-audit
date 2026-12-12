from f import *
import sys
def subs(appl):
    j=jget(f'https://api.fda.gov/drug/drugsfda.json?search=application_number:"{appl}"&limit=1')
    out=[]
    for s in j['results'][0].get('submissions',[]):
        docs=[d['url'] for d in s.get('application_docs',[]) if d.get('type','').lower().startswith('label')]
        out.append((s.get('submission_status_date',''),s.get('submission_type'),s.get('submission_number'),s.get('submission_class_code',''),s.get('submission_class_code_description',''),docs))
    return sorted(out)
if __name__=="__main__":
    for r in subs(sys.argv[1]):
        if len(sys.argv)>2 and r[0]<sys.argv[2]: continue
        print(*r[:5], ' '.join(r[5]))
