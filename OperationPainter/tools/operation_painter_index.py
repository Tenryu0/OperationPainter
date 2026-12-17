"""Operation Painter. Resolve one configured airframe from the existing local index.

Only the two skin tables, native narrative mapping and the selected packages'
metadata are needed. No texture bulk, editor, save, game writes or deployment.
"""
import json
from pathlib import Path
import re
import sys
from functools import lru_cache

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / "phase2"))
from reader import DA, G, get, qk, readcsv, sha, toc, package_id
from parse import Stream, material, mapping, rootmat


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def obj(package):
    return package + "." + package.rsplit("/", 1)[-1]


def skin_records(path, first):
    # Shared 20-field decoder. The offline catalog reads each table only once.
    table = get(path)
    s = Stream(table, first - 4)
    fields=json.loads((PROJECT/'evidence/fields.json').read_text('utf8'))
    require(len(fields) == 20 and fields[:4] == [
        "SkinID", "PlaneStringID", "SkinStringID", "DecalMaterialRef"], "skin_table_schema")
    for _ in range(s.num()):
        name, flags = s.name(), s.props()
        require(list(flags) == list(range(20)), "skin_table_layout")
        row = {}
        for i, field in enumerate(fields):
            if i in (0, 18):
                v = s.num(signed=True) if flags[i] else 0
            elif i in (1, 2, 15, 16, 19):
                v = s.string() if flags[i] else ""
            elif i in (3, 14, 17):
                v = s.soft() if flags[i] else ""
            else:
                v = s.num(1) if flags[i] else 0
            row[field] = v
        yield name, row
    require(s.j == len(s.b), f"skin_table_end:{path}")


def read_skins(path, first, model, plane_id, expected, identity=None):
    out = {}
    for name, row in skin_records(path, first):
        sid = row["SkinID"]
        if not sid or sid not in expected:
            continue
        matches = row["PlaneStringID"].casefold() == plane_id.casefold()
        if identity:
            mapped=identity['by_id']
            matches=row['PlaneStringID'] in mapped.values()
            if matches or sid in expected:
                require(mapped.get(str(sid))==row['PlaneStringID'],f'identity:{model}:{sid}')
        owns = "/" + model + "/" in row["DecalMaterialRef"]
        if not (sid in expected or owns or matches):
            continue
        require(matches and owns and sid in expected and sid not in out
                and int(name.rsplit("_", 1)[-1]) == sid,
                f"skin_owner_or_id:{model}:{sid}")
        out[sid] = row
    return out


SLOTS = ("I", "II", "III", "IV", "V")


def check_profiles(requested):
    require(3 <= len(requested) <= len(SLOTS)
            and tuple(r["roman"] for r in requested) == SLOTS[:len(requested)]
            and requested[0] == dict(roman="I", label="Narrative Skin", source="Narrative Skin"),
            "profile_order")
    donors = requested[1:]
    for k in ("donor", "id", "source"):
        require(len({r[k] for r in donors}) == len(donors), "duplicate_profile:" + k)
    require(all(r["label"] == "Narrative Skin " + r["roman"] for r in donors), "profile_label")
    require(all(r["roman"] == "IV" for r in donors if r["source"] == "Shadows Skin")
            and (len(requested) < 5 or requested[3]["source"] == "Shadows Skin"), "profile_priority")


def check_actors(cfg, root):
    body = cfg["body"].split(".")[0]
    require(cfg["body"] == obj(body) and body.startswith(root + "/Model/"), "body_owner")
    # The mesh can be large. Check its package ID and all three references
    # directly on the actor blueprints, without reading the mesh.
    cid = package_id(body).to_bytes(8, "little") + b"\0\0\0\1"
    require(any(cid in toc(i)[1] for i in (10, 0, 20)), "body_package")
    roles = {"player": "BP_PlayerPlane_", "display": "BP_DisplayPlane_", "wing": "BP_WOP"}
    require(set(cfg["actor"]) == set(roles), "actor_roles")
    for role, prefix in roles.items():
        name = cfg["actor"][role]
        package = name.split(".")[0]
        require(package.startswith("/Game/Blueprints/Vehicle/") and
                package.rsplit("/", 1)[-1].startswith(prefix) and name == obj(package) + "_C",
                "actor_path:" + role)
        actor = get(package)
        require(body in actor.deps and name.split(".")[1] in {x for x, _ in actor.exports},
                "actor_body_or_class:" + role)


def inheritance(source, read):
    layers, seen, values, owners = [], set(), {}, {}
    path = source
    while path != rootmat:
        require(path and path not in seen, "invalid_parent_chain:" + str(path))
        seen.add(path)
        layers.append(path)
        m = read(path)
        for key, value in m["params"].get("texture", {}).items():
            if key not in owners:
                values[key], owners[key] = value, path
        path = m["parent"]
    for key in ("Basecolor","Livemap","Normalmap"):
        require(values.get(key) and "/Textures/" in values[key] and
                values[key].split("/Textures/")[0] == owners[key].split("/Materials/")[0],
                "unverified_texture_owner:" + source + ":" + key)
    return layers, values, owners


