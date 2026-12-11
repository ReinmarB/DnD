# Лист персонажа V5

Создание персонажа **совместно с игроком** по V5 Core Rulebook, без назначения имени, клана, прошлого, желаний или поступков за него. Этот документ — структура данных, а не воспроизведение всех таблиц генерации персонажа.

## Личность и положение
Имя, место/год рождения, дата Обращения, видимый/фактический возраст, клан, сир, поколение (если известно), секта, статус, внешность, история, Ambition, Desire, убеждения, Touchstones, личные связи и враги.

## Показатели
**Physical:** Strength, Dexterity, Stamina.
**Social:** Charisma, Manipulation, Composure.
**Mental:** Intelligence, Wits, Resolve.
**Skills:** Athletics, Brawl, Craft, Drive, Firearms, Larceny, Melee, Stealth, Survival; Animal Ken, Etiquette, Insight, Intimidation, Leadership, Performance, Persuasion, Streetwise, Subterfuge; Academics, Awareness, Finance, Investigation, Medicine, Occult, Politics, Science, Technology.
Все характеристики/навыки хранятся точками, с соответствующими специализациями.

## Вампирские механики
Hunger, Humanity, Stains, Blood Potency, клановое проклятие и его тяжесть, Дисциплины (уровни и **конкретно выбранные способности**), хищнический тип, резонанс, принципы хроники, Convictions, Touchstones.
Health и Willpower: максимум, superficial, aggravated. XP: всего получено, потрачено, доступно; журнал изменений с основанием.

## Преимущества, ресурсы, отношения
Merits, Flaws, Backgrounds, Loresheets (если используются), убежище, домен, имущество, средства, контакты, союзники, обязательства, влияние, статус Маскарада, последствия действий. Любой расход/приобретение отражается в JSON.

## Валидация
Сохранять в JSON вместе с `schema_version`, `character_id`, `ruleset=V5`. Не копировать в этот формат D&D level, AC, spell slots, hit dice, death saves или proficiency. В лист игрока выводить только известные персонажу сведения.

## Исторические координаты
В паспорте хроники обязательны `period`, `country`, `city` и выбранная модель исторической развилки; происхождение и биография персонажа должны быть совместимы с выбранным временем. Современные реальные политики и текущие события не являются обязательным каноном игры.
