"""PREDEL 2.1 (save schema 2): independent standard-library transactional game engine.

No network, no D&D imports. The caller handles narrative adjudication and Git CAS.
State is JSON; play never mutates its input. All effects in a transaction succeed
or none is returned. A successful operation ID is replay-safe.
"""
import copy
import hashlib
import json
import math
import re
import secrets
from datetime import datetime, timedelta

ATTRS = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
ASI = {4, 8, 12, 16, 19}
SKILLS = dict(zip(
    ("Атлетика","Акробатика","Ловкость рук","Скрытность","Пилотирование","Выносливость","Анализ данных","Инженерия","Медицина","Наука","Расследование","Навигация","Внимательность","Проницательность","Выживание","Обман","Запугивание","Переговоры","Выступление"),
    ("STR","DEX","DEX","DEX","DEX","CON","INT","INT","INT","INT","INT","INT","WIS","WIS","WIS","CHA","CHA","CHA","CHA")))
ORIGINS = {
 "Гражданин центрального мира": (["Анализ данных","Переговоры"],["удостоверение","коммуникатор","деловая одежда"]),
 "Колонист": (["Выживание","Инженерия"],["набор полевого ремонта","защитный комбинезон"]),
 "Флотский ветеран": (["Атлетика","Внимательность"],["форма","медпакет"]),
 "Корпоративный сотрудник": (["Анализ данных","Проницательность"],["терминал"]),
 "Исследователь": (["Наука","Расследование"],["сканер образцов","полевой журнал"]),
 "Пограничный перевозчик": (["Пилотирование","Навигация"],["дорожный набор","навигационный терминал"]),
 "Выходец из независимой системы": (["Обман","Выживание"],["документы","дорожный набор"])}
# hit die, saves, elective skills, kit, mandatory expertise, expertise count
CLASSES = {
 "Оперативник": (8,["DEX","INT"],["Скрытность","Расследование","Обман","Ловкость рук","Внимательность","Пилотирование"],["пистолет","легкая броня","инструменты доступа"],[],2),
 "Штурмовик": (10,["STR","CON"],["Атлетика","Внимательность","Запугивание","Выживание","Пилотирование","Инженерия"],["карабин","легкая броня"],[],0),
 "Инженер": (8,["INT","CON"],["Инженерия","Анализ данных","Наука","Расследование","Медицина","Навигация"],["пистолет","защитный комбинезон","ремкомплект"],["Инженерия"],1),
 "Медик-исследователь": (8,["INT","WIS"],["Медицина","Наука","Проницательность","Анализ данных","Расследование","Выживание"],["пистолет","защитный комбинезон","медпакет"],[],0),
 "Пилот-навигатор": (8,["DEX","WIS"],["Пилотирование","Навигация","Внимательность","Инженерия","Акробатика","Выживание"],["пистолет","защитный комбинезон","пилотский терминал"],["Пилотирование"],1),
 "Переговорщик": (8,["CHA","WIS"],["Переговоры","Обман","Проницательность","Запугивание","Выступление","Анализ данных"],["пистолет","защитный комбинезон","коммуникатор"],["Переговоры"],2),
 "Резонант": (6,["WIS","CHA"],["Проницательность","Наука","Внимательность","Медицина","Расследование","Выживание"],["защитный комбинезон","диагностический браслет"],[],0)}
# AC, HP, maneuver, energy, sensors, minimum crew, standard crew, light/heavy/missile mounts, range ly
FLEET = {
 "Шаттл":(12,20,2,2,1,1,2,0,0,0,0),
 "Курьер":(14,45,3,3,2,1,4,1,0,0,10),
 "Грузовик":(12,80,0,4,1,2,12,1,0,0,15),
 "Лайнер":(13,160,0,5,2,8,60,0,0,0,20),
 "Буксир":(13,65,1,4,1,2,8,0,0,0,5),
 "Спасательное судно":(14,90,2,5,3,3,16,0,0,0,15),
 "Научное судно":(14,110,1,6,5,5,30,1,0,0,40),
 "Колониальный транспорт":(13,350,-1,12,4,20,150,2,0,0,150),
 "Сторожевик":(15,100,2,5,3,4,20,2,0,1,15),
 "Корвет":(16,130,3,6,4,6,35,2,1,1,30),
 "Фрегат":(17,200,2,8,5,12,86,3,2,2,40),
 "Эсминец":(18,300,2,12,5,20,140,4,3,3,45),
 "Крейсер":(19,480,1,18,6,40,280,5,5,5,50),
 "Линкор":(20,800,0,28,7,80,600,6,8,8,50),
 "Военный транспорт":(15,220,0,8,3,10,80,2,1,1,40),
 "Тендер":(14,260,-1,10,3,12,100,2,0,0,40)}
WEAPONS = {
 "нож":(4,0,20,"STR"), "телескопическая дубинка":(6,0,35,"STR"),
 "пистолет":(8,12,350,"DEX"), "карабин":(10,24,650,"DEX"),
 "винтовка":(12,10,900,"DEX"), "шокер":(6,6,250,"DEX")}
ARMOR={"защитный комбинезон":(11,99),"легкая броня":(12,99),"средняя броня":(14,2),"тяжелая броня":(17,0)}
MOTIVES=("выживание","безопасность","принадлежность","любовь","семья","долг","справедливость","познание","свобода","власть","богатство","признание","месть")
RELATIONS=("trust","respect","attachment","attraction","fear","loyalty","envy","suspicion")

def require(cond, message):
    if not cond:
        raise ValueError(message)

def integer(n, low=0, high=10**12):
    require(type(n) is int and low <= n <= high, "integer out of bounds")
    return n

def number(n, low=0, high=10**12):
    require(type(n) in (int,float) and math.isfinite(n) and low <= n <= high, "number out of bounds")
    return n

def nonempty(s):
    require(isinstance(s,str) and bool(s.strip()),"nonempty text required")
    return s

def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def mod(n):
    return (n-10)//2

def pb(level):
    return 2+(integer(level,1,20)-1)//4

def dice(expr):
    m=re.fullmatch(r"(\d{1,3})d(\d{1,4})([+-]\d{1,4})?",expr.strip().lower())
    require(m is not None,"use NdS+M")
    n,s,bonus=int(m[1]),int(m[2]),int(m[3] or 0)
    integer(n,1,100); integer(s,2,1000)
    rolls=[secrets.randbelow(s)+1 for _ in range(n)]
    return {"expression":expr,"dice":rolls,"modifier":bonus,"total":sum(rolls)+bonus}

def d20(bonus=0,dc=10,adv=False,dis=False,floor=1,attack=False):
    integer(bonus,-100,100);integer(dc,0,100);integer(floor,1,20)
    r=dice("2d20" if bool(adv)!=bool(dis) else "1d20")["dice"]
    raw=max(r) if adv and not dis else min(r) if dis and not adv else r[0]
    value=max(raw,floor)+bonus
    success=(raw==20 or (raw!=1 and value>=dc)) if attack else value>=dc
    return {"dice":r,"natural":raw,"modifier":bonus,"floor":floor,"total":value,"dc":dc,"success":success,"critical":attack and raw==20}

def resource_caps(c):
    caps = _base_caps(c)
    for cls, level, key, reset in (
        ("Оперативник",20,"precision_reroll","short"),
        ("Инженер",18,"engineering_reroll","long"),
        ("Пилот-навигатор",14,"maneuver_reroll","long"),
        ("Пилот-навигатор",20,"pilot_reroll","short"),
        ("Переговорщик",14,"conversation","short"),
        ("Переговорщик",18,"social_reroll","long")):
        if c["specialization"] == cls and c["level"] >= level:
            caps[key] = (1, reset)
    return caps

