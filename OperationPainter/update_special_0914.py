"""Build the scoped 0.9.14 candidate in an isolated staging copy; no game writes or Git actions.
Run with Python 3.13, -B, and the documented existing OP_PATHS, after acquiring the pinned 0.9.13 ZIP.
"""
from pathlib import Path
import copy,hashlib,json,os,re,shutil,subprocess,sys,tempfile,zipfile

sys.dont_write_bytecode=True
assert __debug__
HOME=Path(__file__).resolve().parents[1]
VER='0.9.14'
BEFORE='OperationPainter_0.9.13_Grouped.zip'
AFTER='OperationPainter_0.9.14_Grouped.zip'
PIN='7bf320e876d1b18ba7e9b563230ee45f5d3d548e2691b18c9eb2ff52e0637236'
MODELS={'PP0037_su30sm_L001':('Su-30SM -MHY-',137003001,137101001),
        'PP0038_adfx02':('ADFX-02 -PIX-',138003001,138101001)}
OP='OperationPainter/'
PREFIX=OP+'Scripts/'
GROUP='IoStoreLoaderMod/OperationPainter/'
BASE='baseline/candidate.json'
HISTORY='baseline/candidate_0.9.13.json'
LABELS='evidence/labels.json'
CFG=OP+'config/models.json'
CAT=OP+'config/OperationPainter_catalog.json'
SEL=OP+'config/OperationPainter_selection.json'
SCRIPT=OP+'update_special_0914.py'
PIN_FILES=(OP+'build.py',OP+'verify.py',SCRIPT,CFG,CAT,SEL,LABELS)
DOCS=('README.md','AIRCRAFT_CATALOG.md','BUILD_GUIDE.md','CHANGELOG.md')
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda p:json.loads(p.read_text('utf8'))
def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')

def change_once(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)

