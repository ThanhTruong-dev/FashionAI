"""Repackage the existing offline V3 payload with the batch UI; never reads/writes source datasets."""
from html.parser import HTMLParser
from pathlib import Path
import json
import hashlib
import subprocess
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent


class Payload(HTMLParser):
    def __init__(self):super().__init__();self.capture=False;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('id')=='reviewPayload':self.capture=True
    def handle_data(self,data):
        if self.capture:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='script':self.capture=False


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    index=HERE/'index.html';old_hash=sha(index)
    parser=Payload();parser.feed(index.read_text(encoding='utf-8'))
    data=json.loads(''.join(parser.parts))
    if len(data['items'])!=395 or len(data['articles'])!=82:raise ValueError('Unexpected dataset snapshot')
    preconfirmed_path=HERE/'preconfirmed-state.json'
    if preconfirmed_path.exists():
        data['preconfirmed_state']=json.loads(preconfirmed_path.read_text(encoding='utf-8'))
    rule=(HERE/'styling-rule.snapshot.cjs').read_text(encoding='utf-8')
    rule=rule[:rule.rfind('module.exports')].strip()
    if hashlib.sha256(rule.encode()).hexdigest()!=data['engine']['extracted_function_sha256']:raise ValueError('Existing rule snapshot changed')
    sources={'STYLE':(HERE/'batch-style.css').read_text(encoding='utf-8'),
             'PAYLOAD':json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'),
             'RULE':rule,
             'CORE':(HERE/'review-core.js').read_text(encoding='utf-8')+'\n'+(HERE/'batch-core.js').read_text(encoding='utf-8'),
             'APP':(HERE/'batch-app.js').read_text(encoding='utf-8')}
    # Check every executable script before embedding; do not overwrite a working page with syntax errors.
    for key in ['RULE','CORE','APP']:
        result=subprocess.run(['node','-e','const vm=require("node:vm");let s="";process.stdin.setEncoding("utf8");process.stdin.on("data",c=>s+=c);process.stdin.on("end",()=>new vm.Script(s))'],
                              input=sources[key],capture_output=True,text=True,encoding='utf-8')
        if result.returncode:raise ValueError(key+': '+result.stderr)
    page=(HERE/'batch-template.html').read_text(encoding='utf-8')
    for key,value in sources.items():page=page.replace('/*__'+key+'__*/',value)
    if '/*__' in page:raise ValueError('Unresolved build marker')
    temporary=HERE/'index.next.html';temporary.write_text(page,encoding='utf-8');temporary.replace(index)
    (HERE/'rebuild-batch-summary.json').write_text(json.dumps({
        'built_at_utc':datetime.now(timezone.utc).isoformat(),'version':'3.1-batch','dataset_id':data['dataset_id'],
        'samples':len(data['items']),'articles':len(data['articles']),'old_index_sha256':old_hash,
        'new_index_sha256':sha(index),'rule_sha256':data['engine']['extracted_function_sha256'],
        'runtime_rule_execution_on_button_click':True,'training_performed':False,
        'source_datasets_read_or_written':False,'storage_key_dataset_identity_preserved':True,
        'script_syntax_checked':['RULE','CORE','APP']},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Batch V3 rebuilt:',index)


if __name__=='__main__':main()
