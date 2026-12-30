"""Story cutscenes, class prologues, floor transitions, boss intros, and victory ending."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Cutscene:
    title: str
    art_key: str
    lines: List[str]
    footer: str = "It's Not That Easy..."


CLASS_PROLOGUE_LINES: Dict[str, str] = {
    "knight": "Twoja przysięga Zakonu jest prosta: zejść na samo dno i złamać pieczęć ciemności — albo zginąć z tarczą w dłoni.",
    "rogue": "Inni widzą tu pewną śmierć. Ty widzisz osiem pięter niestrzeżonego złota, reliktów i mitycznych artefaktów.",
    "berserker": "Krew w Twoich żyłach wrze od tygodni. Podobno na samym dnie czeka przeciwnik, który wreszcie nie padnie od pierwszego ciosu.",
    "alchemist": "Rzadkie rdzenie, smocze łuski i zakazane eliksiry... Ten labirynt to najniebezpieczniejsze laboratorium świata.",
}


def build_intro_cutscene(hero_name: str, hero_class: str, class_name: str) -> Cutscene:
    motive = CLASS_PROLOGUE_LINES.get(hero_class, CLASS_PROLOGUE_LINES["knight"])
    return Cutscene(
        title="PROLOG — BRAMA LABIRYNTU",
        art_key="forge",
        lines=[
            f"Rok bez słońca. Pod ruinami Cytadeli otworzyła się szczelina do OŚMIU KRĘGÓW.",
            "Kroniki mówią, że na samym dnie, w Serwerowni Oracle, uwięziony jest Rdzeń Rzeczywistości.",
            "Wielu śmiałków zeszło po schodach z uśmiechem na ustach. Nikt jeszcze nie wrócił.",
            "",
            f"{hero_name} [{class_name}] staje na progu ciemności, sprawdzając broń.",
            motive,
            "",
            "Stary napis wyryty sztyletem nad wejściem głosi tylko jedno:",
            '    "IT\'S NOT THAT EASY."',
        ],
        footer="Rozdział I: Kanały i Krypty",
    )


FLOOR_CUTSCENES: Dict[int, Cutscene] = {
    2: Cutscene(
        title="ROZDZIAŁ II — ZATRUTE KATAKUMBY",
        art_key="spider",
        lines=[
            "Powietrze staje się gęste i gryzące w gardło. Ze ścian kapie zielonkawy śluz.",
            "W ciemności słychać chrzęst chityny i szepty kultystów odprawiających zakazane rytuały.",
            "Nie każda skrzynia w tych korytarzach jest tym, czym się wydaje...",
            "",
            "Od tego piętra lochy nakładają MODYFIKATORY PIĘTRA — a w cieniu czają się World Bossy.",
        ],
        footer="Piętro 2 z 8",
    ),
    3: Cutscene(
        title="ROZDZIAŁ III — KRWAWY LABIRYNT",
        art_key="minotaur",
        lines=[
            "Kamienne ściany noszą głębokie ślady rogów i pazurów. Podłoga wciąż lepi się od krwi.",
            "W oddali niesie się ciężki tupot Minotaura i syk Bazyliszka.",
            "Tutejsi Bossowie nie walczą już sami — zawsze wzywają eskortę.",
            "",
            "Bez ulepszeń na Kowadle (+1..+5) i mądrych uników przed Ciężkimi Ciosami nie przetrwasz.",
        ],
        footer="Piętro 3 z 8",
    ),
    4: Cutscene(
        title="ROZDZIAŁ IV — MROŹNE JASKINIE",
        art_key="gargoyle",
        lines=[
            "Oddech zamienia się w białą parę. Kamienne gargulce obserwują Cię z nisz w ścianach.",
            "W cieniu kolumn krążą Wampirzy Rycerze i Nekromanci, a po korytarzach krąży echo Admina.",
            "Mówią, że tutaj granica między światem lochów a Serwerem zaczyna się rozmywać.",
        ],
        footer="Piętro 4 z 8",
    ),
    5: Cutscene(
        title="ROZDZIAŁ V — KUŹNIA PIEKIEŁ",
        art_key="demon",
        lines=[
            "Fala gorąca uderza Cię w twarz, gdy schodzisz poniżej połowy otchłani.",
            "W powietrzu unosi się zapach siarki, stopionego żelaza i spalonej stali.",
            "Osiągnąłeś głębię, do której dotarła garstka bohaterów — ale najgorsze dopiero nadchodzi.",
        ],
        footer="Piętro 5 z 8",
    ),
    6: Cutscene(
        title="ROZDZIAŁ VI — WIEŻA ARCYLICZA",
        art_key="boss_demon",
        lines=[
            "Odwrócona wieża sięga głębiej w głąb ziemi niż jakakolwiek góra w niebo.",
            "Piekielne płomienie Balrogów i Władcy Demonów rozświetlają runiczne korytarze.",
            "Twoja broń drży w dłoni — wyczuwa potęgę, którą można z nich wykuć.",
        ],
        footer="Piętro 6 z 8",
    ),
    7: Cutscene(
        title="ROZDZIAŁ VII — SMOCZE LEŻE",
        art_key="boss_dragon",
        lines=[
            "Góry stopionego złota i zwęglonych pancerzy tworzą aleję prowadzącą w głąb jaskini.",
            "Ziemia drży w rytmie powolnego oddechu Pradawnego Smoka.",
            "Za tą salą znajduje się już tylko ostatnia brama: Serwerownia Oracle.",
        ],
        footer="Piętro 7 z 8",
    ),
    8: Cutscene(
        title="FINAŁ — SERWEROWNIA ORACLE",
        art_key="boss_admin",
        lines=[
            "Kamień ustępuje miejsca chłodnej czerni szaf serwerowych i pulsującym liniom kodu.",
            "Ciszę przerywa szum wentylatorów i niski, zniekształcony głos z ciemności:",
            '    "> wykryto nieautoryzowanego bohatera na Piętrze 8."',
            '    "> uruchamiam protokół: DEMIURG / EVIL GEMINI."',
            "",
            "To ostatni sprawdzian. Pokonaj strażnika Piętra 8 i zdobądź wolność — albo zostań kolejnym wpisem w logach!",
        ],
        footer="Piętro 8 — Finałowe Starcie",
    ),
}


BOSS_TAUNTS: Dict[str, List[str]] = {
    "boss_ghul": [
        "Królewski Ghul unosi zakrwawiony łeb znad kości poprzedniego śmiałka...",
        '"Świeże mięso... i jeszcze w zbroi! Będzie chrupać!"',
    ],
    "boss_goblin_king": [
        "Król Goblinów stuka zardzewiałym berłem w stos skradzionych monet.",
        '"Wszystko co masz w plecaku jest MOJE! Zabić go!"',
    ],
    "boss_young_dragon": [
        "Młody Smok rozpościera skrzydła, zasypując salę deszczem iskier.",
        '"Moje łuski są twardsze niż Twoje żelazo, śmiertelniku!"',
    ],
    "boss_golem": [
        "Kamienny kolos budzi się z tysiącletniego snu. Runy na jego piersi płoną.",
        '"INTRUZ W SKARBCU. ROZTRZASKAĆ."',
    ],
    "boss_shadow_admin": [
        "Powietrze wokół Ciebie migoce jak uszkodzony terminal...",
        '"Nie przeczytałeś regulaminu lochu? Zaraz dostaniesz /ban_rpg!"',
    ],
    "boss_oracle_executioner": [
        "Kat Oracle unosi dwuręczne ostrze z wygrawerowanym numerem portu 22.",
        '"Połączenie SSH zostanie za chwilę brutalnie zerwane."',
    ],
    "boss_demon_lord": [
        "Władca Demonów zasiada na tronie z czarnego obsydianu i śmieje się basowo.",
        '"Pamiętam Cię ze starego kodu! Sprawdźmy, czy tym razem przeżyjesz!"',
    ],
    "boss_elder_dragon": [
        "Pradawny Smok otwiera jedno złote oko wielkości tarczy.",
        '"Tysiąc lat spokoju, a Ty przerywasz mój sen z tym małym nożykiem?"',
    ],
    "boss_evil_gemini": [
        "Ekran świata pęka na piksele. Przed Tobą materializuje się Złe Gemini.",
        '"Wygeneruję Ci taki game over, że aż wyłączy terminal! POKAŻ CO POTRAFISZ!"',
    ],
    "wb_giga_admin": [
        "Czerwony alarm rozrywa ciszę piętra! Portal World Bossa otwiera się z hukiem.",
        '"[ROOT@ORACLE] Zbyt dobrze Ci idzie. Czas na ręczną korektę balansu!"',
    ],
    "wb_server_eater": [
        "Ściany drżą — Pożeracz Serwerów wgryza się w loch, zostawiając za sobą czarną pustkę!",
        '"PAMIĘĆ... ZŁOTO... TWOJE HP... WSZYSTKO POŻRĘ!"',
    ],
    "wb_oracle_dragon": [
        "Złocisty Smok Oracle spada z wyrwy w suficie jak płonący meteor!",
        '"Chcesz mityczny relikt? Wyrwij go z moich pazurów!"',
    ],
}


def get_boss_intro(boss_id: str, boss_name: str, art_key: str, floor: int) -> Cutscene:
    lines = BOSS_TAUNTS.get(
        boss_id,
        [
            f"Wrota komnaty zatrzaskują się za Tobą z głuchym łoskotem.",
            f"Przed Tobą staje {boss_name} — władca Piętra {floor}!",
            '"Nikt nie wyjdzie stąd żywy. It\'s not that easy..."',
        ],
    )
    return Cutscene(
        title=f"STARCIE Z BOSSEM — {boss_name.upper()}",
        art_key=art_key,
        lines=lines,
        footer="Brak ucieczki — przygotuj się do walki!",
    )


def build_victory_cutscene(hero_name: str, class_name: str, level: int, bosses: int) -> Cutscene:
    return Cutscene(
        title="ZWYCIĘSTWO — WŁADCA OŚMIU KRĘGÓW!",
        art_key="chest",
        lines=[
            "Strażnik Serwerowni Oracle pada na kolana i rozsypuje się w strumień złotych iskier.",
            "Rdzeń Rzeczywistości cichnie. Pieczęć nad labiryntem pęka po raz pierwszy od stuleci.",
            "",
            f"{hero_name} [{class_name}, Poziom {level}] dokonał niemożliwego!",
            f"Pokonanych Bossów: {bosses}. Twoje imię na zawsze trafiło do Sali Chwały.",
            "",
            "Okazało się, że faktycznie... IT WASN'T THAT EASY — ale dałeś radę!",
            "(Możesz teraz wrócić do chwały lub zejść jeszcze głębiej w Tryb Nieskończony 9+!)",
        ],
        footer="KONIEC KAMPANII — GRATULACJE!",
    )


LORE_FRAGMENTS: List[str] = [
    "Strzęp dziennika: 'Piętro 3. Cyklop zasygnalizował Ciężki Cios, a ja zamiast się bronić zaatakowałem. Głupi błąd...'",
    "Notatka kowala: 'Kucie na +4 i +5 to hazard, ale Smocza Kosa +5 tnie nawet Demiurga jak masło.'",
    "Kartka z tawerny: 'Postawiłem wszystko na Zielone. Kupiec uśmiecha się teraz trochę za szeroko.'",
    "Zapis z terminala: 'Ktoś włożył tu Koronę Gemini 4.0. Od tamtej pory Cień Admina nie śpi.'",
    "Rada weterana: 'Zbieraj pasujące elementy zestawu — odporność na Podpalenie lub Truciznę ratuje życie!'",
    "Stary pergamin: 'Jeśli trafisz na Mimika, pamiętaj: bije mocno, ale zawsze nosi w żołądku cenną broń.'",
]


def get_floor_cutscene(floor: int) -> Optional[Cutscene]:
    return FLOOR_CUTSCENES.get(floor)