def _base_caps(c):
    l,k=c["level"],c["specialization"]
    if k=="Оперативник": return {"stealth_reroll":(1,"short")} if l>=14 else {}
    if k=="Штурмовик":return {"second_wind":(2 if l>=6 else 1,"short"),**({"action_surge":(2 if l>=13 else 1,"short")} if l>=2 else {}),**({"resolve":(3 if l>=14 else 2 if l>=9 else 1,"long" if l>=9 else "short")} if l>=3 else {}),**({"guard":(2,"short")} if l>=17 else {})}
    if k=="Инженер":return {"repair":(4 if l>=17 else 3 if l>=6 else 2,"long"),**({"protocol":(3 if l>=9 else 2,"long")} if l>=3 else {})}
    if k=="Медик-исследователь":return {"treat":(5 if l>=11 else 4 if l>=6 else 3,"long"),**({"emergency":(3 if l>=17 else 2 if l>=9 else 1,"long")} if l>=3 else {})}
    if k=="Пилот-навигатор":return {"evasion":(4 if l>=17 else 3 if l>=6 else 2,"short")} if l>=2 else {}
    if k=="Переговорщик":return {"inspiration":(pb(l),"short" if l>=9 else "long")}
    if k=="Резонант":
        cap=next(v for threshold,v in reversed([(1,2),(2,3),(5,5),(6,7),(9,9),(10,11),(11,13),(13,15),(15,17),(17,19),(20,20)]) if l>=threshold)
        return {"resonance":(cap,"long")}
    return {}

