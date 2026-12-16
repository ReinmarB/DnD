# PREDEL 2.0 · компактный API
Стандартная библиотека, import predel. Получить актуальный state.json и SHA из GitHub один раз на сессию. `s = json.loads(text)`; `predel.validate(s)`. Операция: `r=predel.play(s, s["revision"], "session-01-turn-001", [{"op":"check","skill":"Расследование","dc":15}]); s=r["state"]`. ID уникален для логической операции; при повторе использовать прежние at и ID и **тот же пакет**. При stale не бросать повторно; сверить. В Python хранить s; GitHub сохранять по SESSION_PROTOCOL. Пакеты атомарны относительно состояния, не внешних действий. Результаты всех бросков в operations, не выводить скрытые результаты игроку.

## Создание
create_character choices: name, age, citizenship, birthplace, goal, biography, origin, specialization (русские имена RULES), connections (2 строки), attributes_base (STR DEX CON INT WIS CHA), attributes_bonus, skills (4), expertise, style=archery/defense только штурмовик. activate epoch="2650-01-01T00:00:00", location="...". Игрок подтверждает перед activate. `predel.public_view(s)` показывает лист и последние записи. `predel.CLASSES`, ORIGINS, FLEET, SKILLS — справочники.

## Основные операции
| op | поля кроме op |
|---|---|
| roll | expression="2d6+3" |
| check | skill или attribute, dc, adv/dis, modifier, save |
| exchange | count=1 |
| advance | ticks; результат remaining/due_events |
| scene | summary, location (необязательно) |
| journal | summary (только игроку известное) |
| credits | delta |
| item | name, quantity (+/-) |
| damage / heal | amount; damage critical (опц.) |
| resource | name, amount |
| exhaustion | delta |
| rest | kind=short/long, hit_dice (short) |
| death_save | без полей |
| level_up | milestone, asi (на соответствующих уровнях), expertise (при новых выборах) |
| reload | weapon |
| attack | weapon, ac, cover, full_cover, proficient, adv/dis |
| combat_start | participants={id:initiative_bonus}, scale=personal/ship |
| combat_use | actor, slot=action/bonus/reaction |
| combat_next / combat_end | без полей |

Attack считает бросок, расход и урон, не HP произвольной цели; Мастер применяет последствия, точную атаку, укрытие, особые способности по правилам. Combat_use требуется отдельно (например, перед attack). Движок не проверяет все ограничения действия/постов, законность, расстояния и владение. Нельзя использовать общий roll для обхода обязательных правил.

## Мир
npc id,profile={tier,name,origin,profession,biography,voice,temperament,motive,fear,boundary,goal,location,resources,plans}; npc_update id,changes,reason; relation source,target,axis,delta,reason; faction id,profile={name,goal,resources,limits,plan}; faction_update id,changes,reason. fact id,summary,source,visibility=gm/player; belief npc,fact,source,confidence,interpretation; message id,sender,recipient,fact,channel,delay,confidence; cancel_message id; reveal fact (только если герой реально узнал). event id,actor,summary,delay,visibility; resolve_event id,outcome. При advance остановка на сроке события, разрешить его и остаток; сообщение доставляется автоматически по сроку, не показывать игроку скрытый факт автоматически. obligation id,counterparty,summary,amount,direction=receive/pay,delay; settle id (разовая выплата); project id,goal,target; project_work id,ticks,skill,dc,points.

## Корабли
ship_create id,profile (ключ FLEET),name,owner,crew,supplies (человеко-сутки); ship_round id (раз за корабельный раунд, не продвигает часы); ship_contact id,target,bonus,dc; ship_attack id,target,mount=light/heavy/missile,index (с 1),zone=contact/near/medium,bonus,lock,defense; ship_damage id,amount; ship_travel id,distance (св. лет),speed,destination,route_confirmed=true. При продолжении прерванного перелета только id. Навигационную проверку и условия маршрута выполнить до старта. Корабельные маневры, дальние ракеты, ремонт, перехват, экипажные посты и специальные эффекты adjudicate по SHIPS.md; не выдавать их за полностью автоматизированные. События в пути разрешаются до следующего ship_travel. Игроку показывать только известные параметры кораблей.

## Сохранение
`raw=predel.export_save(s)`; записать в /mnt/data/predel_save.json и дать реальную ссылку по запросу /export. Восстановление `s=predel.import_save(raw,campaign_id="predel_2650",min_revision=confirmed_revision)`. Контрольная сумма обнаруживает случайное повреждение, не подтверждает авторство. Сравнить SHA GitHub и ревизии, при расхождении не затирать. GitHub state.json содержит чистый объект s, НЕ оболочку экспорта. Перед записью flush всех отложенных эффектов. Одна запись с актуальным blob SHA, проверить результат. Сохранение может содержать спойлеры: не открывать как журнал. Публичный репозиторий не обеспечивает секретность.
