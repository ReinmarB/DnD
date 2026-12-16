# PREDEL 2.1 · компактный API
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

Attack считает бросок, расход и урон, не HP произвольной цели; Мастер применяет последствия, условия точной атаки и укрытия, особые способности по правилам. В личном бою attack и reload сами занимают слоты. Не добавлять перед ними combat_use. Движок не проверяет все ограничения действия/постов, законность, расстояния и владение. Нельзя использовать общий roll для обхода обязательных правил.

## Мир
npc id,profile={tier,name,origin,profession,biography,voice,temperament,motive,fear,boundary,goal,location,resources,plans}; npc_update id,changes,reason; relation source,target,axis,delta,reason; faction id,profile={name,goal,resources,limits,plan}; faction_update id,changes,reason. fact id,summary,source,visibility=gm/player; belief npc,fact,source,confidence,interpretation; message id,sender,recipient,fact,channel,delay,confidence; cancel_message id; reveal fact (только если герой реально узнал). event id,actor,summary,delay,visibility; resolve_event id,outcome. При advance остановка на сроке события, разрешить его и остаток; сообщение доставляется автоматически по сроку, не показывать игроку скрытый факт автоматически. obligation id,counterparty,summary,amount,direction=receive/pay,delay; settle id (разовая выплата); project id,goal,target; project_work id,ticks,skill,dc,points.

## Корабли
ship_create id,profile (ключ FLEET),name,owner,crew,supplies (человеко-сутки); ship_round id (только вне инициативы для ручного раунда); ship_contact id,target,bonus,dc; ship_attack id,target,mount=light/heavy/missile,index (с 1),zone=contact/near/medium,bonus,lock,defense; ship_damage id,amount; ship_travel id,distance (св. лет),speed,destination,route_confirmed=true. При продолжении прерванного перелета только id. Навигационную проверку и условия маршрута выполнить до старта. Корабельные маневры, дальние ракеты, ремонт, перехват, экипажные посты и специальные эффекты adjudicate по SHIPS.md; не выдавать их за полностью автоматизированные. События в пути разрешаются до следующего ship_travel. Игроку показывать только известные параметры кораблей.

## Сохранение
`raw=predel.export_save(s)`; записать в доступный файл predel_save.json и дать реальную ссылку по запросу /export. Восстановление `s=predel.import_save(raw,campaign_id="predel_2650",min_revision=confirmed_revision)`. Контрольная сумма обнаруживает случайное повреждение, не подтверждает авторство. Сравнить SHA GitHub и ревизии, при расхождении не затирать. GitHub state.json содержит чистый объект s, НЕ оболочку экспорта. Перед записью flush всех отложенных эффектов. Одна запись с актуальным blob SHA, проверить результат. Сохранение может содержать спойлеры: не открывать как журнал. Публичный репозиторий не обеспечивает секретность.

## Дополнения 2.1
Вызов play неизменен. Одна ревизия соответствует одному успешно принятому пакету. Ошибка отменяет весь пакет. Остановка часов сохраняет выполненную часть, включая прерванную операцию. results содержит ее результат, skipped показывает длину необработанного хвоста. Проверить completed, remaining, due_events и delivered. Не воспроизводить весь пакет под новым ID. Сначала разрешить все события текущего времени, затем решить, остался ли хвост уместен. Продолжение получает новый ID. Повтор исходного запроса возвращает прежние результаты, состояние остается актуальным. Не ставить зависящие от броска последствия в один безусловный пакет с броском.

### Сцена и мир
- handoff с last_line, pending, stakes закрывает сессию. Следующий scene очищает старую запись. end_campaign с summary и confirmed=true завершает кампанию, у погибшего подтверждение необязательно. Сначала закончить бой.
- briefing(s,base["exchanges"]) доступен только Мастеру. Содержит очередь, просроченные обязательства, входящие, прерванные перелеты, незавершенный разговор, бой и признак десяти обменов. unscheduled напоминает проверить планы, не обязывает генерировать происшествия.
- plan принимает поля event, а также condition, obstacle, consequence и необязательный requires со списком ID известных NPC фактов. Событие закрытое. В срок Мастер проверяет, кто жив, возможен ли замысел, что изменилось и что знают участники. resolve_event фиксирует результат в истории действующего лица. В том же пакете отдельно изменить ресурсы, отношения, убеждения, записать последствия и следующий срок, если он нужен. cancel_event с id, reason работает до срока.
- perspective(s,id) дает ограниченную сводку для реплики NPC. Указать interpretation в belief и account в message, если сообщение содержит версию событий. Доставка сама не раскрывает истину. read_message с id и публичным summary фиксирует услышанное в журнале. reveal использовать только при получении самого факта. Для срочной связи, способной прервать путь, назначить также event на тот же срок.
- Никогда не выводить внутренние идентификаторы или содержимое operations. Строки scene, journal, read_message и публичные факты заранее формулировать без тайн. Скрытые результаты видеть может только Мастер в рабочем контексте.

### Личный бой
Герой обозначается player, инициатива рассчитывается из листа. combat_use только для действий без встроенного учета. move meters, dash (bonus=true для быстрого действия), surge и second_wind. Для attack при выполнении условий укажи precision=true, adv/dis, ally_near при необходимости. При реакции укажи reaction=true и trigger. Дополнительные атаки штурмовика учитываются автоматически. Полное укрытие full_cover, прочее cover 0/2/5. equip armor (null для снятия), ammo weapon,delta меняет резерв. Поступающее новое оружие пустое. Оплату проводить отдельным эффектом в том же пакете. При нуле HP в начале хода death_save. После помощи stabilize, при безопасности recover safe=true, после прерывания повторить recover, прежний бросок сохранится. Обстоятельства стабилизации, расход предметов и возможности других участников проверяет Мастер.

### Корабли
board id,access=true при фактической посадке, disembark id после прибытия. Экипаж и припасы задать с учетом героя. При перелете с героем местоположение обновляется автоматически. Для продолжения только ship_travel id. Вынужденный выход stop_travel id,possible=true,location,reason лишь при обоснованной возможности, без возврата ресурсов. Для стоянки ship_service id,docked=true,cost,reason и опционально supplies,range (добавки),overhaul=true (полный ремонт). Условия, цену и время согласовать до операции.
В корабельном бою participants содержит ID кораблей. Энергия и посты сбрасываются автоматически. Контакт сбрасывается в начале боя. При обнаружении с превышением Сл на 5 применяется разовый +2. Операторские назначения, специальные маневры и захват цели проверяет Мастер. При нескольких повреждениях постов отключаются по порядку light, heavy, missile, внутри категории по номеру, если заранее не согласовано другое правило.

### Контрольная точка
Сохранять оригинал base отдельно. В начале s=predel.resume(base), при импорте s=predel.resume(base,raw). Перед записью получить remote и blob SHA. Если SHA изменился, допускается лишь подтверждение уже совпавшей записи. При ином расхождении остановить запись, сохранить локальную копию и сравнить версии. predel.checkpoint(base,s,remote) возвращает текст для update_file, None при совпадении либо ValueError при конфликте. После подтверждения base=predel.resume(s). Хеш обнаруживает повреждение, не доказывает авторство или полноту истории. При большом файле читать частями или получить blob целиком. Не сокращать операции вручную.
