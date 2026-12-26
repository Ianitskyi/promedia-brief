"""Which stories belong to the «світ» block of the edition (owner, 2026-12-26).

The edition has two blocks of about the same length: Ukraine, and the world as far as it concerns
Ukraine (allies, weapons, sanctions, talks, Russia against other countries). The program finds the
candidates; Claude has the last word on the block of each story it retells.
"""
import re

_B = r"(?<![\w'’])"
FOREIGN = re.compile(_B + r"(США|Штат(?:и|ів|ах)|Америк\w*|американськ\w*|Трамп\w*|Вашингтон\w*|Пентагон\w*|Білий дім|Білому домі|"
    r"ЄС|Євросоюз\w*|Європ\w*|європейськ\w*|Єврокомісі\w*|Єврорад\w*|Каллас|НАТО|Рютте|ООН|МАГАТЕ|G7|Світов\w+ банк\w*|МВФ|"
    r"Британі\w*|британськ\w*|Лондон\w*|Франці\w*|французьк\w*|Макрон\w*|Німеччин\w*|німецьк\w*|Мерц\w*|Польщ\w*|польськ\w*|"
    r"Румуні\w*|Угорщин\w*|угорськ\w*|Словаччин\w*|Чехі\w*|Молдов\w*|Литв\w*|Латві\w*|Естоні\w*|Балті\w*|Фінлянді\w*|фінськ\w*|"
    r"Швеці\w*|Норвегі\w*|Дані(?:я|ї|ю|єю)|Нідерланд\w*|Бельгі\w*|Іспані\w*|Італі\w*|Греці\w*|Болгарі\w*|Сербі\w*|Туреччин\w*|"
    r"Ердоган\w*|Ізраїл\w*|Іран\w*|Сирі(?:я|ї|ю|єю)|Кита(?:й|ю|єм|ї)|китайськ\w*|Північн\w+ Коре\w*|КНДР|Південн\w+ Коре\w*|"
    r"Японі\w*|Інді(?:я|ї|ю|єю)|Білорус\w*|Лукашенк\w*|Грузі(?:я|ї|ю|єю)|Вірмені\w*|Азербайджан\w*|Казахстан\w*|Канад\w*|"
    r"Австралі\w*|Венесуел\w*|Ватикан\w*|Пап\w+ Римськ\w+)(?![\w'’])")
# the world that concerns Ukraine: Ukraine or its war is in the story, not just any foreign event
CONCERNS = re.compile(_B + r"(Україн\w*|українськ\w*|Києв\w*|Київ\w*|Зеленськ\w*|ЗСУ|Росі\w*|російськ\w*|РФ|Кремл\w*|Путін\w*|"
                      r"Москв\w*)(?![\w'’])", re.I)
# reported from inside Ukraine even when a foreign name occurs («удар по заводу американської компанії»)
_HOME = re.compile(_B + r"(област\w*|на \w+щині|на \w+ччині|ОВА|КМВА|Генштаб\w*)(?![\w'’])")


def is_world(titles, texts=None, region=None):
    """titles: headlines of the story's sources; texts: the same with annotations; region: Ukrainian region id."""
    if not titles or region:
        return False
    foreign = sum(bool(FOREIGN.search(t)) and not _HOME.search(t) for t in titles)
    concerns = sum(bool(CONCERNS.search(t)) for t in (texts or titles))
    return foreign * 2 > len(titles) and concerns * 2 >= len(titles)