def derive(c):
    l=integer(c["level"],1,20); k=c["specialization"]; hit=CLASSES[k][0]
    c["modifiers"]={a:mod(v) for a,v in c["attributes"].items()}
    m=c["modifiers"];c["proficiency_bonus"]=pb(l)
    hp=max(1,hit+m["CON"])+(l-1)*max(1,hit//2+1+m["CON"])
    old=c.get("hp",{"max":0,"current":0})
    c["hp"]={"max":hp,"current":min(hp,max(0,old["current"]+hp-old["max"]))}
    oldhd=c.get("hit_dice",{"max":0,"remaining":0})
    c["hit_dice"]={"sides":hit,"max":l,"remaining":min(l,oldhd["remaining"]+l-oldhd["max"])}
    c["initiative"]=m["DEX"]+(2 if k=="Пилот-навигатор" else 0)
    c["passive_perception"]=10+m["WIS"]+pb(l)*(2 if "Внимательность" in c["expertise"] else 1 if "Внимательность" in c["skills"] else 0)
    c["speed_m"]=max(0,9-1.5*c["exhaustion"])
    armor=c.get("armor")
    ac=10+m["DEX"]
    if armor:
        a,cap=ARMOR[armor];ac=a+(0 if armor=="тяжелая броня" else min(cap,m["DEX"]))
        if c.get("style")=="defense":ac+=1
    c["ac"]=ac+(2 if c.get("shield") else 0)
    oldr=c.get("resources",{})
    c["resources"]={}
    for key,(cap,reset) in resource_caps(c).items():
        old=oldr.get(key,{"max":0,"current":0})
        c["resources"][key]={"max":cap,"current":min(cap,old["current"]+max(0,cap-old["max"])),"reset":reset}
    return c

def add_item(s,name,qty=1):
    nonempty(name);integer(qty,-10**9,10**9)
    item=s["inventory"].get(name,0)+qty
    require(item>=0,"insufficient inventory")
    if item:s["inventory"][name]=item
    else:s["inventory"].pop(name,None)

def creation(p):
    require(p.get("species","человек")=="человек","non-human requires separate agreed rules")
    k,o=p["specialization"],p["origin"]
    require(k in CLASSES and o in ORIGINS,"unknown class/origin")
    hit,saves,electives,kit,mandatory,expert_count=CLASSES[k]
    a=p["attributes_base"];b=p["attributes_bonus"]
    require(set(a)==set(ATTRS) and sorted(a.values())==[8,10,12,13,14,15] and all(type(v)is int for v in a.values()),"standard array required")
    require(set(b)<=set(ATTRS) and sorted(b.values()) in ([1,2],[1,1,1]) and all(type(v)is int for v in b.values()),"invalid bonuses")
    skills=p["skills"];ex=p.get("expertise",[])
    require(len(skills)==len(set(skills))==4 and set(skills)<=set(SKILLS) and set(ORIGINS[o][0])<=set(skills),"four distinct skills including origin")
    # Origin duplicates permit as many off-list substitutions as overlap with class list.
    selected=set(skills)-set(ORIGINS[o][0])
    require(len(selected-set(electives))<=len(set(electives)&set(ORIGINS[o][0])),"invalid elective skills")
    require(len(ex)==len(set(ex))==expert_count and set(ex)<=set(skills) and set(mandatory)<=set(ex),"invalid expertise")
    require(k!="Штурмовик" or p.get("style") in ("archery","defense"),"choose combat style")
    for field in ("name","citizenship","birthplace","goal","biography"):nonempty(p[field])
    integer(p["age"],18,200)
    require(isinstance(p["connections"],list) and len(p["connections"])==2 and all(isinstance(v,str) and v.strip() for v in p["connections"]) and len(set(p["connections"]))==2,"two distinct connections")
    c={key:copy.deepcopy(p[key]) for key in ("name","age","citizenship","birthplace","goal","biography","origin","specialization","connections")}
    for key in ("appearance","gender","language"): 
        if key in p:c[key]=copy.deepcopy(p[key])
    c.update(species="человек",level=1,attributes_base=copy.deepcopy(a),attributes_bonus=copy.deepcopy(b),attributes={key:a[key]+b.get(key,0) for key in ATTRS},skills=list(skills),expertise=list(ex),saves=list(saves),style=p.get("style") if k=="Штурмовик" else None,armor=next((x for x in kit if x in ARMOR),None),shield=False,exhaustion=0,conditions=[],dead=False,stable=False,death_saves={"success":0,"failure":0},milestones=[],weapons={x:{"loaded":WEAPONS[x][1],"spare":2*WEAPONS[x][1]} for x in kit if x in WEAPONS})
    return derive(c),ORIGINS[o][1]+kit

def validate(s):
    try:
        return _validate(s)
    except (KeyError, TypeError, IndexError, AttributeError, OverflowError) as err:
        raise ValueError(f"invalid state: {err}") from err

def _validate(s):
    require(s["schema_version"]==2 and s["ruleset"]=="PREDEL 2.0","unsupported schema")
    nonempty(s["campaign_id"]);integer(s["revision"]);integer(s["tick"]);integer(s["exchanges"]);integer(s["credits"])
    require(datetime.fromisoformat(s["epoch"]).tzinfo is None,"use naive campaign epoch")
    require(s["status"] in ("awaiting_character_creation","active","ended"),"status")
    require(s["character"] is not None or s["status"]=="awaiting_character_creation","missing character")
    require(s["status"]!="active" or bool(s["location"]),"missing location")
    for key in ("inventory","npcs","factions","facts","ships","obligations","projects","operations"):
        require(isinstance(s[key],dict),key)
    for key in ("messages","events","journal"):require(isinstance(s[key],list),key)
    for q in s["inventory"].values():integer(q,1)
    c=s["character"]
    require(datetime.fromisoformat(s["epoch"]).year == 2650, "invalid epoch")
    datetime.fromisoformat(s["epoch"]) + timedelta(seconds=s["tick"]*6)
    require(s["scene"] is None or isinstance(s["scene"],str),"scene")
    if s["location"] is not None: nonempty(s["location"])
    require(len(s["operations"]) == s["revision"], "missing transaction")
    versions=set()
    for entry in s["operations"].values():
        versions.add(integer(entry["revision"],1,s["revision"]))
        require(isinstance(entry["results"],list) and re.fullmatch("[a-f0-9]{64}",entry["fingerprint"]),"receipt")
    require(len(versions)==s["revision"],"duplicate revision")
    if c is not None:
        integer(c["level"],1,20);require(set(c["attributes"])==set(ATTRS),"attributes")
        for a in c["attributes"].values():integer(a,1,20)
        require(c["specialization"] in CLASSES and set(c["expertise"])<=set(c["skills"])<=set(SKILLS),"character skills")
        integer(c["hp"]["current"],0,c["hp"]["max"]);integer(c["exhaustion"],0,6)
        integer(c["hit_dice"]["remaining"],0,c["level"])
        require(len(c["milestones"]) == c["level"]-1 and len(set(c["milestones"]))==len(c["milestones"]), "milestones")
        for field in ("skills","expertise","saves"):
            require(len(set(c[field]))==len(c[field]),"duplicate "+field)
        hp=c["hp"]["current"]
        require(type(c["dead"]) is bool and type(c["stable"]) is bool,"life flags")
        require(not c["dead"] or hp==0,"dead with HP")
        require(not c["stable"] or (not hp and not c["dead"]),"invalid stability")
        require(c["exhaustion"]<6 or c["dead"],"fatal exhaustion")
        require(hp or c["dead"] or "unconscious" in c["conditions"],"missing unconscious")
        expected=derive(copy.deepcopy(c))
        for key in ("proficiency_bonus","modifiers","initiative","ac","passive_perception","speed_m","hp","hit_dice"):
            require(expected[key]==c[key],"derived field: "+key)
        require(set(c["resources"])==set(_base_caps(c)) or set(c["resources"])==set(expected["resources"]),"resource set")
        for key,r in c["resources"].items(): require(expected["resources"][key]==r,"resource cap")
        for side in ("success","failure"): integer(c["death_saves"][side],0,4)
        for key,r in c["resources"].items():integer(r["current"],0,r["max"])
        for name,w in c["weapons"].items():integer(w["loaded"],0,WEAPONS[name][1]);integer(w["spare"])
    for v in s["ships"].values():
        spec=FLEET[v["profile"]]
        require((v["max_hp"],v["max_energy"],v["range_max"],v["min_crew"])==(spec[1],spec[3],spec[10],spec[5]),"ship profile")
        if v["travel"] is not None:
            t=v["travel"]
            integer(t["remaining"],1,integer(t["ticks"],1))
            number(t["distance"],0.000001,v["range_max"])
            nonempty(t["destination"])
        integer(v["hp"],0,v["max_hp"]);integer(v["energy"],0,v["max_energy"])
        number(v["range_left"],0,v["range_max"]);number(v["supplies"])
        integer(v["missiles"]);integer(v["crew"]);integer(v["countermeasures"])
    ids=[e["id"] for e in s["events"]];require(len(ids)==len(set(ids)),"duplicate event")
    mids=[m["id"] for m in s["messages"]];require(len(mids)==len(set(mids)),"duplicate message")
    for e in s["events"]:
        integer(e["due_tick"]);require(e["status"] in ("pending","resolved","cancelled"),"event status")
    for m in s["messages"]:
        integer(m["due_tick"])
        require(m["status"] in ("transit","delivered","cancelled","read") and m["fact"] in s["facts"],"message")
        require(m["recipient"]=="player" or m["recipient"] in s["npcs"],"recipient")
    for p in s["npcs"].values():
        nonempty(p["name"])
        require(set(p["beliefs"])<=set(s["facts"]),"orphan belief")
        for rel in p["relations"].values():
            require(set(rel)<=set(RELATIONS),"relation axis")
            for val in rel.values(): integer(val,-5,5)
    for fact in s["facts"].values():
        nonempty(fact["summary"])
        require(fact["visibility"] in ("player","gm"),"fact visibility")
    for row in s["journal"]: nonempty(row["summary"]); integer(row["tick"],0,s["tick"])
    b=s["combat"]
    if b is not None:
        require(b["scale"] in ("ship","personal") and len(set(b["order"]))==len(b["order"])>=2,"combat")
        integer(b["round"],1);integer(b["index"],0,len(b["order"])-1)
        if "pending_round_ticks" in b: integer(b["pending_round_ticks"],1,4)
    if s.get("aboard"): require(s["aboard"] in s["ships"],"unknown vessel")
    return s

def blank(campaign_id="predel_2650"):
    return {"schema_version":2,"campaign_id":nonempty(campaign_id),"ruleset":"PREDEL 2.0","revision":0,"status":"awaiting_character_creation","epoch":"2650-01-01T00:00:00","tick":0,"character":None,"location":None,"inventory":{},"credits":0,"npcs":{},"factions":{},"facts":{},"messages":[],"events":[],"ships":{},"obligations":{},"projects":{},"journal":[],"operations":{},"combat":None,"scene":None,"exchanges":0}

def unique(mapping,key):
    nonempty(key);require(key not in mapping,"duplicate ID")

def advance(s,ticks):
    integer(ticks,0,10**10)
    start=s["tick"];target=start+ticks
    pending=[e["due_tick"] for e in s["events"] if e["status"]=="pending"]
    if pending:target=min(target,max(start,min(pending)))
    s["tick"]=target
    delivered=[]
    for m in sorted(s["messages"],key=lambda x:x["due_tick"]):
        if m["status"]=="transit" and m["due_tick"]<=target:
            m["status"]="delivered"
            delivered.append(m["id"])
            if m["recipient"] in s["npcs"]:
                npc=s["npcs"][m["recipient"]]
                if not npc.get("alive",True): continue
                remember(npc,m["fact"])
                npc["beliefs"][m["fact"]]={"source":m["sender"],"confidence":m["confidence"],"tick":m["due_tick"],"message":m["id"],"interpretation":m.get("account","")}
    due=[e["id"] for e in s["events"] if e["status"]=="pending" and e["due_tick"]<=target]
    return {"delivered":delivered,"elapsed":target-start,"remaining":ticks-(target-start),"due_events":due,"tick":target}

def remember(npc,fact):
    if fact in npc["beliefs"]:
        npc["history"].append({"fact":fact,"previous":copy.deepcopy(npc["beliefs"][fact]),"tick":npc["beliefs"][fact]["tick"]})

def damage(c,n,critical=False):
    integer(n);require(not c["dead"],"character dead")
    if n:
        c["stable"]=False
        c.pop("recovery",None)
    before=c["hp"]["current"];maximum=c["hp"]["max"]
    c["hp"]["current"]=max(0,before-n)
    if n and n-before>=maximum:c["dead"]=True
    elif n and before==0:
        c["stable"]=False;c["death_saves"]["failure"]+=2 if critical else 1
        if c["death_saves"]["failure"]>=3:c["dead"]=True
    if c["hp"]["current"]==0 and "unconscious" not in c["conditions"]:c["conditions"].append("unconscious")
    return c["hp"]

def heal(c,n):
    integer(n);require(not c["dead"],"dead cannot heal")
    c["hp"]["current"]=min(c["hp"]["max"],c["hp"]["current"]+n)
    if c["hp"]["current"]:
        c.pop("recovery",None)
        c["conditions"]=[x for x in c["conditions"] if x!="unconscious"]
        c["death_saves"]={"success":0,"failure":0};c["stable"]=False
    return c["hp"]

def spend_resource(c,name,amount=1):
    r=c["resources"][name];integer(amount,1);require(r["current"]>=amount,"resource depleted");r["current"]-=amount
    return r

def ship_damage(v,amount):
    integer(amount);before=v["hp"];v["hp"]=max(0,before-amount)
    new=[];fault_rolls=[]
    for threshold in (50,25):
        if v["hp"]*100<=v["max_hp"]*threshold and threshold not in v["thresholds"]:
            v["thresholds"].append(threshold)
            roll=dice("1d6")["total"]
            fault_rolls.append(roll)
            fault=("engine","engine","sensors","sensors","weapon","breach")[roll-1]
            v["faults"].append(fault);new.append(fault)
    return {"hp":v["hp"],"disabled":v["hp"]==0,"faults":new,"rolls":fault_rolls}

def public_view(s):
    # Explicit allowlist, not a secrecy filter for arbitrary GM prose.
    validate(s)
    character=copy.deepcopy(s["character"])
    if character:
        for key in list(character):
            if key not in ("name","age","citizenship","birthplace","goal","biography","origin","specialization","connections",
                           "appearance","gender","language","species","level","attributes_base","attributes_bonus","attributes",
                           "skills","expertise","saves","style","armor","shield","exhaustion","conditions","dead","stable",
                           "death_saves","weapons","modifiers","proficiency_bonus","hp","hit_dice","initiative","passive_perception",
                           "speed_m","ac","resources"):
                del character[key]
    return {"campaign_id":s["campaign_id"],"revision":s["revision"],"status":s["status"],"date":(datetime.fromisoformat(s["epoch"])+timedelta(seconds=s["tick"]*6)).isoformat(),"location":s["location"],"character":character,"credits":s["credits"],"inventory":copy.deepcopy(s["inventory"]),"scene":copy.deepcopy(s["scene"]),"journal":[{"tick":x["tick"],"summary":x["summary"]} for x in s["journal"][-12:]],"known_facts":[{"summary":v["summary"]} for k,v in s["facts"].items() if v["visibility"]=="player"]}

def effect(s,e):
    op=e["op"];c=s["character"]
    b=s["combat"]
    if s.get("aboard") and s["ships"][s["aboard"]]["travel"]:
        if op in ("advance","project_work","rest","ship_travel","recover","combat_start"):
            require(op=="ship_travel" and e["id"]==s["aboard"],"resume active journey first")
    if op in ("level_up","project_work","rest","recover","board","disembark","ship_service"):
        require(b is None,"finish combat first")
    if op in ("level_up","project_work","rest","reload","move","equip","second_wind","board","disembark","dash","surge"):
        require(c and c["hp"]["current"]>0 and "unconscious" not in c["conditions"],"incapacitated")
    if op in ("combat_next","combat_end","combat_use","combat_start","attack","reload","move","dash","surge","ship_attack","ship_round","ship_contact","ship_travel","rest","advance","project_work","recover"):
        require(not due_now(s),"resolve due events first")
    if op=="create_character":
        require(s["status"]=="awaiting_character_creation" and c is None,"character already exists")
        s["character"],kit=creation(e["choices"])
        s["credits"]=200
        for item in set(kit):add_item(s,item,5 if item in ("медпакет","ремкомплект") else 1)
        return {"name":s["character"]["name"]}
    if op=="activate":
        require(s["status"]=="awaiting_character_creation" and c and s["tick"]==0,"cannot activate")
        require(datetime.fromisoformat(e["epoch"]).year==2650,"start in 2650")
        s["epoch"]=e["epoch"];s["location"]=nonempty(e["location"]);s["status"]="active";return {}
    require(s["status"]=="active","campaign not active")
    if op=="end_campaign":
        require(not b and (c["dead"] or e.get("confirmed") is True),"confirm ending")
        s.update(status="ended",ending=nonempty(e["summary"]))
        return {}
    if op in EXTENSIONS: return EXTENSIONS[op](s,e)
    if op=="roll":return dice(e["expression"])
    if op=="check":
        skill=e.get("skill");a=e.get("attribute",SKILLS.get(skill))
        require(a in ATTRS and (skill is None or skill in SKILLS),"unknown skill")
        require(not c["dead"],"character dead")
        require(not e.get("save") or skill is None,"saves require attribute only")
        require(c["hp"]["current"] or e.get("save"),"unconscious")
        proficient=(a in c["saves"]) if e.get("save") else skill in c["skills"]
        mastery=2 if skill in c["expertise"] and not e.get("save") else int(proficient)
        b=c["modifiers"][a]+mastery*pb(c["level"])-2*c["exhaustion"]+integer(e.get("modifier",0),-30,30)
        floor=10 if (c["specialization"]=="Оперативник" and c["level"]>=10 and proficient and not e.get("save")) or (c["specialization"]=="Инженер" and c["level"]>=5 and skill=="Инженерия") or (c["specialization"]=="Пилот-навигатор" and c["level"]>=10 and skill=="Пилотирование") or (c["specialization"]=="Переговорщик" and c["level"]>=10 and skill=="Переговоры" and proficient) else 1
        return d20(b,e["dc"],e.get("adv"),e.get("dis"),floor)
    if op=="advance":
        require(s["combat"] is None,"advance time through combat rounds")
        return advance(s,e["ticks"])
    if op=="scene":
        s.pop("handoff",None)
        s["scene"]=nonempty(e["summary"])
        if "location" in e:s["location"]=nonempty(e["location"])
        return {}
    if op=="journal":
        s["journal"].append({"tick":s["tick"],"summary":nonempty(e["summary"])});return {}
    if op=="exchange":s["exchanges"]+=integer(e.get("count",1),1,100);return {}
    if op=="credits":
        delta=integer(e["delta"],-10**9,10**9);require(s["credits"]+delta>=0,"insufficient credits");s["credits"]+=delta;return s["credits"]
    if op=="item":
        name=e["name"]
        add_item(s,name,e["quantity"])
        if name not in s["inventory"] and name==c["armor"]:
            c["armor"]=None
            derive(c)
        if name in WEAPONS:
            if name not in s["inventory"]: c["weapons"].pop(name,None)
            else: c["weapons"].setdefault(name,{"loaded":0,"spare":0})
        return {}
    if op=="equip":
        name=e["armor"]
        require(name is None or (name in ARMOR and name in s["inventory"]),"missing armor")
        c["armor"]=name
        derive(c)
        return {"ac":c["ac"]}
    if op=="ammo":
        w=c["weapons"][e["weapon"]]
        w["spare"]=integer(w["spare"]+integer(e["delta"],-100000,100000))
        return w
    if op=="damage":return damage(c,e["amount"],e.get("critical",False))
    if op=="heal":return heal(c,e["amount"])
    if op=="resource":return spend_resource(c,e["name"],e.get("amount",1))
    if op=="exhaustion":
        c["exhaustion"]=integer(c["exhaustion"]+integer(e["delta"],-6,6),0,6)
        if c["exhaustion"]==6:c["dead"]=True;c["hp"]["current"]=0;c["stable"]=False;c.pop("recovery",None)
        derive(c);return c["exhaustion"]
    if op=="death_save":
        require(c["hp"]["current"]==0 and not c["dead"] and not c["stable"],"no death save")
        if b:
            turn(b)
            require(not b.get("death_save"),"already rolled")
            b["death_save"]=True
        r=dice("1d20");v=r["total"]
        if v==20:heal(c,1)
        else:
            c["death_saves"]["success"]+=int(v>=10)
            c["death_saves"]["failure"]+=2 if v==1 else int(v<10)
            if c["death_saves"]["failure"]>=3:c["dead"]=True
            if c["death_saves"]["success"]>=3:stabilize(c)
        return r
    if op=="rest":
        require(s["combat"] is None and not c["dead"],"cannot rest")
        kind=e["kind"];require(kind in ("short","long"),"rest kind")
        t=advance(s,600 if kind=="short" else 4800)
        if t["remaining"] or t["due_events"]:return {"completed":False,**t}
        for r in c["resources"].values():
            if kind=="long" or r["reset"]=="short":r["current"]=r["max"]
        rolls=[]
        if kind=="long":
            c.pop("short_recovery",None)
            heal(c,c["hp"]["max"])
            c["hit_dice"]["remaining"]=min(c["level"],c["hit_dice"]["remaining"]+max(1,(c["level"]-c["hit_dice"]["remaining"])//2))
            c["exhaustion"]=max(0,c["exhaustion"]-1);derive(c)
        else:
            n=integer(e.get("hit_dice",0),0,c["hit_dice"]["remaining"])
            for _ in range(n):
                roll=dice("1d"+str(c["hit_dice"]["sides"]))
                rolls.append(roll)
                heal(c,max(0,roll["total"]+c["modifiers"]["CON"]))
            k=c["specialization"]
            rec={"Переговорщик":("inspiration",5,1),"Резонант":("resonance",20,3),
                 "Инженер":("repair",20,1),"Медик-исследователь":("treat",20,1)}
            if k in rec and not c.get("short_recovery"):
                key,level,amount=rec[k]
                pool=c["resources"][key]
                if c["level"]>=level and pool["current"]<pool["max"]:
                    pool["current"]=min(pool["max"],pool["current"]+amount)
                    c["short_recovery"]=True
            c["hit_dice"]["remaining"]-=n
        return {"completed":True,"rolls":rolls,**t}
    if op=="level_up":
        require(not c["dead"] and c["level"]<20,"cannot level")
        milestone=nonempty(e["milestone"]);require(milestone not in c["milestones"],"duplicate milestone")
        l=c["level"]+1;b=e.get("asi",{})
        if l in ASI:
            require(set(b)<=set(ATTRS) and sorted(b.values()) in ([2],[1,1]) and all(type(v)is int for v in b.values()),"ASI required")
            for a,v in b.items():c["attributes"][a]=integer(c["attributes"][a]+v,1,20)
        else:require(not b,"no ASI at this level")
        k=c["specialization"];extra=e.get("expertise",[])
        count=2 if (l==6 and k in ("Оперативник","Переговорщик")) else 1 if l==10 and k=="Инженер" else 0
        if count:
            pool=set(c["skills"])-set(c["expertise"])
            if k=="Переговорщик":pool&={"Переговоры","Обман","Проницательность","Запугивание","Выступление"}
            if k=="Инженер":pool&={"Инженерия","Анализ данных","Наука","Расследование","Медицина","Навигация"}
            require(len(extra)==len(set(extra))==min(count,len(pool)) and set(extra)<=pool,"expertise selection")
            if k=="Переговорщик":require(set(extra)<=set(("Переговоры","Обман","Проницательность","Запугивание","Выступление")),"social expertise")
            if k=="Инженер":require(set(extra)<=set(("Инженерия","Анализ данных","Наука","Расследование","Медицина","Навигация")),"technical expertise")
        else:require(not extra,"no elective expertise")
        c["expertise"]+=extra
        for threshold,cls,skill in [(5,"Медик-исследователь","Медицина"),(7,"Медик-исследователь","Наука"),(7,"Пилот-навигатор","Навигация")]:
            if l==threshold and k==cls:
                if skill in c["skills"] and skill not in c["expertise"]:c["expertise"].append(skill)
                elif skill not in c["skills"]:c["skills"].append(skill)
        if l==15 and k=="Оперативник":
            c["saves"].append("WIS" if "WIS" not in c["saves"] else "CHA")
        c["level"]=l;c["milestones"].append(milestone);derive(c);return {"level":l,"hp":c["hp"]}
    if op=="npc":
        id=e["id"]
        require(id not in ("world","gm","player") and id not in s["factions"],"reserved actor")
        unique(s["npcs"],id);p=copy.deepcopy(e["profile"])
        require(p["tier"] in ("background","individual","major"),"tier");nonempty(p["name"])
        if p["tier"]!="background":
            for key in ("origin","profession","biography","voice","temperament","motive","fear","boundary","goal","location"):nonempty(p[key])
        p.update(beliefs={},relations={},history=[]);s["npcs"][id]=p;return {"id":id}
    if op=="npc_update":
        p=s["npcs"][e["id"]];changes=e["changes"]
        require(set(changes)<={"tier","name","origin","profession","biography","voice","temperament","motive","fear","boundary","goal","location","resources","plans","alive"},"invalid NPC update")
        candidate={**p,**copy.deepcopy(changes)}
        require(candidate["tier"] in ("background","individual","major"),"tier")
        if candidate["tier"]!="background":
            for key in ("origin","profession","biography","voice","temperament","motive","fear","boundary","goal","location"):nonempty(candidate[key])
        if "alive" in changes:require(type(changes["alive"]) is bool,"alive flag")
        p.update(copy.deepcopy(changes));p["history"].append({"tick":s["tick"],"reason":nonempty(e["reason"]),"changes":copy.deepcopy(changes)});return {}
    if op=="relation":
        p=s["npcs"][e["source"]];target=nonempty(e["target"])
        require(target=="player" or target in s["npcs"],"unknown target")
        axis=e["axis"];require(axis in RELATIONS,"unknown relation")
        rel=p["relations"].setdefault(target,{})
        rel[axis]=max(-5,min(5,rel.get(axis,0)+integer(e["delta"],-5,5)))
        p["history"].append({"tick":s["tick"],"reason":nonempty(e["reason"]),"relation":target,"axis":axis,"value":rel[axis]})
        return {"value":rel[axis]}
    if op=="faction":
        id=e["id"]
        require(id not in ("world","gm","player") and id not in s["npcs"],"reserved actor")
        unique(s["factions"],id);p=copy.deepcopy(e["profile"])
        for key in ("name","goal","resources","limits","plan"):nonempty(p[key])
        p["history"]=[];s["factions"][id]=p;return {}
    if op=="faction_update":
        p=s["factions"][e["id"]];require(set(e["changes"])<={"goal","resources","limits","plan","leaders","relations","status"},"invalid faction field")
        p.update(copy.deepcopy(e["changes"]));p["history"].append({"tick":s["tick"],"reason":nonempty(e["reason"]),"changes":copy.deepcopy(e["changes"])});return {}
    if op=="fact":
        unique(s["facts"],e["id"]);require(e["visibility"] in ("player","gm"),"visibility")
        s["facts"][e["id"]]={"summary":nonempty(e["summary"]),"source":nonempty(e["source"]),"tick":s["tick"],"visibility":e["visibility"]};return {}
    if op=="belief":
        require(e["fact"] in s["facts"],"unknown fact")
        remember(s["npcs"][e["npc"]],e["fact"])
        s["npcs"][e["npc"]]["beliefs"][e["fact"]]={"source":nonempty(e["source"]),"confidence":integer(e["confidence"],0,100),"tick":s["tick"],"interpretation":e.get("interpretation","")};return {}
    if op=="message":
        require(e["id"] not in [m["id"] for m in s["messages"]],"duplicate message")
        sender,recipient,fact=e["sender"],e["recipient"],e["fact"]
        require(recipient in s["npcs"] or recipient=="player","recipient")
        require(fact in s["facts"],"fact")
        require(sender=="gm" or (sender=="player" and s["facts"][fact]["visibility"]=="player") or (sender in s["npcs"] and s["npcs"][sender].get("alive",True) and fact in s["npcs"][sender]["beliefs"]),"sender lacks knowledge")
        s["messages"].append({"id":nonempty(e["id"]),"sender":sender,"recipient":recipient,"fact":fact,"channel":nonempty(e["channel"]),"due_tick":s["tick"]+integer(e["delay"],1),"confidence":integer(e.get("confidence",50),0,100),"status":"transit","account":e.get("account","")});return {}
    if op=="cancel_message":
        m=next(x for x in s["messages"] if x["id"]==e["id"]);require(m["status"]=="transit","message not in transit");m["status"]="cancelled";return {}
    if op=="reveal":
        require(e["fact"] in s["facts"],"unknown fact")
        s["facts"][e["fact"]]["visibility"]="player";return {}
    if op=="event":
        require(e["id"] not in [x["id"] for x in s["events"]],"duplicate event")
        require(e["actor"] in s["npcs"] or e["actor"] in s["factions"] or e["actor"]=="world","unknown actor")
        require(e.get("visibility","gm") in ("gm","player"),"visibility")
        s["events"].append({"id":nonempty(e["id"]),"due_tick":s["tick"]+integer(e["delay"],1),"actor":e["actor"],"summary":nonempty(e["summary"]),"visibility":e.get("visibility","gm"),"status":"pending"});return {}
    if op=="resolve_event":
        event=next(x for x in s["events"] if x["id"]==e["id"]);require(event["status"]=="pending" and event["due_tick"]<=s["tick"],"event not due")
        event["status"]="resolved";event["outcome"]=nonempty(e["outcome"])
        event["resolved_tick"]=s["tick"]
        actor=event["actor"]
        if actor in s["npcs"] or actor in s["factions"]:
            entity=s["npcs"].get(actor) or s["factions"][actor]
            entity["history"].append(dict(tick=s["tick"],event=e["id"],outcome=event["outcome"]))
        return {}
    if op=="obligation":
        unique(s["obligations"],e["id"]);require(e["direction"] in ("receive","pay"),"direction")
        s["obligations"][e["id"]]={"counterparty":nonempty(e["counterparty"]),"summary":nonempty(e["summary"]),"amount":integer(e["amount"]),"due_tick":s["tick"]+integer(e["delay"]),"direction":e["direction"],"status":"open"};return {}
    if op=="settle":
        p=s["obligations"][e["id"]];require(p["status"]=="open","already settled")
        delta=p["amount"]*(1 if p["direction"]=="receive" else -1);require(s["credits"]+delta>=0,"insufficient credits")
        s["credits"]+=delta;p["status"]="settled";p["settled_tick"]=s["tick"];return {}
    if op=="project":
        unique(s["projects"],e["id"]);s["projects"][e["id"]]={"goal":nonempty(e["goal"]),"target":integer(e["target"],1),"progress":0,"status":"open"};return {}
    if op=="project_work":
        p=s["projects"][e["id"]];require(p["status"]=="open","closed project")
        t=advance(s,integer(e["ticks"],1))
        if t["remaining"] or t["due_events"]:return {"completed":False,**t}
        r=effect(s,{"op":"check","skill":e["skill"],"dc":e["dc"]})
        if r["success"]:p["progress"]=min(p["target"],p["progress"]+integer(e.get("points",1),1))
        if p["progress"]==p["target"]:p["status"]="complete"
        return {"roll":r,"progress":p["progress"],"status":p["status"]}
    if op=="reload":
        use_slot(s,"bonus")
        w=c["weapons"][e["weapon"]];cap=WEAPONS[e["weapon"]][1]
        require(cap>0 and w["loaded"]<cap and w["spare"]>0,"cannot reload")
        n=min(cap-w["loaded"],w["spare"]);w["loaded"]+=n;w["spare"]-=n;return w
    if op=="attack":
        name=e["weapon"];w=c["weapons"][name];sides,cap,_,attr=WEAPONS[name]
        require(not c["dead"] and c["hp"]["current"]>0,"cannot attack")
        attack_slot(s,e)
        require(s["inventory"].get(name,0)>0,"item absent")
        require(e.get("cover",0) in (0,2,5),"invalid cover")
        if e.get("precision"):
            require(c["specialization"]=="Оперативник" and not (b and b.get("precision")),"precision unavailable")
            require((e.get("adv") and not e.get("dis")) or (e.get("ally_near") and (not e.get("dis") or e.get("adv"))),"precision conditions")
        require(not e.get("full_cover"),"full cover")
        if cap:require(w["loaded"]>0,"empty weapon");w["loaded"]-=1
        b=c["modifiers"][attr]+(pb(c["level"]) if e.get("proficient",True) else 0)-2*c["exhaustion"]+(2 if c.get("style")=="archery" and cap else 0)
        r=d20(b,integer(e["ac"],1,50)+integer(e.get("cover",0),0,5),e.get("adv"),e.get("dis"),attack=True)
        if r["success"]:
            dmg=dice(str(2 if r["critical"] else 1)+"d"+str(sides));r["damage_dice"]=dmg["dice"];r["damage"]=max(0,dmg["total"]+c["modifiers"][attr])
            if e.get("precision"):
                count=((c["level"]+1)//2)*(2 if r["critical"] else 1)
                r["precision"]=dice(str(count)+"d6")
                r["damage"]=max(0,dmg["total"]+c["modifiers"][attr]+r["precision"]["total"])
                if s["combat"]:s["combat"]["precision"]=True
        else:r["damage"]=0
        return r
    if op=="combat_start":
        require(s["combat"] is None,"combat already active")
        participants=e["participants"];require(isinstance(participants,dict) and len(participants)>=2,"participants")
        participants=dict(participants)
        if "player" in participants and e.get("scale","personal")=="personal":
            participants["player"]=c["initiative"]-2*c["exhaustion"]
            if c["specialization"]=="Переговорщик" and c["level"]==20:
                pool=c["resources"]["inspiration"]
                pool["current"]=max(1,pool["current"])
        if e.get("scale")=="ship":
            for key in participants.keys() & s["ships"].keys():
                v=s["ships"][key]
                require(not v["travel"],"ship in transit")
                v.update(energy=v["max_energy"],posts_used=[],contacts=[],repair_used=False,locks=[])
        rolls={k:d20(integer(v,-20,30),0) for k,v in participants.items()}
        order=sorted(rolls,key=lambda k:(-rolls[k]["total"],-participants[k],k))
        scale=e.get("scale","personal");require(scale in ("personal","ship"),"scale")
        s["combat"]={"order":order,"round":1,"index":0,"scale":scale,"spent":{},"rolls":rolls};return rolls
    if op=="combat_use":
        b=s["combat"];require(b is not None,"no combat")
        actor=e["actor"];slot=e["slot"];require(actor in b["order"] and slot in ("action","bonus","reaction"),"slot")
        require(slot=="reaction" or actor==b["order"][b["index"]],"not your turn")
        if actor=="player":require(c["hp"]["current"]>0,"incapacitated")
        used=b["spent"].setdefault(actor,[])
        if actor=="player" and slot=="action" and b.get("surged") and slot in used:
            slot="extra_action"
        require(slot not in used,"slot spent")
        used.append(slot)
        return {}
    if op=="combat_next":
        b=s["combat"];require(b is not None,"no combat")
        if b["scale"]=="personal" and b["order"][b["index"]]=="player":
            require(c["hp"]["current"] or c["dead"] or c["stable"] or b.get("death_save"),"death save required")
        result={}
        i=b["index"]+1
        if i==len(b["order"]):
            result=advance(s,b.get("pending_round_ticks",5 if b["scale"]=="ship" else 1))
            if result["remaining"]:
                b["pending_round_ticks"]=result["remaining"]
                return {"turn":b["order"][b["index"]],"round":b["round"],**result}
            b.pop("pending_round_ticks",None)
            b["round"]+=1;i=0
            if b["scale"]=="ship":
                for key in set(b["order"]) & set(s["ships"]):
                    v=s["ships"][key]
                    v.update(energy=v["max_energy"],posts_used=[])
        for key in ("extra_m","moved","attacks_left","precision","surged","death_save"):
            b.pop(key,None)
        b["index"]=i;b["spent"][b["order"][i]]=[]
        return {"turn":b["order"][i],"round":b["round"],**result}
    if op=="combat_end":
        require(s["combat"] is not None,"no combat")
        require(not b.get("pending_round_ticks"),"unfinished round")
        s["combat"]=None;return {}
    if op=="ship_create":
        unique(s["ships"],e["id"]);profile=e["profile"];ac,hp,maneuver,energy,sensors,mincrew,norm,light,heavy,missile,rng=FLEET[profile]
        crew=integer(e["crew"],0,100000)
        s["ships"][e["id"]]={"name":nonempty(e["name"]),"profile":profile,"owner":nonempty(e["owner"]),"ac":ac,"hp":hp,"max_hp":hp,"maneuver":maneuver,"energy":energy,"max_energy":energy,"sensors":sensors,"crew":crew,"min_crew":mincrew,"normal_crew":norm,"mounts":{"light":light,"heavy":heavy,"missile":missile},"missiles":missile*6,"countermeasures":6 if light+heavy+missile else 0,"range_left":rng,"range_max":rng,"supplies":number(e.get("supplies",crew*30)),"faults":[],"thresholds":[],"posts_used":[],"contacts":[],"repair_used":False,"travel":None};return {}
    if op in ("ship_round","ship_contact","ship_attack"):
        v=s["ships"][e["id"]]
        require(not v["travel"] and v["hp"]>0 and v["crew"]>=v["min_crew"],"inactive vessel")
        if op!="ship_round":
            require(e["target"]!=e["id"] and e["target"] in s["ships"],"invalid target")
            require(not s["ships"][e["target"]]["travel"],"target in transit")
        if b:
            require(b["scale"]=="ship" and b["order"][b["index"]]==e["id"] and e.get("target") in b["order"],"wrong ship turn")
    if op=="ship_round":
        require(not b,"round reset is automatic")
        v=s["ships"][e["id"]];require(v["hp"]>0,"disabled")
        v["energy"]=v["max_energy"];v["posts_used"]=[];return {}
    if op=="ship_damage":return ship_damage(s["ships"][e["id"]],e["amount"])
    if op=="ship_contact":
        v=s["ships"][e["id"]];target=e["target"];require(target in s["ships"],"unknown ship")
        require("sensors" not in v["posts_used"] and len(v["posts_used"])<v["crew"],"sensor post spent")
        v["posts_used"].append("sensors")
        r=d20(integer(e["bonus"],-30,30)+v["sensors"]-2*v["faults"].count("sensors"),e["dc"])
        if r["total"]>=r["dc"]+5 and target not in v.setdefault("locks",[]):v["locks"].append(target)
        if r["success"] and target not in v["contacts"]:v["contacts"].append(target)
        return r
    if op=="ship_attack":
        v=s["ships"][e["id"]];target=s["ships"][e["target"]];mount=e["mount"];i=integer(e["index"],1,v["mounts"][mount])
        post=mount+str(i);require(v["hp"]>0 and v["crew"]>=v["min_crew"] and len(v["posts_used"])<v["crew"],"no operational crew")
        require(e["target"] in v["contacts"] and post not in v["posts_used"],"no contact or post spent")
        posts=[kind+str(n+1) for kind in ("light","heavy","missile") for n in range(v["mounts"][kind])]
        require(post not in posts[:v["faults"].count("weapon")],"weapon fault")
        zone=e["zone"];require(zone in ("contact","near","medium"),"use scheduled missile for long range")
        cost=1 if mount=="light" else 2;require(v["energy"]>=cost,"energy")
        if mount=="missile":require(v["missiles"]>0,"no missile");v["missiles"]-=1
        v["energy"]-=cost;v["posts_used"].append(post)
        extra=0
        if e["target"] in v.get("locks",[]):
            v["locks"].remove(e["target"])
            extra=2
        r=d20(integer(e["bonus"],-30,30)+extra+(v["sensors"]-2*v["faults"].count("sensors") if e.get("lock") else 0),target["ac"]+integer(e.get("defense",0),0,10),dis=mount!="missile" and zone=="medium",attack=True)
        if r["success"]:
            n,side={"light":(2,8),"heavy":(4,8),"missile":(5,10)}[mount]
            dmg=dice(str(n*(2 if r["critical"] else 1))+"d"+str(side));r["damage_roll"]=dmg;r["damage"]=ship_damage(target,dmg["total"])
        return r
    if op=="ship_travel":
        require(s["combat"] is None,"cannot shift in combat")
        v=s["ships"][e["id"]];require(v["hp"]>0 and v["crew"]>=v["min_crew"],"disabled or insufficient crew")
        if not v["travel"]:require("engine" not in v["faults"],"engine fault")
        if v["travel"] is not None: require(set(e)=={"op","id"},"resume with id only")
        if v["travel"] is None:
            distance=number(e["distance"],0.000001,v["range_left"]);speed=number(e.get("speed",.364),.000001,10)
            require(e.get("route_confirmed") is True,"route not confirmed")
            ticks=math.ceil(distance/speed*14400)
            require(v["supplies"]>=v["crew"]*ticks/14400,"insufficient supplies")
            v["travel"]={"distance":distance,"ticks":ticks,"remaining":ticks,"destination":nonempty(e["destination"])}
        t=v["travel"]
        require(v["supplies"]+1e-8>=v["crew"]*t["remaining"]/14400,"insufficient supplies")
        r=advance(s,t["remaining"])
        fraction=r["elapsed"]/t["ticks"];v["supplies"]=max(0,v["supplies"]-v["crew"]*r["elapsed"]/14400);v["range_left"]=max(0,v["range_left"]-t["distance"]*fraction);t["remaining"]=r["remaining"]
        if not t["remaining"]:
            v["location"]=t["destination"]
            v["travel"]=None
        if s.get("aboard")==e["id"]:
            s["location"]=v["location"] if not v["travel"] else v["name"]+" · в сдвиге"
        return {"completed":v["travel"] is None,**r}
    raise ValueError("unknown operation: "+op)

def play(state,at,op_id,effects):
    validate(state);nonempty(op_id);integer(at)
    require(isinstance(effects,list) and 1<=len(effects)<=100,"effects batch 1..100")
    fingerprint=digest({"at":at,"effects":effects})
    if op_id in state["operations"]:
        prior=state["operations"][op_id];require(prior["fingerprint"]==fingerprint,"operation ID reused with different request")
        return {"state":copy.deepcopy(state),"results":copy.deepcopy(prior["results"]),"replayed":True,"skipped":len(effects)-len(prior["results"]),"revision":state["revision"]}
    require(at==state["revision"],"stale revision")
    s=copy.deepcopy(state);results=[]
    if s["character"] and set(s["character"]["resources"])!=set(resource_caps(s["character"])):
        derive(s["character"])
    for e in copy.deepcopy(effects):
        try:
            result=copy.deepcopy(effect(s,e))
        except (KeyError,StopIteration,TypeError,AttributeError,IndexError,OverflowError) as err:
            raise ValueError(f"invalid operation #{len(results)+1}: {err}") from err
        results.append(result)
        if isinstance(result,dict) and (result.get("due_events") or result.get("remaining") or result.get("completed") is False):
            break
    s["revision"]+=1;s["operations"][op_id]={"fingerprint":fingerprint,"revision":s["revision"],"results":copy.deepcopy(results)}
    validate(s);digest(s)
    return {"state":s,"results":results,"replayed":False,"skipped":len(effects)-len(results),"revision":s["revision"]}

def export_save(s):
    validate(s);return json.dumps({"format":"PREDEL-2","sha256":digest(s),"state":s},ensure_ascii=False,indent=2,allow_nan=False)

def import_save(raw,campaign_id=None,min_revision=0):
    envelope=json.loads(raw);require(envelope["format"]=="PREDEL-2","format")
    s=envelope["state"];require(digest(s)==envelope["sha256"],"checksum mismatch")
    validate(s);require(campaign_id is None or s["campaign_id"]==campaign_id,"different campaign")
    require(s["revision"]>=min_revision,"older than confirmed state")
    return s

# Runtime 2.1. Only public_view may be used for player-facing summaries.
def due_now(s):
    return [e["id"] for e in s["events"] if e["status"]=="pending" and e["due_tick"]<=s["tick"]]

def briefing(s,confirmed_exchanges=0):
    """Private handoff for a new GM session. Does not advance the clock."""
    validate(s)
    integer(confirmed_exchanges,0,s["exchanges"])
    queue=sorted((x for x in s["events"] if x["status"]=="pending"),key=lambda x:x["due_tick"])
    scheduled={x["actor"] for x in queue}
    actors={k for k,p in s["npcs"].items() if p["tier"]=="major" and p.get("alive",True)}
    actors.update(k for k,p in s["factions"].items() if p.get("status","active")=="active")
    return copy.deepcopy(dict(
        revision=s["revision"],tick=s["tick"],scene=s["scene"],location=s["location"],
        pending_decision=s.get("handoff"),combat=s["combat"],due=due_now(s),
        next_events=queue[:5],unscheduled=sorted(actors-scheduled),
        inbox=[m for m in s["messages"] if m["recipient"]=="player" and m["status"]=="delivered"],
        debts_due=[k for k,p in s["obligations"].items() if p["status"]=="open" and p["due_tick"]<=s["tick"]],
        flights={k:v["travel"] for k,v in s["ships"].items() if v["travel"]},
        checkpoint_due=s["exchanges"]-confirmed_exchanges>=10))

def handoff(s,e):
    s["handoff"]={k:nonempty(e[k]) for k in ("last_line","pending","stakes")}
    s["handoff"]["tick"]=s["tick"]
    return {}

def read_message(s,e):
    m=next(x for x in s["messages"] if x["id"]==e["id"])
    require(m["recipient"]=="player" and m["status"]=="delivered","not in inbox")
    # Keep the objective GM fact private. Record what was actually said.
    summary=nonempty(e["summary"])
    m.update(status="read",read_tick=s["tick"])
    s["journal"].append({"tick":s["tick"],"summary":summary})
    return {"summary":summary}

def cancel_event(s,e):
    event=next(x for x in s["events"] if x["id"]==e["id"])
    require(event["status"]=="pending" and event["due_tick"]>s["tick"],"already due")
    event.update(status="cancelled",reason=nonempty(e["reason"]),cancelled_tick=s["tick"])
    return {}

def turn(b):
    require(b and b["scale"]=="personal" and b["order"][b["index"]]=="player","not player turn")

def use_slot(s,name):
    if s["combat"]: effect(s,dict(op="combat_use",actor="player",slot=name))

def movement(s,e):
    b=s["combat"]; turn(b)
    speed=s["character"]["speed_m"]
    if e["op"]=="dash":
        bonus=e.get("bonus",False)
        if bonus:
            c=s["character"]
            require(c["specialization"]=="Оперативник" and c["level"]>=2,"no bonus dash")
        use_slot(s,"bonus" if bonus else "action")
        b["extra_m"]=b.get("extra_m",0)+speed
    else:
        b["moved"]=b.get("moved",0)+number(e["meters"],0.000001)
    left=speed+b.get("extra_m",0)-b.get("moved",0)
    require(left>=0,"speed exceeded")
    return {"left_m":left}

def attack_slot(s,e):
    b=s["combat"]
    if not b: return
    if e.get("reaction"):
        require(nonempty(e["trigger"]),"trigger")
        use_slot(s,"reaction")
        return
    turn(b)
    if not b.get("attacks_left"):
        use_slot(s,"action")
        c=s["character"]
        b["attacks_left"]=1+sum(c["level"]>=l for l in (5,11,20)) if c["specialization"]=="Штурмовик" else 1
    b["attacks_left"]-=1

def soldier(s,e):
    b=s["combat"];c=s["character"]
    require(c["specialization"]=="Штурмовик","wrong class")
    if e["op"]=="surge":
        turn(b)
        require(not b.get("surged"),"once per turn")
        spend_resource(c,"action_surge")
        b["surged"]=True
        return {}
    use_slot(s,"bonus")
    spend_resource(c,"second_wind")
    r=dice("1d10+"+str(c["level"]))
    return {"roll":r,"hp":heal(c,r["total"])}

def stabilize(c):
    require(not c["dead"] and not c["hp"]["current"] and not c["stable"],"cannot stabilize")
    c.update(stable=True,death_saves={"success":0,"failure":0})
    return {}

def recover(s,e):
    c=s["character"]
    require(c["stable"] and e.get("safe") is True,"safe recovery required")
    if "recovery" not in c:
        roll=dice("1d4")
        c["recovery"]={"roll":roll,"remaining":600*roll["total"]}
    rec=c["recovery"]
    t=advance(s,rec["remaining"])
    rec["remaining"]=t["remaining"]
    if not t["remaining"] and not t["due_events"]: heal(c,1)
    return dict(t,roll=rec["roll"],completed=not c["stable"])

def ship_support(s,e):
    v=s["ships"][e["id"]]
    require(not v["travel"],"in transit")
    if e["op"]=="board":
        require(not s.get("aboard") and e.get("access") is True,"boarding")
        require(v.get("location",s["location"])==s["location"],"different location")
        v["location"]=s["location"]
        s["aboard"]=e["id"]
    elif e["op"]=="disembark":
        require(s.get("aboard")==e["id"],"wrong vessel")
        s.pop("aboard")
        s["location"]=v["location"]
    else:
        require(e.get("docked") is True,"dock required")
        cost=integer(e["cost"])
        require(s["credits"]>=cost,"insufficient credits")
        nonempty(e["reason"])
        s["credits"]-=cost
        v["supplies"]+=number(e.get("supplies",0))
        v["range_left"]+=number(e.get("range",0),0,v["range_max"]-v["range_left"])
        if e.get("overhaul"):
            v.update(hp=v["max_hp"],faults=[],thresholds=[])
        v.setdefault("service",[]).append(dict(tick=s["tick"],reason=e["reason"],cost=cost))
    return {}

EXTENSIONS={"move":movement,"dash":movement,"surge":soldier,"second_wind":soldier,
            "stabilize":lambda s,e:stabilize(s["character"]),"recover":recover,
            "handoff":handoff,"read_message":read_message,"cancel_event":cancel_event,
            "board":ship_support,"disembark":ship_support,"ship_service":ship_support}

def checkpoint(base, local, remote):
    """Prepare a raw GitHub state.json. Caller must still CAS on the read blob SHA."""
    for state in (base,local,remote): validate(state)
    require(local["campaign_id"]==base["campaign_id"]==remote["campaign_id"],"different campaign")
    require(local["revision"]>=base["revision"],"rollback")
    require(all(local["operations"].get(k)==v for k,v in base["operations"].items()),"divergent history")
    if local["revision"]==base["revision"]:
        require(digest(local)==digest(base),"untracked change")
    if digest(remote)==digest(local): return None
    require(digest(remote)==digest(base),"remote conflict")
    return json.dumps(local,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n"

def resume(remote,raw=None):
    """Return a copy, never silently merge independent runs."""
    validate(remote)
    if raw is None: return copy.deepcopy(remote)
    candidate=import_save(raw,remote["campaign_id"],remote["revision"])
    checkpoint(remote,candidate,remote)
    return candidate

def plan(s,e):
    actor=e["actor"]
    require(actor in s["npcs"] or actor in s["factions"],"unknown planner")
    if actor in s["npcs"]:
        require(s["npcs"][actor].get("alive",True),"deceased planner")
        require(set(e.get("requires",[]))<=set(s["npcs"][actor]["beliefs"]),"unknown premise")
    else:
        require(not e.get("requires"),"record organization sources separately")
    effect(s,{**e,"op":"event","visibility":"gm"})
    ev=s["events"][-1]
    ev.update(condition=nonempty(e["condition"]),obstacle=nonempty(e["obstacle"]),
              consequence=nonempty(e["consequence"]),requires=list(e.get("requires",[])))
    return {"due_tick":ev["due_tick"]}

def perspective(s,npc_id):
    """An NPC's account, without omniscient fact text or other NPC histories."""
    p=s["npcs"][npc_id]
    result={k:p[k] for k in ("name","voice","temperament","profession","goal","fear","boundary","location","relations","beliefs") if k in p}
    return copy.deepcopy(result)

EXTENSIONS["plan"]=plan

def stop_travel(s,e):
    v=s["ships"][e["id"]]
    require(v["travel"] and e.get("possible") is True,"exit must be possible")
    leg=v["travel"]
    v["location"]=nonempty(e["location"])
    v["travel"]=None
    if e["id"]==s.get("aboard"):s["location"]=v["location"]
    return dict(reason=nonempty(e["reason"]),destination=leg["destination"],
                distance_left=leg["distance"]*leg["remaining"]/leg["ticks"])

EXTENSIONS["stop_travel"]=stop_travel
