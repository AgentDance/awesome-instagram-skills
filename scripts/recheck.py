"""Read public GitHub metadata and leave a review queue. Never execute skill files."""
import argparse
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

def get(path):
    headers={'Accept':'application/vnd.github+json','User-Agent':'AgentDance-directory-check'}
    if os.environ.get('GH_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    for attempt in range(2):
        try:
            with urlopen(Request('https://api.github.com/'+path,headers=headers),timeout=25) as response:
                return response.status,json.load(response)
        except HTTPError as exc:
            status=exc.code
            if status in (403,429): return status,{}
        except (OSError,ValueError):
            status=0
        if attempt==0:time.sleep(2)
    return status,{}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--catalog',type=Path, default=Path('data/directory.json'))
    ap.add_argument('--out',type=Path,default=Path('review-queue.json'))
    args=ap.parse_args()
    catalog=json.loads(args.catalog.read_text())
    repos=sorted({r['repo'] for r in catalog['records']})
    def check_repo(repo):
        items=[r for r in catalog['records'] if r['repo']==repo]
        base='repos/'+repo
        status,meta=get(base)
        if status!=200 or meta['archived']:
            return [{'repo':repo,'state':'archived' if meta.get('archived') else 'recheck','status':status}]
        branch=meta['default_branch']
        status,tree=get(base+'/git/trees/'+quote(branch,safe='')+'?recursive=1')
        if status!=200: return [{'repo':repo,'state':'recheck','status':status}]
        paths={e['path']:e['sha'] for e in tree['tree'] if e['type']=='blob'}
        findings=[]
        for row in items:
            path=row['skill_path']
            sha=paths.get(path)
            expected=row['evidence']['blob_sha']
            if sha!=expected:
                if not sha:
                    code,entry=get(base+'/contents/'+quote(path)+'?ref='+quote(branch,safe=''))
                    if code==200:sha=entry.get('sha')
                    elif code!=404:
                        findings.append({'id':row['id'],'state':'recheck','status':code});continue
                if sha!=expected:findings.append({'id':row['id'],'state':'changed' if sha else 'missing','current_blob':sha,'reviewed_blob':expected})
            for url in [row['install_url'],row.get('license_url')]:
                if not url:continue
                doc=url.split('/blob/',1)[1].split('/',1)[1]
                if doc not in paths:
                    code,_=get(base+'/contents/'+quote(doc)+'?ref='+quote(branch,safe=''))
                    if code!=200:findings.append({'id':row['id'],'state':'documentation needs review','path':doc,'status':code})
        return findings
    with concurrent.futures.ThreadPoolExecutor(3) as executor:
        flags=[f for result in executor.map(check_repo,repos) for f in result]
    lookups=[]
    for query in (['instagram agent skill','instagram reels skill'] if catalog['view']=='wide' else ['"trial reels" skill','"trial-reels" agent']):
        status,page=get('search/repositories?'+urlencode(dict(q=query,sort='updated',per_page=30)))
        lookups.append(dict(query=query,status=status,candidates=[i['html_url'] for i in page.get('items',[]) if i['full_name'] not in repos]))
    report=dict(checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),repos_checked=len(repos),flags=flags,discovery=lookups)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if any(f['state']=='recheck' for f in flags) or any(s['status']!=200 for s in lookups):
        raise SystemExit('Incomplete upstream review. Inspect the queue and retry after transient errors.')
if __name__=='__main__':main()