def prepare(work):
    hist=work/HISTORY;cand=work/BASE
    old=read(hist) if hist.is_file() else read(cand)
    assert old['zip']==BEFORE and old['sha256']==PIN and old['options']==128 and old['pairs']==93
    if not hist.exists():hist.write_bytes(cand.read_bytes())
    current=read(cand)
    assert current['zip'] in (BEFORE,AFTER)
    if current['zip']==AFTER:
        assert current['options']==130 and current['pairs']==95
        return
    cfg,cat,sel,labels=map(lambda x:read(work/x),(CFG,CAT,SEL,LABELS))
    assert len(cfg)==35 and list(cfg)==old['order']
    for m,(aircraft,new,previous) in MODELS.items():
        c=cfg[m];profiles=c['profiles']
        assert profiles==cat['models'][m]['profiles'] and c['aircraft']==aircraft
        assert [x['roman'] for x in profiles]==['I','II','III']
        assert profiles[1]['id']==new-1000 and profiles[1]['source']=='Sotoa Skin'
        assert profiles[2]['id']==previous and profiles[2]['donor']=='101' and labels[str(previous)]==aircraft+' I3 Skin'
        assert str(new) not in labels
        labels[str(new)]=aircraft+' Special Skin'
        profiles[2:]=[dict(donor='003',id=new,label='Narrative Skin III',roman='III',source='Special Skin'),
                      dict(profiles[2],roman='IV',label='Narrative Skin IV')]
        cat['models'][m]['profiles']=copy.deepcopy(profiles)
    assert sel['third_overrides']=={v[0]:'I3 Skin' for v in MODELS.values()}
    sel['fourth_i3_overrides']=dict(sel['third_overrides'])
    sel['third_overrides']={}
    cat['totals'].update(additional=95,total=130)
    assert sum(len(x['profiles']) for x in cfg.values())==130
    for fn,data in [(CFG,cfg),(CAT,cat),(SEL,sel),(LABELS,labels)]:write(work/fn,data)
    for fn,changes in [
        (OP+'build.py',[('==128','==baseline["options"]')]),
        (OP+'verify.py',[
         ('==128','==baseline["options"]'),('==573','==len(baseline["files"])'),
         ('len(pairs)==93','len(pairs)==baseline["pairs"]'),
         ("        print('PASS'", "        assert total==baseline['options']\n        print('PASS'")])]:
        f=work/fn;txt=f.read_text('utf8')
        for a,b in changes:txt=change_once(txt,a,b)
        f.write_text(txt,encoding='utf8',newline='\n')
    # The staged validators use the new expected totals before the new archive exists.
    write(cand,dict(old,options=130,pairs=95))
    readme=work/'README.md'
    txt=readme.read_text('utf8')
    txt=change_once(txt,'93 Additional Narrative Skins','95 Additional Narrative Skins')
    txt=change_once(txt,'128 Total Options','130 Total Options')
    txt=change_once(txt,'The 0.9.13 compatibility test package passed offline checks against Steam Build 27079173 and awaits in-game testing.',
                   'The 0.9.14 test candidate updates the two seasonal aircraft and targets Steam Build 27079173. In-game testing is pending.')
    txt+='\nSu-30SM -MHY- and ADFX-02 -PIX-: Special Skin is now Narrative Skin III and I3 Skin is Narrative Skin IV. Old preferences store the slot, not the skin; choose IV once if you used the old III.\n'
    readme.write_text(txt,encoding='utf8',newline='\n')
    catalog=work/'AIRCRAFT_CATALOG.md'
    txt=catalog.read_text('utf8')
    txt=change_once(txt,'93 \u5957\u65b0\u589e','95 \u5957\u65b0\u589e')
    txt=change_once(txt,'128 \u4e2a\u9009\u9879','130 \u4e2a\u9009\u9879')
    for _,(aircraft,new,oldid) in MODELS.items():
        oldrow=f"|{aircraft}|Narrative Skin|Sotoa Skin \u00b7 {new-1000}|I3 Skin \u00b7 {oldid}|\u2014|\u2014|"
        newrow=f"|{aircraft}|Narrative Skin|Sotoa Skin \u00b7 {new-1000}|Special Skin \u00b7 {new}|I3 Skin \u00b7 {oldid}|\u2014|"
        txt=change_once(txt,oldrow,newrow)
    catalog.write_text(txt,encoding='utf8',newline='\n')
    guides=work/'BUILD_GUIDE.md'
    txt=guides.read_text('utf8')
    txt=change_once(txt,'PASS 35 93 128','PASS 35 95 130')
    txt=change_once(txt,'\u9ed8\u8ba4 93\u3001\u7981\u7528 0\u3001\u542f\u7528 93',
                   '\u9ed8\u8ba4 95\u3001\u7981\u7528 0\u3001\u542f\u7528 95')
    txt+="""

## 0.9.14 targeted rebuild

With the pinned 0.9.13 ZIP still in dist/ and the existing OP_PATHS/read configuration in place,
run `python -B OperationPainter/update_special_0914.py`.
Only the two target aircraft are rebuilt; unchanged ZIP members and native modules are checked for
byte identity. The optional OP_PATHS loader field points to an existing authorized IoStoreLoaderMod
installation containing the exact hash-pinned scanner sources (read only), when it is not under
the portable project. This script creates one new Grouped candidate and does not install or publish.
"""
    guides.write_text(txt,encoding='utf8',newline='\n')
    log=work/'CHANGELOG.md';txt=log.read_text('utf8');split=txt.index('## ')
    txt=(txt[:split]+'''## 0.9.14 \u53cc\u673a Special \u6d82\u88c5\u5019\u9009

- Su-30SM -MHY- and ADFX-02 -PIX-: I and II unchanged; III uses the original three-limit-break Special Skin; IV retains I3.
- 35 aircraft / 95 added profiles / 130 total options. The other 33 aircraft, native/Lua runtime and story protections are unchanged.
- Existing III preferences keep the Roman slot. Pick IV once to keep the old I3 appearance. Offline checks only; in-game acceptance pending.

'''+txt[split:])
    log.write_text(txt,encoding='utf8',newline='\n')

