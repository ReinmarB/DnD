import copy
import json
import unittest
from unittest.mock import patch
import predel as p
from test_predel import active, choices, run

def event(delay=5,key="x"):
    return dict(op="event",actor="world",delay=delay,id=key,summary="private")

def ship(kind="Курьер",key="v"):
    return dict(op="ship_create",profile=kind,id=key,crew=p.FLEET[kind][6],name=key,owner="npc")

def fight(k="Оперативник",state=None):
    with patch("predel.secrets.randbelow",return_value=9):
        return run(state or active(k),dict(op="combat_start",participants={"player":0,"other":-10}))

def rise(k,top):
    s=active(k)
    for i in range(2,top+1):
        a=next(key for key in p.ATTRS if s["character"]["attributes"][key]<=18)
        s=run(s,dict(op="level_up",milestone=str(i),asi={a:2} if i in p.ASI else {}))
    return s

go=dict(op="ship_travel",id="v",distance=.364,destination="B",route_confirmed=True)
next_turn=dict(op="combat_next")
resolve=dict(op="resolve_event",id="x",outcome="closed")
strike=dict(op="attack",weapon="пистолет",ac=12)
npc=dict(op="npc",id="n",profile={"name":"N","tier":"background"})
fact=dict(op="fact",id="f",source="GM",visibility="gm",summary="secret")
msg=dict(op="message",id="m",sender="gm",recipient="n",fact="f",channel="relay",delay=5)
plan=dict(op="plan",actor="n",id="a",summary="private",condition="access",obstacle="time",consequence="lost",delay=10,requires=["f"])

