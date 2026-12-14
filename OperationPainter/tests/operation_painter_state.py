"""Replay the released aircraft sessions; reuse every original container and DLL."""
from pathlib import Path
import json,os,re,subprocess,sys,tempfile,zipfile,hashlib,time
from lupa.lua54 import LuaRuntime
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence/StateFix'
T=ROOT/'tests'
DIST=ROOT/'dist'
PREFIX='OperationPainter/Scripts/'
def load(p):return json.loads(p.read_text('utf8'))
def fixture(model):
    return {'materials':load(ROOT.parent/'baseline/fixtures.json')[model]}
def replay(folder,model,legacy):
    lua=LuaRuntime(unpack_returned_tuples=True)
    def script(k):return (T/('operation_painter_'+k+'.lua')).read_text('utf8')
    cfg=lua.execute((folder/'operation_painter_profiles.lua').read_bytes())
    assert cfg.model==model
    doc=fixture(model)
    data=doc['materials']
    profiles={}
    for i in range(2,len(cfg.profiles)+1):
        p=cfg.profiles[i]
        profiles[i]={}
        for s,r in cfg.rows.items():
            tex=data[s]['textures'].copy()
            for k in ['Basecolor','Livemap','Normalmap']:tex[k]=p[k].split('.')[0]
            profiles[i][s]=dict(source=r.source,path=r.paths[i],parent=r.parents[i] if r.parents else r.parent,
                Basecolor=p.Basecolor,Livemap=p.Livemap,parameters=dict(texture=tex))
    g=lua.globals()
    g.Config=cfg;g.Profiles=lua.table_from(profiles,recursive=True);g.Variants=g.Profiles[2];g.legacy=legacy
    g.Special=lua.table_from(data['051']['textures'],recursive=True)
    h=script('harness')
    cases=script('cases').split('local firstName=')[0]
    # Parameterize only the engine stubs, including the actual aircraft skin IDs.
    h=h.replace('local base="/Game/Vehicles/Aircraft/PP/PP0030_su33"','local base=Config.root')
    h=h.replace('A,M=Variants["012"].Basecolor','B,N,Q=Config.profiles[1].Basecolor,Config.profiles[1].Livemap,obj(Special.Basecolor)\nA,M=Variants["012"].Basecolor')
    h=h.replace('30000001+1000*tonumber(slot)','Config.rows[slot].id').replace('for n=2,4 do','for n=2,#Config.profiles do')
    h=h.replace('if item.profile==1 and k=="Basecolor"', 'if k=="Normalmap" then return asset(Config.profiles[1].Normalmap) end\n        if item.profile==1 and k=="Basecolor"')
    h=h.replace(' or item.data.parent)', ' or (item.profile==1 and Config.rows[item.slot].parent or item.data.parent))')
    h=h.replace('obj("/Game/Blueprints/Vehicle/"..bp[role]).."_C"','Config.actor[role]').replace('obj(base.."/Model/SK_PP0030_su33")','Config.body')
    h=h.replace('local function mic(s)','local function mic(s)\n    if Config.rows[s] then return Config.rows[s].source end\n    if s=="051" then return next(Config.protected.materials) end')
    h=h.replace('    function m:K2_GetTextureParameterValue','    if slot=="051" then for k,v in pairs(Special) do if v~="" then m.val[k]=asset(obj(v)) end end end\n    function m:K2_GetTextureParameterValue')
    h=h.replace('painter_fourth=4','painter_fourth=4,painter_fifth=5')
    cases=cases.replace('30000001+tonumber(slot)*1000','Config.rows[slot] and Config.rows[slot].id or 30000001+tonumber(slot)*1000')
    return lua.execute(h+'\n'+cases+'\n'+script('return'),folder.relative_to(ROOT).as_posix()+'/')

# Each invocation starts with a new Lua VM and loads the real packaged DLLs in
# a fresh process. No game process, real LOCALAPPDATA, or installed mods.
def settings_pass(step):
    assert Path(os.environ['LOCALAPPDATA'])==Path.cwd()/'scratch'
    import configparser
    path=Path('scratch/OperationPainter/OperationPainter_selection.ini')
    lua=LuaRuntime(unpack_returned_tuples=True)
    openpref=lua.execute("""
      return function(dir)
        local p=dofile(dir.."operation_painter_profiles.lua")
        local function check(k,msg) assert(k=="CONFIG" or k=="SAVED",msg) end
        return dofile(dir.."operation_painter_preferences.lua")(dir,check,p),#p.profiles,p.model
      end""")
    sessions={}
    expected={}
    for i,d in enumerate(sorted(x for x in Path(PREFIX).iterdir() if x.is_dir())):
        pref,n,key=openpref('./'+d.as_posix()+'/')
        assert key==d.name and key not in sessions
        sessions[key]=(pref,n,i)
        expected[key]=1 if step==0 else 1+(i+step)%n
        assert pref.get()==expected[key],(key,step,pref.get())
    assert len(sessions)==35
    if step==5:return
    # Check every key after each individual write, not just final values.
    for key,(pref,n,i) in sessions.items():
        val=1+(i+step+1)%n
        changed=pref.select(val)
        assert changed==(expected[key]!=val)
        expected[key]=val
        if path.exists():
            config=configparser.ConfigParser()
            config.optionxform=str
            config.read(path,encoding='ascii')
            for m,v in expected.items():
                assert config.get('Aircraft',m,fallback='I')==('','I','II','III','IV','V')[v]
                assert sessions[m][0].get()==v
        else:assert not changed


if __name__=='__main__':settings_pass(int(sys.argv[1]))
