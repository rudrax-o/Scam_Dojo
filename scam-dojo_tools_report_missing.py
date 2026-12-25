import json,sys,glob
sys.path.insert(0,'tools'); import translate_content as tc
ALLOW={'OTP','PIN','CVV','UPI','SMS','LIVE · SARVAM','OFFLINE DEMO','SCAM DOJO','open','last_push','problem','pressure','ask','Rohit','Asha Verma','Nimbu Bank','TezParcel','Mega Mela','Chamak Power','Dhan Rocket','Meera','Vikram','Priya','Suresh','Neha'}
en=dict(tc.flatten(json.load(open('content/en-IN.json'))))
report={}
for f in sorted(glob.glob('content/*-IN.json')):
    lang=json.load(open(f))['lang']
    if lang == 'en-IN':
        report[lang]=[]; continue
    d=dict(tc.flatten(json.load(open(f))))
    miss=[p for p,v in en.items() if p!='lang' and v.strip() and d.get(p)==v and v not in ALLOW and not (lang=='hi-IN' and (p.endswith('.hold[1]') or p.endswith('.steer[1]')))]
    report[lang]=miss
json.dump(report,open('content/_missing_report.json','w'),ensure_ascii=False,indent=2)
for k,v in report.items(): print(k,len(v),v[:3])
