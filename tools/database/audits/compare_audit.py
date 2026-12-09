from pathlib import Path
import sys

def read(path):
    raw = Path(path).read_bytes()
    text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
    lines = text.splitlines()
    if 'AUDIT_PASS' not in lines or 'IDENTITY|interndn_phase6_runtime|interndn_migrator|5433|on' not in lines:
        raise SystemExit('Invalid audit: ' + path)
    rows = {}
    for line in lines:
        parts = line.split('|')
        if len(parts)==3 and parts[1].isdigit() and len(parts[2])==64:
            if parts[0] in rows: raise SystemExit('Duplicate table')
            rows[parts[0]] = (int(parts[1]), parts[2])
    acl = [x for x in lines if x.startswith('ACL|')]
    if len(rows)!=41 or len(acl)!=1: raise SystemExit('Incomplete audit: ' + path)
    return rows, acl

before, after = map(read, sys.argv[1:3])
if before[0].keys()!=after[0].keys() or before[1]!=after[1]: raise SystemExit('Inventory or table/sequence ACL changed')
expected = {'catalogs_school':5,'catalogs_major':15,'catalogs_position':12,'catalogs_skill':40}
for table, old in before[0].items():
    new=after[0][table]
    if table in expected:
        if old[0]!=0 or new[0]!=expected[table]: raise SystemExit('Unexpected catalog counts: '+table)
    elif old!=new: raise SystemExit('Unexpected data change: '+table)
print('INDEPENDENT_AUDIT_PASS 41 tables; 37 unchanged; 72 catalog rows; table/sequence ACL unchanged')
