import json,sys
d=json.load(open('/home/frost/ls3tools/fda_apps.json'))
want=set(sys.argv[1:])
for k,v in d.items():
    for a in v['apps']:
        if a['application_number'] in want:
            want.discard(a['application_number'])
            for s in sorted(a.get('submissions',[]),key=lambda s:s.get('submission_status_date','')):
                for doc in s.get('application_docs',[]) or []:
                    if doc.get('type') in ('Label','Letter'):
                        print(a['application_number'],s.get('submission_type'),s.get('submission_number'),s.get('submission_status_date'),doc.get('type'),doc.get('url'))
