import json
import unittest
from unittest.mock import patch
import predel as p

def choices(k="Оперативник"):
    origin="Флотский ветеран"
    origin_skills=p.ORIGINS[origin][0]
    prof=p.CLASSES[k]
    selected=list(dict.fromkeys(origin_skills+prof[4]+prof[2]))[:4]
    ex=prof[4]+[x for x in selected if x not in prof[4]][:prof[5]-len(prof[4])]
    if k=="Переговорщик":ex=["Переговоры","Обман"]
    return dict(name="Test",age=30,citizenship="Test",birthplace="Test",goal="Test",biography="Test",origin=origin,specialization=k,connections=["A","B"],attributes_base=dict(zip(p.ATTRS,[15,14,13,12,10,8])),attributes_bonus={"INT":2,"DEX":1},skills=selected,expertise=ex,style="defense")

def run(s,*effects,id=None):
    return p.play(s,s["revision"],id or "op-"+str(s["revision"]),list(effects))["state"]

def active(k="Оперативник"):
    return run(p.blank(),{"op":"create_character","choices":choices(k)},{"op":"activate","epoch":"2650-01-01T00:00:00","location":"Station"})

class TestPredel(unittest.TestCase):
    def test_creation_all(self):
        for k in p.CLASSES:
            s=active(k);self.assertEqual(s["credits"],200);self.assertEqual(s["character"]["level"],1)
    def test_bad_array(self):
        c=choices();c["attributes_base"]["STR"]=20
        with self.assertRaises(ValueError):run(p.blank(),{"op":"create_character","choices":c})
    def test_batch_rollback(self):
        s=active()
        with self.assertRaises(ValueError):run(s,{"op":"credits","delta":10},{"op":"credits","delta":-1000})
        self.assertEqual(s["credits"],200)
    def test_replay(self):
        s=active();a=s["revision"];e=[{"op":"credits","delta":10}]
        r=p.play(s,a,"credit",e);s=r["state"]
        self.assertEqual(p.play(s,a,"credit",e)["state"]["credits"],210)
        with self.assertRaises(ValueError):p.play(s,a,"credit",[{"op":"credits","delta":20}])
        with self.assertRaises(ValueError):p.play(s,a,"other",e)
    def test_rolls(self):
        with patch("predel.secrets.randbelow",side_effect=[0,19]):
            r=p.d20(2,25,adv=True,attack=True)
        self.assertTrue(r["critical"]);self.assertTrue(r["success"])
        with patch("predel.secrets.randbelow",return_value=0):
            self.assertTrue(p.d20(20,10)["success"]);self.assertFalse(p.d20(20,10,attack=True)["success"])
    def test_export(self):
        s=active();raw=p.export_save(s)
        self.assertEqual(p.import_save(raw),s)
        envelope=json.loads(raw);envelope["state"]["credits"]+=1
        with self.assertRaises(ValueError):p.import_save(json.dumps(envelope))
        with self.assertRaises(ValueError):p.import_save(raw,min_revision=9)
    def test_level_all(self):
        for k in p.CLASSES:
            s=active(k)
            for l in range(2,21):
                c=s["character"];e={"op":"level_up","milestone":str(l)}
                if l in p.ASI:
                    a=next(a for a in p.ATTRS if c["attributes"][a]<=18);e["asi"]={a:2}
                if l==6 and k in ("Оперативник","Переговорщик"):
                    pool=set(c["skills"])-set(c["expertise"])
                    # social skills only for negotiator; create fixture with two additional
                    if k=="Переговорщик":
                        # chosen origin gives only two non-social skills; no eligible new expertise
                        pool=pool&{"Переговоры","Обман","Проницательность","Запугивание","Выступление"}
                    e["expertise"]=sorted(pool)[:2]
                if l==10 and k=="Инженер":e["expertise"]=sorted((set(c["skills"])-set(c["expertise"]))&set(p.CLASSES[k][2]))[:1]
                s=run(s,e)
            self.assertEqual(s["character"]["level"],20)
            self.assertEqual(s["character"]["proficiency_bonus"],6)
    def test_events(self):
        s=run(active(),{"op":"event","id":"e","actor":"world","delay":100,"summary":"Event"})
        r=p.play(s,s["revision"],"wait",[{"op":"advance","ticks":250}])
        self.assertEqual(r["results"][0]["remaining"],150);s=r["state"]
        s=run(s,{"op":"resolve_event","id":"e","outcome":"Occurred"},{"op":"advance","ticks":150})
        self.assertEqual(s["tick"],250)
    def test_messages(self):
        s=active()
        s=run(s,{"op":"npc","id":"n","profile":{"name":"N","tier":"background"}},{"op":"fact","id":"f","summary":"Secret","source":"GM","visibility":"gm"},{"op":"message","id":"m","sender":"gm","recipient":"n","fact":"f","channel":"relay","delay":10})
        self.assertNotIn("f",s["npcs"]["n"]["beliefs"])
        s=run(s,{"op":"advance","ticks":10})
        self.assertIn("f",s["npcs"]["n"]["beliefs"]);self.assertEqual(p.public_view(s)["known_facts"],[])
    def test_obligations(self):
        s=run(active(),{"op":"obligation","id":"o","counterparty":"N","summary":"Reward","amount":50,"direction":"receive","delay":0},{"op":"settle","id":"o"})
        self.assertEqual(s["credits"],250)
        with self.assertRaises(ValueError):run(s,{"op":"settle","id":"o"})
    def test_fleet(self):
        s=active()
        for i,k in enumerate(p.FLEET):
            s=run(s,{"op":"ship_create","id":str(i),"profile":k,"name":k,"owner":"NPC","crew":p.FLEET[k][6]})
            self.assertEqual(s["ships"][str(i)]["hp"],p.FLEET[k][1])
        self.assertEqual(len(s["ships"]),16)
    def test_travel(self):
        s=run(active(),{"op":"ship_create","id":"v","profile":"Курьер","name":"V","owner":"NPC","crew":4},{"op":"event","id":"e","actor":"world","delay":100,"summary":"News"},{"op":"ship_travel","id":"v","distance":.364,"destination":"B","route_confirmed":True})
        self.assertEqual(s["tick"],100);self.assertIsNotNone(s["ships"]["v"]["travel"])
        s=run(s,{"op":"resolve_event","id":"e","outcome":"Done"},{"op":"ship_travel","id":"v"})
        self.assertEqual(s["tick"],14400);self.assertAlmostEqual(s["ships"]["v"]["range_left"],9.636);self.assertAlmostEqual(s["ships"]["v"]["supplies"],116)
    def test_combat_time(self):
        s=run(active(),{"op":"combat_start","participants":{"player":2,"npc":0},"scale":"ship"})
        s=run(s,{"op":"combat_next"},{"op":"combat_next"})
        self.assertEqual(s["tick"],5)
    def test_round_interruption(self):
        s=run(active(),{"op":"event","id":"e","actor":"world","delay":2,"summary":"Event"},{"op":"combat_start","participants":{"player":2,"npc":0},"scale":"ship"})
        s=run(s,{"op":"combat_next"},{"op":"combat_next"})
        self.assertEqual(s["tick"],2)
        s=run(s,{"op":"resolve_event","id":"e","outcome":"Occurred"},{"op":"combat_next"})
        self.assertEqual(s["tick"],5)
        self.assertEqual(s["combat"]["round"],2)
    def test_ammo(self):
        s=active();before=s["character"]["weapons"]["пистолет"]["loaded"]
        s=run(s,{"op":"attack","weapon":"пистолет","ac":12})
        self.assertEqual(s["character"]["weapons"]["пистолет"]["loaded"],before-1)
        s=run(s,{"op":"reload","weapon":"пистолет"})
        self.assertEqual(s["character"]["weapons"]["пистолет"]["loaded"],before)
    def test_death(self):
        s=active();h=s["character"]["hp"]["max"]
        s=run(s,{"op":"damage","amount":h*2})
        self.assertTrue(s["character"]["dead"])
    def test_rest(self):
        s=run(active(),{"op":"damage","amount":3},{"op":"rest","kind":"long"})
        self.assertEqual(s["character"]["hp"]["current"],s["character"]["hp"]["max"])
        self.assertEqual(s["tick"],4800)

if __name__=="__main__":unittest.main()
