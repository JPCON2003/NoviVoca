# NoviVoca v1.1.0 — Instrukcja użytkowania (Polski)

**NoviVoca — Learn. Practice. Master.** to samodzielna aplikacja desktopowa dla systemu Windows 11, działająca w 100% offline i zaprojektowana do systematycznej nauki słownictwa w dowolnej parze językowej.

---

## 1. Nawigacja

Po lewej stronie okna znajduje się panel nawigacyjny z sześcioma zakładkami:

- **Start** — podsumowanie Twoich postępów (4 wskaźniki główne, szybkie wznowienie ostatniej aktywnej lekcji, aktywność w bieżącym tygodniu i skuteczność odpowiedzi).
- **Testy** — szybkie 10-słówkowe testy treningowe: na górze **TEST - Wszystkie słówka** oraz **TEST - Najtrudniejsze słówka**, a poniżej **TEST - (nazwa lekcji)** od najnowszej utworzonej.
- **Moje lekcje** — lista wszystkich utworzonych lekcji z wyszukiwarką, filtrami (status, język źródłowy, język docelowy), sortowaniem, ikoną pomocy `?` oraz pełnym zestawem akcji (dla zdanych lekcji: obok siebie **Powtórz lekcję** i **Wygeneruj test**).
- **Nowa lekcja** — 3-krokowy kreator tworzenia lekcji (ręcznie z obsługą `Tab`/`Enter`/`Ctrl+V`/`Delete` lub z pliku CSV) oraz ikona pomocy `?`.
- **Statystyki** — dashboard analityczny z 15 wskaźnikami, wykresami, rankingiem najtrudniejszych słówek i historią egzaminów.
- **Ustawienia** — wybór języka interfejsu (Polski / English), domyślnych języków lekcji, motywu (Jasny / Ciemny / Systemowy), dźwięków, kopii zapasowych oraz **automatycznych aktualizacji aplikacji**.

---

## 2. Tworzenie nowej lekcji (Nowa lekcja)

1. **Krok 1 — Informacje o lekcji:**
   - Wpisz obowiązkową nazwę lekcji oraz opcjonalny nagłówek (domyślnie „Słownictwo”).
   - Wybierz język ojczysty (źródłowy) oraz język obcy (docelowy) spośród 40 predefiniowanych języków lub wybierz **Inny język**, aby wpisać dowolną własną nazwę. Oba języki muszą być różne.
2. **Krok 2 — Dodawanie słownictwa:**
   - **Ręcznie:** wpisuj pary w tabeli o stałych nagłówkach `no | native language | foreign language`. Używaj klawisza `Tab` do przechodzenia między komórkami oraz `Enter` w ostatniej kolumnie, aby szybko dodać kolejny wiersz.
   - **Import CSV:** przeciągnij plik `.csv` do wyznaczonego obszaru lub wybierz go z dysku. Możesz także pobrać pusty szablon CSV. Po imporcie przejrzysz i ewentualnie poprawisz słówka przed zapisaniem.
   - Limit lekcji wynosi **maksymalnie 100 słówek**. Lekcje zawierające **mniej niż 20 słówek** mogą zostać zapisane jako **szkic**, jednak rozpoczęcie oficjalnego procesu zaliczania 5+5 wymaga minimum 20 słówek (gwarantuje to brak wspólnych słówek w dwóch bezpośrednio kolejnych egzaminach po 10 pytań).
3. **Krok 3 — Podsumowanie:** sprawdź dane i kliknij **Utwórz lekcję**.

### Obowiązkowy format pliku CSV

```csv
no;native language;foreign language
1;Akcje;Shares
2;Aktywa;Assets
3;Płynność finansowa;Liquidity
4;Nieruchomość;Property
```

- Nagłówki muszą być zawsze zapisane dokładnie małymi literami po angielsku: `no;native language;foreign language` (niezależnie od języków lekcji).
- Kodowanie: UTF-8 lub UTF-8 z BOM; separator: średnik `;` lub przecinek `,`.
- Przykładowy gotowy plik znajduje się w katalogu [`examples/finance_vocabulary_sample.csv`](../examples/finance_vocabulary_sample.csv).

