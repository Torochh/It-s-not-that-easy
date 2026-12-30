# It's Not That Easy — Terminal Roguelike RPG (v2.0)

Minimalistyczna, terminalowa gra RPG typu roguelike napisana w **Pythonie 3** z wykorzystaniem wbudowanej biblioteki `curses` (zero zewnętrznych zależności!).

Projekt łączy i naprawia oryginalny kod **It's Not That Easy** oraz przenosi najlepsze mechaniki RPG z discordowego bota **`dc_bot`**.

---

## Uruchomienie

Wymagany jedynie **Python 3.10+** (na Linuxie/macOS działa od razu bez instalacji paczek):

```bash
python3 main.py
# lub z wymuszoną paletą 256 kolorów (niezależną od motywu terminala) albo czystym mono:
python3 main.py --colors fixed
python3 main.py --colors mono
```

Zalecany minimalny rozmiar terminala: `84 × 26`. Tryb kolorów można też przełączać w locie klawiszem `T`.

---

## Główne funkcje

### Z oryginalnego *It's Not That Easy* (naprawione i rozbudowane)
- **Eksploracja lochów w ASCII** — poruszanie się po połączonych komnatach za pomocą `WASD` lub strzałek (`E` Wrogowie, `$` Skarbiec, `M` Kupiec, `C` Kuźnia & Ognisko, `?` Zdarzenia, `B` Boss, `W` World Boss, `>` Zejście).
- **Walka turowa z wieloma wrogami naraz (1–3 przeciwników)** — karty wrogów obok siebie z przełączaniem celu (`←`/`→` lub `Tab`), **Atak (cel)**, **Silny Cios (cel)**, **Zamach / Rozpłatanie (WSZYSCY)** atakujący całą grupę naraz, **Obrona**, używanie mikstur w walce oraz ucieczka. Bossowie od 3. piętra walczą dodatkowo z eskortą.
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