def resolve(cfg: dict, evidence: Path):
    if not __debug__:
        raise ValueError("python_assertions_required")
    model, plane = cfg["model"], cfg["plane_id"]
    require(re.fullmatch(r"PP[0-9]{4}_[A-Za-z0-9_]+", model), "invalid_model")
    aircraft = [r for r in readcsv(PROJECT / "evidence/aircraft.csv") if r["plane"] == model]
    require(len(aircraft) == 1, "airframe_index:" + model)
    root = aircraft[0]["narrative_named"].split("/Materials/")[0]
    require(root == "/Game/Vehicles/Aircraft/PP/" + model, "airframe_path")
    check_actors(cfg, root)

    stock,composite,by_slot,ids=ownership(cfg,root)
    pins = {r["package"]: r["sha256"] for r in readcsv(PROJECT / "phase2/source.csv")}
    checksums = {}

    @lru_cache(None)
    def package(path):
        p = get(path)
        checksums[path] = sha(p.d)
        require(path in (G+"DT_Skin",G+"CDT_Skin",DA,"/Game/Datatables/UI/DA_LiveUIInformationSettings") or path not in pins or checksums[path] == pins[path], "source_hash:" + path)
        return p

    for path in (G + "DT_Skin", G + "CDT_Skin", DA, "/Game/Datatables/UI/DA_LiveUIInformationSettings"):
        package(path)
    pilots = mapping()
    roles = cfg["roles"]
    require(set(roles) == set(pilots) and set(roles.values()) == {"player", "wing"} and
            all(set(m) == set(pilots["Player"]) for m in pilots.values()) and
            roles["Player"] == "player" and list(roles.values()).count("player") == 1,
            "native_pilots")
    pilot_for = {}
    for pilot, phases in pilots.items():
        for code in phases.values():
            require(re.fullmatch(r"\d{3}", code) and code in by_slot and
                    pilot_for.setdefault(code, pilot) == pilot, "pilot_slot:" + code)

    def target_hash(path):
        p = package(path)
        require(len(p.exports) == 1, "export_count:" + path)
        return f"{qk(p.d, p.h[8]+56):016x}"

    @lru_cache(None)
    def mic(path):
        m = material(package(path))
        require(target_hash(m["parent"]) == m["parent_hash"], "parent_hash:" + path)
        for k, target in m["params"].get("texture", {}).items():
            if target:
                require(target_hash(target) == m["texture_refs"][k][2], "import_hash:" + k)
        return m

    texture_fields = ("Basecolor", "Livemap", "Normalmap")

    exception=cfg.get("story_category")
    if exception:
        code=exception["slot"]
        require(exception["model"]==model and pilot_for.get(code)==exception["pilot"]
                and pilots[exception["pilot"]].get(exception["stage"])==code
                and exception["category"]==0 and type(exception["category"]) is int
                and int(by_slot[code]["公开ID"])==exception["id"]
                and composite[exception["id"]]["DecalMaterialRef"]==exception["material"]
                and [sid for sid in composite if str(sid)[-6:-3]==code]==[exception["id"]],
                "story_category_scope")

    exact=cfg.get("exact_story")
    if exact:
        require(model==plane==exact["model"] and set(exact["rows"])==set(pilot_for),"exact_scope")
        candidates=[r for r in composite.values() if r["PlaneStringID"]==model]
        for slot,(sid,asset) in exact["rows"].items():
            require([r["SkinID"] for r in candidates if str(r["SkinID"])[-6:-3]==slot]==[sid]
                    and sid==int(by_slot[slot]["公开ID"]) and composite[sid]["DecalMaterialRef"]==asset,
                    "exact_story_id:"+slot)

    def inspect(code, story):
        item = by_slot[code]
        sid, source = int(item["公开ID"]), item["材质路径"]
        meta = composite[sid]
        if story:
            category=exception["category"] if exception and code==exception["slot"] else 1
            require(sid in stock and meta["SkinCategory"] == category and meta["SkinType"] == (1 if exact else 0)
                    and meta["DLCID"] == "Live" and all(
                        v == 1 for k, v in meta.items() if k.startswith("EmblemProhibition_")),
                    "native_story_row:" + code)
        layers, textures, owners = inheritance(source,mic)
        require(not textures.get("LayerMaskMap") or (textures["LayerMaskMap"]=="/Game/Base/Texture/Common/T_UDIM_Mask" and owners["LayerMaskMap"].startswith(root+"/Materials/Common/")), "unsupported_layer_mask:" + code)
        values = {k: obj(textures[k]) for k in texture_fields}
        return sid, source, layers, textures, values, owners

    protected = cfg["protected"]
    require(set(protected) == {"materials", "colors", "marks"}, "protection_keys")
    guards = {(t, p) for t, d in protected.items() for p in d}
    scoped = cfg.get("protected_tail")
    if scoped:
        require(scoped["model"] == model and pilot_for.get(scoped["slot"]) == scoped["pilot"]
                and set(protected["materials"]) == {scoped["material"]}
                and set(protected["colors"]) == {scoped["color"]}, "tail_scope")
        # Shared tail emblems are evidence for this row only, never global runtime guards.
        guards = {(k,p) for k,p in guards if k != "marks"} | {("marks",scoped["mark"])}
    covered = set()
    rows, native, details = {}, None, {}
    for code, pilot in sorted(pilot_for.items()):
        sid, source, layers, textures, values, owners = inspect(code, True)
        left, right = (obj(textures[k]) for k in ("TailLeftDecalMap", "TailRightDecalMap"))
        matches = guards & {("materials", obj(source)), ("colors", values["Basecolor"]),
                            ("marks", left), ("marks", right)}
        if scoped:
            if code == scoped["slot"]:
                require(obj(source) == scoped["material"] and values["Basecolor"] == scoped["color"]
                        and left == right == scoped["mark"], "protected_tail:" + code)
            else:
                require(left not in protected["marks"] and right not in protected["marks"], "unexpected_mark:" + code)
                matches.discard(("marks", scoped["mark"]))
        details[code] = dict(pilot=pilot, id=sid, layers=layers, textures=textures, owners=owners, excluded=bool(matches))
        if matches:
            require({t for t, _ in matches} == set(protected), "partial_protection:" + code)
            covered.update(matches)
            continue
        if native is None:
            native = values
        require(values == native, "story_pair_conflict:" + code)
        rows[code] = dict(id=sid, source=obj(source), parent=obj(layers[1]),
                          role=roles[pilot], sha256=checksums[source])
    require(guards == covered and native and {v["role"] for v in rows.values()} == {"player", "wing"},
            "protection_mismatch")

    requested = cfg["profiles"]
    check_profiles(requested)
    profiles = [dict(requested[0], **native)]
    names = json.loads((PROJECT/"evidence/labels.json").read_text("utf8"))
    used = set()
    for profile in requested[1:]:
        code = profile["donor"]
        require(code in by_slot and code not in pilot_for and code not in used, "invalid_donor:" + code)
        used.add(code)
        sid, source, layers, textures, values, owners = inspect(code, False)
        label = f'{cfg["aircraft"]} {profile["source"]}'
        require(profile["label"] == "Narrative Skin " + profile["roman"] and profile["id"] == sid and
                names[str(sid)]==label,
                "profile_id_or_name:" + code)
        item = by_slot[code]
        require(item["同号色图"] == textures["Basecolor"] and item["同号MRX"] == textures["Livemap"]
                and values["Normalmap"] == native["Normalmap"], "donor_texture_map:" + code)
        profiles.append(dict(profile, **values))
        details[code] = dict(id=sid, layers=layers, textures=textures, owners=owners)
    plan = dict(model=model, aircraft=cfg["aircraft"], plane_id=plane, root=root, profiles=profiles,
                rows=rows, menu_ids=sorted(ids), actor=cfg["actor"], body=cfg["body"],
                protected=protected, pilots=pilots)
    evidence = Path(evidence)
    evidence.mkdir(exist_ok=True, parents=True)
    (evidence / "OperationPainter_index.json").write_text(
        json.dumps(dict(plan=plan, source_sha256=checksums, materials=details),
                   ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return plan

def ownership(cfg,root):
    model,plane=cfg['model'],cfg['plane_id']
    catalog = [r for r in readcsv(PROJECT / "evidence/all_slots.csv")
               if r["机型目录"] == model and r["公开ID"]]
    ids = {int(r["公开ID"]) for r in catalog}
    by_slot = {r["涂装目录"]: r for r in catalog}
    require(len(ids) == len(by_slot) == len(catalog) > 0 and min(ids) > 0, "ambiguous_index")
    identity=cfg.get('identity')
    sources=[G+'DT_Skin']
    if identity:
        require(set(identity['by_id'])==set(map(str,ids)) and
                set(identity['by_id'].values())=={plane,identity['blueprint_id']},'identity_scope')
        sources=get(G+'CDT_Skin').deps
        require(G+'DT_Skin' in sources,'skin_base')
    stock={}
    for table in sources:
        part=read_skins(table,18,model,plane,ids,identity)
        require(not stock.keys() & part.keys(),'duplicate_source')
        stock.update(part)
    composite=read_skins(G+'CDT_Skin',56,model,plane,ids,identity)
    if identity:require(stock==composite,'identity_sources')
    require(set(composite) == ids and all(composite.get(k) == v for k, v in stock.items()),
            "stock_composite_index_mismatch")
    for code, item in by_slot.items():
        package = item["材质路径"]
        require(package.startswith(root + "/Materials/" + code + "/") and
                composite[int(item["公开ID"])]["DecalMaterialRef"] == obj(package),
                "skin_path:" + code)

    return stock,composite,by_slot,ids