---

## 3. System zaliczania 5+5

### Etap 1 — Tryb nauki
- Wszystkie słówka z lekcji układane są automatycznie w **kolejności alfabetycznej** według języka źródłowego.
- Wpisujesz tłumaczenie z pamięci i zatwierdzasz klawiszem **Enter** (lub przyciskiem **Sprawdź odpowiedź**).
- **Poprawna odpowiedź:** zwiększa indywidualny licznik tego słówka o 1 (z 5) i przechodzi do kolejnego nieopanowanego słówka.
- **Błędna odpowiedź:** wyświetla prawidłowe tłumaczenie, zeruje licznik **wyłącznie błędnego słówka** (pozostałe zachowują swoje liczniki!) oraz cofa Cię na początek listy nieopanowanych słówek.
- Po zdobyciu **5 poprawnych odpowiedzi z rzędu (5/5)** słówko uzyskuje status **Opanowane do perfekcji** i znika z dalszych powtórek w Etapie 1 (pozostaje jednak w lekcji dla egzaminów).
- Etap 1 kończy się po opanowaniu 100% słówek z lekcji.

### Etap 2 — Tryb egzaminacyjny
- Odblokowywany dopiero po ukończeniu Etapu 1.
- Każdy egzamin losuje dokładnie **10 unikalnych słówek** z całej lekcji — żadne słówko z bezpośrednio poprzedniego egzaminu nie pojawi się w kolejnym teście.
- Wpisujesz wszystkie 10 tłumaczeń jednocześnie, a odpowiedzi sprawdzane są dopiero po kliknięciu **Zakończ i sprawdź test**.
- **Zaliczenie lekcji wymaga 5 bezbłędnych egzaminów 10/10 z rzędu.**
- Wynik niższy niż `10/10` zeruje aktualną serię egzaminów (`0/5`), ale **nie zeruje** ukończonego Etapu 1.
- Rozpoczęty egzamin zapisuje wpisywane odpowiedzi automatycznie — po zamknięciu i ponownym uruchomieniu aplikacji wrócisz dokładnie do tego samego zestawu pytań.

---

## 4. Sprawdzanie odpowiedzi i dodatkowe tłumaczenia

Sprawdzanie odbywa się lokalnie, z zachowaniem znaków diakrytycznych i wykrywaniem literówek:
- Wielkość liter (w tym Caps Lock i mieszane wielkie/małe litery), znaki interpunkcyjne (kropki, przecinki, wykrzykniki, pytajniki, apostrofy itp.) oraz nadmiarowe spacje są ignorowane.
- Literówki, brak znaków diakrytycznych i częściowe odpowiedzi są wykrywane jako błąd.
- W oknie **Moje lekcje → Słownictwo → Zarządzaj akceptowanymi odpowiedziami** możesz dodać dla wybranego słówka alternatywne poprawne tłumaczenia (np. dla `Nieruchomość`: główne `Property` oraz dodatkowe `real estate`).

---

## 5. Edycja, resetowanie i powtarzanie lekcji

- **Edycja nazwy lub nagłówka** nie wpływa na postępy.
- **Edycja tłumaczenia słówka** zeruje postęp nauki wyłącznie tego słówka, blokuje etap egzaminacyjny i zeruje bieżącą serię egzaminów (zachowując historyczne statystyki). Przed zapisaniem aplikacja zawsze wyświetla ostrzeżenie.
- **Powtarzanie zdanej lekcji** pozwala przećwiczyć tryb nauki lub napisać dodatkowy egzamin bez utraty wcześniej zdobytego statusu **Zdana**.
- **Resetuj postęp** (po potwierdzeniu) świadomie zeruje postępy lekcji od zera.

---

## 6. Kopie zapasowe

W zakładce **Ustawienia → Dane lokalne i kopie zapasowe**:
- **Utwórz kopię zapasową** — zapisuje spójny plik bazy SQLite we wskazanym miejscu.
- **Przywróć kopię zapasową** — weryfikuje integralność i schemat pliku kopii, tworzy automatyczną kopię bezpieczeństwa bieżącej bazy i po Twoim potwierdzeniu przywraca dane.
