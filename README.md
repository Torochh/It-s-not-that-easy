# It's Not That Easy — Terminal Roguelike RPG (v3.0)

Minimalistyczna, terminalowa gra RPG typu roguelike napisana w **Pythonie 3** z wykorzystaniem wbudowanej biblioteki `curses` (zero zewnętrznych zależności!).

Projekt łączy i naprawia oryginalny kod **It's Not That Easy** oraz przenosi najlepsze mechaniki RPG z discordowego bota **`dc_bot`**.

---

## Uruchomienie

Wymagany **Python 3.10+**:

- **Linux / macOS** (zero zewnętrznych zależności — `curses` jest wbudowane):
  ```bash
  python3 main.py
  # lub z wymuszoną paletą 256 kolorów (niezależną od motywu terminala) albo czystym mono:
  python3 main.py --colors fixed
  python3 main.py --colors mono
  ```
- **Windows** (zalecany **Windows Terminal**):
  ```powershell
  pip install -r requirements.txt   # instaluje windows-curses tylko na Windowsie
  python main.py
  ```

Zalecany minimalny rozmiar terminala: `84 × 26`. Tryb kolorów można też przełączać w locie klawiszem `T`.

---

## Główne funkcje

### Z oryginalnego *It's Not That Easy* (naprawione i rozbudowane)
- **Eksploracja lochów w ASCII** — poruszanie się po połączonych komnatach za pomocą `WASD` lub strzałek (`E` Wrogowie, `$` Skarbiec, `M` Kupiec, `C` Kuźnia & Ognisko, `?` Zdarzenia, `B` Boss, `W` World Boss, `>` Zejście).
- **4 grywalne Klasy Bohatera + 20 unikalnych przedmiotów klasowych i 4 zestawy klasowe** — **Rycerz** (*Przysięga Zakonu*), **Łotrzyk** (*Gildia Cieni*), **Berserker** (*Gniew Północy*) i **Alchemik** (*Krąg Alchemików*).
- **Ikony ASCII przedmiotów i pełne opisy** — każdy przedmiot ma glif na listach, własną ikonę ASCII art (`5×13`) w panelu szczegółów oraz opis; każdy z **39 przeciwników i bossów** (w tym m.in. *Nietoperz Wampir*, *Pająk Jadowity*, *Mimik*, *Kultysta Mroku*, *Bazyliszek*, *Minotaur*, *Gargulec*, *Wampirzy Rycerz*, *Nekromanta*) ma własny ASCII art, opis i podwójną tabelę dropów (materiały + szansa na bezpośredni drop ekwipunku i sprzętu klasowego!).
- **Walka turowa z wieloma wrogami i Intencjami (jak w *Slay the Spire*)** — karty 1–3 przeciwników obok siebie z widocznym zamiarem każdego wroga (`Atak`, `CIĘŻKI CIOS`, `Klątwa`, `Garda`, `Wzmocnienie`), przełączaniem celu (`←`/`→` lub `Tab`), **Umiejętnością Klasową**, **Zamachem / Rozpłataniem (WSZYSCY)** oraz eskortą Bossów od 3. piętra.
- **Kowadło Ulepszeń (`+1` do `+5`) i Bonusy Zestawów** — ulepszaj założony sprzęt w Kuźni za Złoto i Żelazo (ryzykowne kucie na +3..+5) oraz łącz pasujące zestawy (np. *Strój Wędrowca*, *Tytanowy Bastion*, *Smocze Dziedzictwo*, *Pakt Otchłani*, *Relikty Discorda*).
- **Biomy i Modyfikatory Pięter** — każde piętro ma własny klimat (od *Kanałów* po *Serwerownię Oracle*) oraz modyfikatory (*Złota Gorączka*, *Krwawy Księżyc*, *Echa Mądrości*, *Mgła Cienia*, *Przeciążenie Oracle*).
- **Trwały Bestiariusz i 12 Osiągnięć (`[B]`)** — odkrywaj wpisy pokonanych potworów i bossów (wraz z ASCII artem i łupami) oraz zbieraj osiągnięcia między rozgrywkami.
- **Fabuła, Lore i terminalowe Cutscenki (`game/story.py`)** — animowany Prolog z unikalną motywacją klasową, 8 rozdziałów zejścia aż do *Serwerowni Oracle*, kwestie przed walkami z Bossami/World Bossami, strzępy kronik w skarbcach oraz finałowe zakończenie kampanii na 8. piętrze (z możliwością gry w trybie nieskończonym 9+!).
- **Wciągający Gameloop i Wyższy Poziom Trudności** — domyślny tryb **Trudny (*It's Not That Easy*)** (plus *Normalny* i *Koszmar*), **Faza 2 / Szał Bossów poniżej 45% HP** (z przyzwaniem posiłków!), **Pasek Zapału (0–100% -> gwarantowany Krytyk +35% dmg)**, **Kontrakty Piętra** z dodatkowymi nagrodami oraz **Wybór Reliktu Bossa (1 z 3)** po każdym pokonanym Bossie.
- **Sortowanie i Filtry `[F]` w Plecaku, Sklepie, Sprzedaży i Craftingu** — porządek według kategorii, dopasowania do klasy, slotu i rzadkości + szybka sprzedaż sprzętu innych klas klawiszem `S` u Kupca.
- **Działająca obrona, statusy i odporności** — `Krwawienie`, `Trucizna`, `Podpalenie`, `Zamrożenie`, `Strach` oraz odporności potworów (np. Szkielet odporny na krwawienie, Szlam na podpalenie, Szczur na truciznę).
- **Naprawiony Crafting (18 receptur)** — warzenie mikstur i kucie ekwipunku z rdzeni potworów oraz trofeów bossów (bez błędu kasowania całych stacków składników!).
- **System poziomów i punktów umiejętności** — awans daje `+2 pkt` do przydzielenia w Witalność, Siłę, Wytrzymałość lub Szczęście.

### Przeniesione z discordowego RPG (`dc_bot`)
- **Ekwipunek 6-slotowy** — `Broń`, `Tarcza`, `Hełm`, `Zbroja`, `Rękawice`, `Buty`.
- **Bonusy i klątwy przedmiotów** — `+XP%`, `+Gold%`, kradzież życia oraz ryzykowne bronie berserkera ze zwiększonymi otrzymywanymi obrażeniami (np. *Topór Wojenny*, *Przeklęty Miecz*).
- **Sklep skalowany poziomem + Sprzedaż + 🎰 Ruletka o Złoto** — u Kupca (`M`) można kupować wyposażenie, sprzedawać łupy i grać w ruletkę (`Czerwony x2`, `Czarny x2`, `Zielony x14`, limit 10 zakręceń na piętro, śledzony bilans hazardzisty).
- **8 Tierów Bossów + 🚨 Event World Bossa** — m.in. *Królewski Ghul*, *Młody Smok*, *Starożytny Golem*, *Cień Admina*, *Kat Oracle*, *Władca Demonów*, *Pradawny Smok*, *Gemini 3 Flash Image (Evil Edition)* oraz losowe portale World Bossów (*Giga-Admin Cienia*, *Pożeracz Serwerów*, *Smok Oracle*).
- **6 Mitycznych Dropów (`RARE_DROPS`)** — *Tarcza Aegis*, *Rękawice Midasa*, *Przeklęty Miecz*, *Serce Gwiazdy*, *Skrzydlate Buty Hermesa* oraz *Korona Gemini 4.0*.
- **🔮 Kapliczka Kuli 8-Ball i Zasadzki (Giga Pech)** — losowe zdarzenia w komnatach `?`.
- **Zapis / Wczytanie gry (3 sloty + autozapis)** oraz lokalna **Sala Chwały (Ranking)**.

---

## Sterowanie

| Klawisz | Akcja |
| --- | --- |
| `W A S D` / `Strzałki` | Ruch po mapie / nawigacja w menu |
| `Enter` / `Spacja` | Interakcja / zatwierdzenie |
| `I` lub `Tab` | Ekwipunek (6 slotów) i Plecak |
| `C` | Menu Craftingu |
| `L` | Przydzielanie punktów umiejętności |
| `B` | Bestiariusz i Osiągnięcia (Kodeks) |
| `K` | Zapis gry (sloty 1–3) |
| `T` | Przełącz tryb kolorów (`theme` / `fixed` / `mono`) |
| `H` lub `?` | Pomoc i legenda mapy |
| `Q` / `Esc` | Powrót / Menu główne |

---

## Struktura projektu

- `main.py` — punkt wejścia uruchamiający grę w terminalu.
- `game/data.py` — baza przedmiotów, receptur, przeciwników, 8 tierów bossów, World Bossów i Kuli 8-Ball.
- `game/models.py` — model bohatera, ekwipunku 6-slotowego, ekwipowania, craftingu, statusów i instancji wrogów.
- `game/dungeon.py` — proceduralny generator pięter lochów w ASCII.
- `game/combat.py` — turowy silnik walki.
- `game/economy.py` — sklep, sprzedaż, ruletka o złoto, skarbce i zdarzenia losowe.
- `game/save.py` — zapisy JSON i Sala Chwały.
- `game/art.py` — minimalistyczne sprite'y ASCII/Unicode.
- `game/ui.py` — pełnoekranowy interfejs terminalowy (`curses`).
- `tests/test_game.py` — testy jednostkowe i test dymny TUI w prawdziwym PTY.
- `legacy/` — archiwum oryginalnych plików sprzed przepisania (Pygame `main.py`, prototyp w C itd.).

## Testy

```bash
python3 -m unittest discover -s tests -v
```