def staged(origin):
    import build as b
    import verify as v
    import update as old_inspect
    import operation_painter_index as ix
    import operation_painter_layout_group as lg
    from operation_painter_layers import test_layers
    a=b.assets
    version=VER
    base=read(HOME/HISTORY)
    base_archive=origin/'dist'/BEFORE
    assert sha(base_archive.read_bytes())==PIN
    if 'loader' in a.settings:
        lg.LOADER=Path(a.settings['loader'])
    b.out=b.pipeline.E=old_inspect.out=HOME/'build'/'evidence'
    b.out.mkdir(parents=True)
    stock,_=a.stock_index()
    a.check_tool()
    game=a.paks.parents[1]; acf=game.parents[2]/'appmanifest_2288340.acf'
    assert re.findall(r'"(?:buildid|TargetBuildID)"\s+"(\d+)"',acf.read_text('utf8'))==['27079173']*2
    plans=b.check()
    assert sum(len(x['profiles'])-1 for x in plans.values())==95
    def proof():
        keys={sid for m,(name,sid,i3) in MODELS.items()}
        all_tables=ix.get(ix.G+'CDT_Skin').deps
        compound={y:[] for y in keys}
        for raw_path in [ix.G+'CDT_Skin',*all_tables]:
            for rid,row in ix.skin_records(raw_path,56 if raw_path.endswith('CDT_Skin') else 18):
                if row['SkinID'] in compound:compound[row['SkinID']].append(dict(table=raw_path,record=rid,fields=row))
        for m,(name,sid,i3) in MODELS.items():
            pairs=compound[sid]
            assert len(pairs)==2 and pairs[0]['fields']==pairs[1]['fields']
            r=pairs[0]['fields']
            assert (r['SkinID'],r['SkinType'],r['SkinCategory'],r['PlaneStringID'],r['DLCID'])==(sid,0,1,plans[m]['plane_id'],'Live')
            assert f'/{m}/Materials/003/' in r['DecalMaterialRef'] and r['SkinNameTextID'].endswith('_003')
        return compound
    skin_proof=proof()
    builds={}
    changed,added=set(),set()
    with zipfile.ZipFile(base_archive) as z:
        assert not z.testzip() and {k:sha(z.read(k)) for k in z.namelist()}==base['files']
        files={k:z.read(k) for k in z.namelist()}
        frozen=files.copy()
        for m,p in plans.items():
            if m not in MODELS:
                builds[m]=old_inspect.inspect(m,p,z,stock)
                continue
            folder=b.out/m
            old_plan=copy.deepcopy(p)
            old_plan['profiles'][2:]=[dict(p['profiles'][3],roman='III',label='Narrative Skin III')]
            original=old_inspect.inspect(m,old_plan,z,stock)
            built=b.pipeline.graphs(p,folder,stock)
            groups,variants,observed=built
            stock_refs=v.load(folder/'OperationPainter_index.json')['materials']
            assert '051' not in p['rows'] and stock_refs['051']['excluded']
            if any(r['textures'].get('LayerMaskMap') for r in stock_refs.values()):
                test_layers(p,built,stock_refs)
            assert set(groups)=={2,3,4}
            assert groups[2].keys()==original[0][2].keys()
            assert all(groups[2][k].d==original[0][2][k].d for k in groups[2])
            assert [(x['roman'],x.get('donor')) for x in p['profiles']]==[('I',None),('II','002'),('III','003'),('IV','101')]
            assert [x.get('id') for x in p['profiles'][1:]]==[MODELS[m][1]-1000,MODELS[m][1],MODELS[m][2]]
            op_data,op_header=b.rt.emit(old_plan,original[1],base['versions'][m],False)
            new_data,new_header=b.rt.emit(p,variants,version,False)
            profile=PREFIX+m+'/operation_painter_profiles.lua'
            assert op_data==files[profile] and new_header==op_header
            files[profile]=new_data
            changed.add(profile)
            (folder/'OperationPainter_model.h').write_bytes(new_header)
            (folder/'OperationPainter_profiles.lua').write_bytes(new_data)
            b.pipeline.save(folder/'OperationPainter_variants.json',variants)
            for n in (3,4):
                roman=p['profiles'][n-1]['roman']
                pair,_=b.pipeline.pack_graph(m,roman,groups[n],folder)
                pair=lg.merged(pair);assert len(pair)==2
                assert all('/'+m+'/'+roman+'/Materials/' in k for k in groups[n])
                if n==3:
                    assert all(k in files for k in pair)
                    changed.update(pair)
                else:
                    assert all(k not in files for k in pair)
                    added.update(pair)
                files.update(pair)
            builds[m]=built
            print('Target PASS',m,'III 003, IV 101, unchanged II and native header',flush=True)
    assert len(changed)==6 and len(added)==4 and len(files)==577
    assert {k for k in frozen if frozen[k]!=files[k]}==changed
    assert set(files)-set(frozen)==added and not set(frozen)-set(files)
    assert all(not k.endswith('.dll') for k in changed|added)
    _,stats=b.pipeline.check_routes(plans,b.anchor,version,builds)
    assert len(stats)==35
    for m,plan in plans.items():
        assert stats[m]['passed']==len(plan['rows'])*len(plan['profiles'])
    data=b.verify.pack(files)
    output=HOME/'dist'/AFTER
    output.parent.mkdir(exist_ok=True)
    output.write_bytes(data)
    # Read changed graphs again from the actual Grouped candidate, not generated metadata.
    with zipfile.ZipFile(output) as z:
        for m in MODELS:
            p=copy.deepcopy(plans[m])
            for row in p['rows'].values():row.pop('parents')
            again=old_inspect.inspect(m,p,z,stock)
            assert all(again[0][n][k].d==builds[m][0][n][k].d for n,g in again[0].items() for k in g)
    layout=lg.validate(output,files,b.out)
    assert layout['plan']=={'default':95,'disabled':0,'enabled':95} and not layout['in_game_mounted']
    report=dict(base,zip=AFTER,sha256=sha(data),manual_acceptance=False,build='27079173',options=130,pairs=95,
                versions={m:(version if m in MODELS else k) for m,k in base['versions'].items()},
                files={k:sha(x) for k,x in files.items()},checks=stats)
    report['sources']={k:sha((HOME/k).read_bytes()) for k in dict.fromkeys([*base['sources'],*PIN_FILES])}
    v.check(report,output)
    write(HOME/BASE,report)
    (HOME/'dist'/(AFTER+'.sha256')).write_text(f'{report["sha256"]}  {AFTER}\n',encoding='ascii',newline='\n')
    b.pipeline.save(b.out/'SPECIAL_0914_REPORT.json',dict(build=27079173,zip=AFTER,sha256=report['sha256'],
        aircraft=35,additional=95,options=130,unchanged_members=len(frozen)-len(changed),changed=sorted(changed),
        added=sorted(added),stock_skin_rows=skin_proof,regression=stats,physical_layout=layout,
        user_in_game_acceptance=False))
    print('ZIP PASS',AFTER,report['sha256'],flush=True)