class Runtime(unittest.TestCase):
    def reject(self,s,*effects):
        before=p.digest(s)
        with self.assertRaises(ValueError):run(s,*effects)
        self.assertEqual(p.digest(s),before)

    def test_origins(self):
        for k,cls in p.CLASSES.items():
            for o,origin in p.ORIGINS.items():
                with self.subTest(k=k,o=o):
                    data=choices(k)
                    skills=list(dict.fromkeys(origin[0]+cls[4]+cls[2]))[:4]
                    data.update(origin=o,skills=skills,expertise=list(dict.fromkeys(cls[4]+skills))[:cls[5]])
                    s=run(p.blank(),dict(op="create_character",choices=data))
                    self.assertEqual(s["character"]["skills"],skills)

    def test_snapshot(self):
        s=active()
        r=p.play(s,1,"mixed",[dict(op="damage",amount=2),dict(op="heal",amount=1)])
        self.assertEqual(r["results"][0]["current"],s["character"]["hp"]["current"]-2)
        r["results"][1]["current"]=0
        p.validate(r["state"])
        self.assertGreater(r["state"]["character"]["hp"]["current"],0)

    def test_halt(self):
        s=run(active(),event(),event(key="y"))
        fx=[dict(op="advance",ticks=10),dict(op="credits",delta=500)]
        r=p.play(s,2,"halt",fx)
        self.assertEqual(r["skipped"],1)
        s=r["state"]
        self.assertEqual(s["credits"],200)
        self.assertEqual(p.play(s,2,"halt",fx)["skipped"],1)
        self.reject(s,resolve,dict(op="advance",ticks=5))
        s=run(s,resolve,dict(resolve,id="y"),dict(op="advance",ticks=5))
        self.assertEqual(s["tick"],10)

    def test_projection(self):
        s=run(active(),npc,fact,msg,dict(msg,id="b",delay=2,confidence=30),dict(op="advance",ticks=6))
        self.assertEqual(s["npcs"]["n"]["beliefs"]["f"]["tick"],5)
        self.assertEqual(s["npcs"]["n"]["history"][0]["previous"]["confidence"],30)
        self.assertNotIn("secret",str(p.perspective(s,"n")))
        self.assertNotIn("secret",str(p.public_view(s)))

    def test_mail(self):
        s=run(active(),fact,dict(msg,recipient="player",account="rumor"))
        read=dict(op="read_message",id="m",summary="rumor")
        self.reject(s,read)
        s=run(s,dict(op="advance",ticks=5))
        self.assertEqual(len(p.briefing(s)["inbox"]),1)
        s=run(s,read)
        self.assertNotIn("secret",str(p.public_view(s)))
        self.assertIn("rumor",str(p.public_view(s)))
        self.reject(s,read)

    def test_planner(self):
        s=run(active(),npc,fact,msg)
        self.reject(s,plan)
        s=run(s,dict(op="advance",ticks=5),plan,dict(op="cancel_event",id="a",reason="changed"))
        self.assertEqual(p.briefing(s)["next_events"],[])

    def test_turn(self):
        s=fight()
        s=run(s,dict(op="move",meters=9),strike,dict(op="reload",weapon="пистолет"))
        self.reject(s,dict(op="move",meters=.1))
        self.reject(s,strike)
        self.reject(s,dict(op="combat_use",actor="player",slot="bonus"))
        self.reject(s,next_turn,strike)
        run(s,next_turn,next_turn,strike)

    def test_dash(self):
        s=run(fight(),dict(op="dash"),dict(op="move",meters=18))
        self.reject(s,strike)
        self.reject(s,dict(op="move",meters=1))

    def test_surge(self):
        for level,hits in [(5,2),(11,3),(20,4)]:
            s=fight(state=rise("Штурмовик",level))
            a=dict(strike,weapon="карабин")
            s=run(s,*[a]*hits)
            self.reject(s,a)
            s=run(s,dict(op="surge"),*[a]*hits)
            self.reject(s,a)
            self.reject(s,dict(op="surge"))

    def test_crit(self):
        s=fight()
        self.reject(s,dict(strike,precision=True))
        with patch("predel.secrets.randbelow",side_effect=[19,0,1,1,2,2]):
            r=p.play(s,2,"crit",[dict(strike,adv=True,precision=True)])
        self.assertEqual(r["results"][0]["precision"]["dice"],[3,3])

    def test_inventory(self):
        s=run(active(),dict(op="item",name="пистолет",quantity=-1))
        self.reject(s,strike)
        s=run(s,dict(op="item",name="пистолет",quantity=1))
        self.reject(s,strike)
        run(s,dict(op="ammo",weapon="пистолет",delta=5),dict(op="reload",weapon="пистолет"),strike)

    def test_project_time(self):
        s=run(fight(),dict(op="project",id="p",goal="test",target=1))
        self.reject(s,dict(op="project_work",id="p",ticks=100,skill="Наука",dc=15))

    def test_unconscious(self):
        s=fight()
        s=run(s,dict(op="damage",amount=s["character"]["hp"]["max"]))
        self.reject(s,next_turn)
        with patch("predel.secrets.randbelow",return_value=10):
            s=run(s,dict(op="death_save"))
        self.reject(s,dict(op="death_save"))
        self.reject(s,dict(op="combat_end"),dict(op="level_up",milestone="test"))
        self.reject(s,dict(op="combat_end"),dict(op="rest",kind="long"))

    def test_recovery(self):
        s=active()
        s=run(s,dict(op="damage",amount=s["character"]["hp"]["max"]),dict(op="stabilize"),event())
        safe=dict(op="recover",safe=True)
        with patch("predel.secrets.randbelow",return_value=1):s=run(s,safe)
        with patch("predel.secrets.randbelow",side_effect=AssertionError):s=run(s,resolve,safe)
        self.assertEqual((s["tick"],s["character"]["hp"]["current"]),(1200,1))

    def test_refresh(self):
        for k,name,l,n in [("Переговорщик","inspiration",5,1),("Резонант","resonance",20,3),("Медик-исследователь","treat",20,1)]:
            s=rise(k,l)
            pool=s["character"]["resources"][name]
            s=run(s,dict(op="resource",name=name,amount=pool["max"]),*[dict(op="rest",kind="short")]*2)
            self.assertEqual(s["character"]["resources"][name]["current"],n)

    def test_fleet_routes(self):
        for k in p.FLEET:
            with self.subTest(k=k):
                s=run(active(),ship(k),dict(op="board",id="v",access=True),event())
                if k=="Шаттл":
                    self.reject(s,go)
                    continue
                s=run(s,go,dict(op="scene",summary="arrived"))
                self.assertIsNone(s["scene"])
                self.reject(s,resolve,go)
                s=p.resume(s,p.export_save(s))
                s=run(s,resolve,dict(op="ship_travel",id="v"),dict(op="disembark",id="v"))
                self.assertEqual((s["location"],s["tick"]),("B",14400))
                self.assertAlmostEqual(s["ships"]["v"]["supplies"],29*p.FLEET[k][6])
                dock=dict(op="ship_service",id="v",docked=True,reason="port",cost=50,range=.3)
                s=run(s,dock)
                self.assertEqual(s["credits"],150)
                self.reject(s,dock)

    def test_ship_turn(self):
        with patch("predel.secrets.randbelow",return_value=9):
            s=run(active(),ship("Корвет"),ship(key="w"),dict(op="combat_start",scale="ship",participants={"v":2,"w":0}))
            self.reject(s,dict(op="ship_round",id="v"))
            contact=dict(op="ship_contact",id="v",target="w",bonus=6,dc=12)
            s=run(s,contact)
            self.reject(s,contact)
            a=dict(op="ship_attack",id="v",target="w",mount="light",index=1,zone="near",bonus=-10)
            s=run(s,a)
            self.reject(s,a)
            s=run(s,next_turn,next_turn,a)
            self.assertEqual(s["ships"]["v"]["energy"],5)

    def test_checkpoint(self):
        base=active()
        local=run(base,dict(op="exchange",count=10),dict(op="handoff",last_line="line",pending="ask",stakes="private"))
        other=run(base,dict(op="credits",delta=5))
        with self.assertRaises(ValueError):p.checkpoint(base,local,other)
        with self.assertRaises(ValueError):p.resume(other,p.export_save(local))
        with self.assertRaises(ValueError):p.resume(other,p.export_save(run(local,strike)))
        self.assertIsNone(p.checkpoint(base,local,local))
        saved=json.loads(p.checkpoint(base,local,base))
        self.assertTrue(p.briefing(saved)["checkpoint_due"])
        self.assertFalse(p.briefing(saved,10)["checkpoint_due"])
        self.assertNotIn("private",str(p.public_view(saved)))

    def test_corruption(self):
        for key,value in [("ac",99),("initiative",22),("dead",True),("hp",{}),("saves",["DEX","DEX"])]:
            s=active()
            s["character"][key]=value
            with self.assertRaises(ValueError):p.validate(s)

    def test_interrupted_route(self):
        s=run(active(),ship(),dict(op="board",id="v",access=True),event(),go)
        self.reject(s,resolve,dict(op="advance",ticks=600))
        s=run(s,resolve,dict(op="stop_travel",id="v",reason="rescue",location="X",possible=True))
        self.assertEqual(s["location"],"X")
        self.assertLess(s["ships"]["v"]["range_left"],10)
        self.assertIsNone(s["ships"]["v"]["travel"])

    def test_actor_history(self):
        s=run(active(),npc,fact,msg,dict(op="advance",ticks=5),plan,dict(op="advance",ticks=10))
        s=run(s,dict(resolve,id="a"))
        self.assertEqual(s["npcs"]["n"]["history"][-1]["event"],"a")
        self.reject(s,dict(npc,id="player"))
        self.reject(s,dict(op="npc_update",id="n",changes={"alive":False},reason="accident"),dict(msg,id="m2",sender="n"))

    def test_end_and_isolation(self):
        s=run(active(),dict(op="level_up",milestone="secret"),dict(fact,id="secret_id",visibility="player",summary="news"))
        self.assertNotIn("secret",str(p.public_view(s)))
        self.reject(s,dict(op="end_campaign",summary="done"))
        s=run(s,dict(op="end_campaign",confirmed=True,summary="done"))
        self.reject(s,strike)
        with self.assertRaises(ValueError):p.resume(p.blank("another"),p.export_save(s))

    def test_simultaneous_round(self):
        s=run(active(),event(5),dict(op="combat_start",scale="ship",participants={"a":0,"b":1}),next_turn,next_turn,next_turn)
        self.assertEqual((s["tick"],s["combat"]["index"]),(5,0))
        self.reject(s,next_turn)
        run(s,resolve,next_turn)
