"""D&D 2024 state mutations, schema v1. Requires sibling dice.py from update.
Rest methods apply benefits of a completed, eligible rest; caller tracks time.
Damage is already adjusted for resistance, immunity and vulnerability.
"""
import copy
import json
import os
import tempfile
from pathlib import Path
from uuid import uuid4
import dice

ABILITIES = ('str', 'dex', 'con', 'int', 'wis', 'cha')
DEFAULT_PATH = Path(__file__).resolve().parent.parent / '05_campaigns/state.json'
CONDITIONS = set('blinded charmed deafened frightened grappled incapacitated invisible paralyzed petrified poisoned prone restrained stunned unconscious'.split())
INCAPACITATING = {'incapacitated','paralyzed','petrified','stunned','unconscious'}


def integer(value, name, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f'Invalid {name}: {value!r}')
    return value


def require(ok, message):
    if not ok:
        raise ValueError(message)


def modifier(score):
    return (integer(score, 'ability score', 1, 30) - 10) // 2


def proficiency(level):
    return 2 + (integer(level, 'level', 1, 20) - 1) // 4


def pool(p):
    integer(p['max'], 'maximum')
    integer(p['remaining'], 'remaining', 0, p['max'])


def validate_state(state):
    """Reject invalid core state; preserve extension fields. Template may contain nulls."""
    try:
        require(isinstance(state, dict) and state['schema_version'] == 1, 'Expected schema v1')
        require(isinstance(state['campaign_name'], str), 'Invalid campaign name')
        require(isinstance(state['party'], list), 'party must be a list')
        t = state['character_template']
        require(isinstance(t, dict), 'Missing character template')
        required = {'id','name','level','ability_scores','ability_modifiers','proficiency_bonus','hp','ac','initiative','hit_dice','death_saves','heroic_inspiration','spellcasting','active_conditions','exhaustion','inventory','resources','proficiencies','weapon_mastery'}
        require(required <= t.keys(), 'Incomplete character template')
        ids = set()
        for c in state['party']:
            require(required <= c.keys(), 'Incomplete character')
            require(isinstance(c['id'], str) and c['id'] and c['id'] not in ids, 'Invalid or duplicate ID')
            ids.add(c['id'])
            require(isinstance(c['name'], str) and c['name'].strip(), 'Missing name')
            require(set(c['ability_scores']) == set(ABILITIES), 'Expected six ability scores')
            require(c['ability_modifiers'] == {a:modifier(c['ability_scores'][a]) for a in ABILITIES}, 'Stale ability modifiers')
            require(c['proficiency_bonus'] == proficiency(c['level']), 'Stale proficiency bonus')
            h=c['hp']; integer(h['max'],'max HP',1); integer(h['current'],'HP',0,h['max']); integer(h['temporary'],'temporary HP')
            integer(c['ac'],'AC',0); integer(c['initiative']['modifier'],'initiative modifier',-100)
            integer(c['exhaustion'],'exhaustion',0,6)
            require(type(c['heroic_inspiration']) is bool, 'Invalid inspiration')
            for k in ('successes','failures'): integer(c['death_saves'][k],k,0,3)
            for k in ('inventory','resources','hit_dice','active_conditions','weapon_mastery'): require(isinstance(c[k],list), f'{k} must be a list')
            require(all(isinstance(x,str) and x in CONDITIONS for x in c['active_conditions']), 'Invalid condition')
            require(len(set(c['active_conditions']))==len(c['active_conditions']), 'Duplicate condition')
            sc=c['spellcasting']; require(set(sc['slots'])==set(map(str,range(1,10))), 'Expected slot levels 1–9')
            for p in sc['slots'].values(): pool(p)
            pool(sc['pact_magic'])
            if sc['pact_magic']['max']: integer(sc['pact_magic']['level'],'pact level',1,5)
            for p in c['hit_dice']:
                pool(p); require(p['sides'] in (6,8,10,12), 'Invalid Hit Die')
            require(len({p['sides'] for p in c['hit_dice']})==len(c['hit_dice']), 'Duplicate Hit Die pool')
            for p in c['resources']:
                pool(p); require(isinstance(p['name'],str) and p['name'], 'Missing resource name')
                for rest,n in p.get('recovery',{}).items():
                    require(rest in ('short','long'), 'Invalid recovery rest')
                    if n!='all': integer(n,'recovery amount')
            require(len({p['name'] for p in c['resources']})==len(c['resources']), 'Duplicate resource')
            for item in c['inventory']:
                require(isinstance(item['name'],str) and item['name'], 'Missing item name'); integer(item['quantity'],'quantity',1)
            require(len({p['name'] for p in c['inventory']})==len(c['inventory']), 'Duplicate item')
            if c.get('dead') or c['exhaustion']==6 or c['death_saves']['failures']==3:
                require(c.get('dead') is True, 'Missing death flag')
            if c.get('dead') or INCAPACITATING.intersection(c['active_conditions']): require(sc['concentration'] is None,'Invalid concentration')
        json.dumps(state, allow_nan=False)
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(f'Malformed state: {e}') from e
    return state