def outer():
    assert sha((HOME/'dist'/BEFORE).read_bytes())==PIN
    assert not (HOME/'dist'/AFTER).exists() and not (HOME/'dist'/(AFTER+'.sha256')).exists()
    assert not (HOME/'build/0.9.14_special').exists()
    patch=(*PIN_FILES[:-1],LABELS,*DOCS,HISTORY,BASE)
    snapshot={k:sha((HOME/k).read_bytes()) if (HOME/k).is_file() else None for k in patch}
    tgt=HOME/'build'
    tgt.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tgt,prefix='op_0914_stage_') as temp:
        w=Path(temp)
        assert w.parent==tgt and w.is_dir()
        for folder in ('OperationPainter','phase2','evidence','baseline'):
            shutil.copytree(HOME/folder,w/folder,ignore=shutil.ignore_patterns('__pycache__'))
        for k in DOCS:shutil.copyfile(HOME/k,w/k)
        # reader accepts exactly the caller's existing configuration. Never copy key material.
        env=os.environ.copy()
        env.update(TMP=temp,TEMP=temp,PYTHONUTF8='1')
        if not env.get('OP_PATHS'):
            env['OP_PATHS']=str((HOME/'local.json').read_text(encoding='utf-8-sig'))
        prepare(w)
        subprocess.run([sys.executable,'-B',str(w/SCRIPT),'--stage',str(HOME)],cwd=w,env=env,check=True)
        assert snapshot=={k:sha((HOME/k).read_bytes()) if (HOME/k).is_file() else None for k in patch}
        assert sha((HOME/'dist'/BEFORE).read_bytes())==PIN and (HOME/'baseline/accepted.json').read_bytes()==(w/'baseline/accepted.json').read_bytes()
        assert all((w/k).is_file() for k in patch)
        for f in (AFTER,AFTER+'.sha256'):
            with (HOME/'dist'/f).open('xb') as out:out.write((w/'dist'/f).read_bytes())
        dest=HOME/'build/0.9.14_special';dest.mkdir(exist_ok=False)
        e=w/'build/evidence'
        for k in ['SPECIAL_0914_REPORT.json','OperationPainter_all_routes.json']:
            shutil.copyfile(e/k,dest/k)
        for m in MODELS:shutil.copytree(e/m,dest/m)
        for k in patch:
            if (HOME/k).is_file() and (HOME/k).read_bytes()==(w/k).read_bytes():continue
            (HOME/k).write_bytes((w/k).read_bytes())
        print('Promoted local candidate and validated source changes; no Git or installation',flush=True)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--stage':staged(Path(sys.argv[2]))
    else:
        assert sys.argv[1:]==[]
        outer()