class StateManager:
    def __init__(self, state):
        self.state = copy.deepcopy(validate_state(state))

    @classmethod
    def load(cls, path=DEFAULT_PATH):
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f))

    def export(self, path=DEFAULT_PATH):
        validate_state(self.state)
        path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=path.parent, prefix='.state-',suffix='.json')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump(self.state,f,ensure_ascii=False,indent=2,allow_nan=False); f.write('\n'); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        return path

    def character(self, character_id):
        for c in self.state['party']:
            if c['id']==character_id: return c
        raise KeyError(character_id)

    def create_character(self, name, level, ability_scores, max_hp, ac, *, details=None):
        c=copy.deepcopy(self.state['character_template'])
        if details: c.update(copy.deepcopy(details))
        require(set(ability_scores)==set(ABILITIES),'Expected six ability scores')
        mods={a:modifier(ability_scores[a]) for a in ABILITIES}
        c.update(id=uuid4().hex,name=name,level=level,ability_scores=dict(ability_scores),ability_modifiers=mods,proficiency_bonus=proficiency(level),hp={'current':max_hp,'max':max_hp,'temporary':0},ac=ac,dead=False,stable=False)
        c['initiative']={'modifier':mods['dex'],'roll':None}
        candidate={**self.state,'party':self.state['party']+[c]}; validate_state(candidate)
        self.state['party'].append(c); return c['id']

    def _living(self, cid):
        c=self.character(cid); require(not c.get('dead'), 'Character is dead'); return c

    def _kill(self,c):
        c['dead']=True; c['stable']=False; c['hp']['current']=0; c['spellcasting']['concentration']=None

    def damage(self,cid,amount,*,critical=False,advantage=False,disadvantage=False,save_bonus=0):
        c=self._living(cid); integer(amount,'damage'); integer(save_bonus,'save bonus',-100)
        h=c['hp']; old=h['current']; absorbed=min(h['temporary'],amount); loss=amount-absorbed
        result={'damage':amount,'absorbed':absorbed,'hp_lost':min(old,loss),'concentration_save':None}
        if not amount: return result
        # Roll before mutation so a dice failure cannot leave partial damage.
        if c['spellcasting']['concentration'] is not None and old-loss>0:
            bonus=c['ability_modifiers']['con']+save_bonus-2*c['exhaustion']
            if 'con' in c['proficiencies']['saving_throws']: bonus+=c['proficiency_bonus']
            dc=min(30,max(10,amount//2)); r=dice.roll(f'1d20{bonus:+d}',advantage=advantage,disadvantage=disadvantage)
            result['concentration_save']={**r,'dc':dc,'success':r['total']>=dc}
        h['temporary']-=absorbed; h['current']=max(0,old-loss)
        if result['concentration_save'] and not result['concentration_save']['success']: c['spellcasting']['concentration']=None
        if h['current']==0:
            c['spellcasting']['concentration']=None
            if loss-old>=h['max']: self._kill(c)
            elif old==0:
                c['stable']=False; c['death_saves']['failures']=min(3,c['death_saves']['failures']+(2 if critical else 1))
                if c['death_saves']['failures']==3: self._kill(c)
            else:
                c['stable']=False; c['death_saves']={'successes':0,'failures':0}
                for condition in ('unconscious','prone'): self.add_condition(cid,condition)
                c['unconscious_from_zero_hp']=True
        result.update(current_hp=h['current'],dead=c.get('dead',False)); return result

    def heal(self,cid,amount):
        c=self._living(cid); integer(amount,'healing'); h=c['hp']; gained=min(amount,h['max']-h['current']); h['current']+=gained
        if h['current']>0:
            c['death_saves']={'successes':0,'failures':0}; c['stable']=False
            if c.pop('unconscious_from_zero_hp',False): self.remove_condition(cid,'unconscious')
        return gained

    def grant_temporary_hp(self,cid,amount,*,replace=False):
        h=self._living(cid)['hp']; integer(amount,'temporary HP'); h['temporary']=amount if replace else max(h['temporary'],amount); return h['temporary']

    def _slot(self,cid,level,pact):
        sc=self._living(cid)['spellcasting']; integer(level,'slot level',1,9)
        if pact:
            require(sc['pact_magic']['level']==level,'Wrong Pact Magic slot level'); return sc['pact_magic']
        return sc['slots'][str(level)]

    @staticmethod
    def _spend(p,amount):
        integer(amount,'amount',1); require(p['remaining']>=amount,'Insufficient resource'); p['remaining']-=amount; return p['remaining']

    @staticmethod
    def _restore(p,amount):
        integer(amount,'amount'); p['remaining']=min(p['max'],p['remaining']+amount); return p['remaining']

    def spend_slot(self,cid,level,amount=1,*,pact=False): return self._spend(self._slot(cid,level,pact),amount)
    def restore_slot(self,cid,level,amount=1,*,pact=False): return self._restore(self._slot(cid,level,pact),amount)
    def _resource(self,cid,name):
        for p in self._living(cid)['resources']:
            if p['name']==name: return p
        raise KeyError(name)
    def spend_resource(self,cid,name,amount=1): return self._spend(self._resource(cid,name),amount)
    def restore_resource(self,cid,name,amount=1): return self._restore(self._resource(cid,name),amount)
    def grant_inspiration(self,cid,*,recipient=None):
        c=self._living(cid)
        if c['heroic_inspiration']:
            if recipient is None: return False
            c=self._living(recipient)
            if c['heroic_inspiration']: return False
        c['heroic_inspiration']=True; return True
    def spend_inspiration(self,cid):
        c=self._living(cid); require(c['heroic_inspiration'],'No Heroic Inspiration'); c['heroic_inspiration']=False
    def reroll_with_inspiration(self,cid,sides):
        integer(sides,'die sides',2); c=self._living(cid); require(c['heroic_inspiration'],'No Heroic Inspiration'); r=dice.roll(f'1d{sides}'); self.spend_inspiration(cid); return r

    def _recover_resources(self,c,rest):
        for p in c['resources']:
            n=p.get('recovery',{}).get(rest,0)
            self._restore(p,p['max'] if n=='all' else n)

    def short_rest(self,cid,hit_dice=()):
        c=self._living(cid); require(c['hp']['current']>0,'Rest requires at least 1 HP')
        pools={p['sides']:p for p in c['hit_dice']}; requested=list(hit_dice)
        for s in set(requested): require(s in pools and requested.count(s)<=pools[s]['remaining'],'Insufficient Hit Dice')
        rolls=[dice.roll(f'1d{s}{c["ability_modifiers"]["con"]:+d}') for s in requested]
        for s,r in zip(requested,rolls): self._spend(pools[s],1); self.heal(cid,max(1,r['total']))
        p=c['spellcasting']['pact_magic']; p['remaining']=p['max']; self._recover_resources(c,'short'); return rolls

    def long_rest(self,cid):
        c=self._living(cid); require(c['hp']['current']>0,'Rest requires at least 1 HP')
        h=c['hp']; h['max']=h.get('normal_max',h['max']); h['current']=h['max']; h['temporary']=0
        if 'normal_ability_scores' in c:
            c['ability_scores']=copy.deepcopy(c['normal_ability_scores']); c['ability_modifiers']={a:modifier(c['ability_scores'][a]) for a in ABILITIES}
            c['initiative']['modifier']=c['ability_modifiers']['dex']
        for p in [*c['hit_dice'],*c['spellcasting']['slots'].values(),c['spellcasting']['pact_magic']]: p['remaining']=p['max']
        c['exhaustion']=max(0,c['exhaustion']-1); self._recover_resources(c,'long')

    def add_condition(self,cid,condition):
        c=self._living(cid); condition=condition.lower(); require(condition in CONDITIONS,'Unknown condition; exhaustion is numeric')
        if condition not in c['active_conditions']: c['active_conditions'].append(condition)
        if condition in INCAPACITATING: c['spellcasting']['concentration']=None
    def remove_condition(self,cid,condition):
        c=self.character(cid); condition=condition.lower()
        if condition in c['active_conditions']: c['active_conditions'].remove(condition)
    def add_exhaustion(self,cid,amount=1):
        c=self._living(cid); integer(amount,'exhaustion'); c['exhaustion']=min(6,c['exhaustion']+amount)
        if c['exhaustion']==6: self._kill(c)
        return c['exhaustion']
    def add_item(self,cid,name,quantity=1,**metadata):
        c=self.character(cid); integer(quantity,'quantity',1); require(isinstance(name,str) and name.strip(),'Missing item name')
        for item in c['inventory']:
            if item['name']==name:
                require(not metadata or all(item.get(k)==v for k,v in metadata.items()),'Item metadata conflict'); item['quantity']+=quantity; return
        c['inventory'].append({**copy.deepcopy(metadata),'name':name,'quantity':quantity})
    def remove_item(self,cid,name,quantity=1):
        c=self.character(cid); integer(quantity,'quantity',1)
        for item in c['inventory']:
            if item['name']==name:
                require(item['quantity']>=quantity,'Insufficient items'); item['quantity']-=quantity
                if not item['quantity']: c['inventory'].remove(item)
                return
        raise KeyError(name)
