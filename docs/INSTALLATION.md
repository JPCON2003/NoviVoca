# Installation & Update Guide / Instrukcja instalacji i aktualizacji

---

## English

### Installing NoviVoca on Windows 11 (64-bit)
1. Download **`NoviVoca_Setup_v1.1.0.exe`** (and optionally `SHA256SUMS.txt`) from the [GitHub Releases](https://github.com/JPCON2003/NoviVoca/releases) page.
2. Double-click `NoviVoca_Setup_v1.1.0.exe`.
3. Select the installer language (**Polish** or **English**).
4. Choose your destination folder (by default `%LOCALAPPDATA%\Programs\NoviVoca`, requiring **no Administrator privileges**).
5. Optionally enable the Desktop shortcut and click **Install**.
6. Click **Finish** to launch NoviVoca. No Python or external runtime installation is needed.

### Windows SmartScreen & Smart App Control Notice
`NoviVoca_Setup_v1.1.0.exe` and `NoviVoca.exe` are not signed with a commercial Authenticode code-signing certificate:
- On standard Windows 11 systems, Windows Defender SmartScreen may display *"Windows protected your PC"* on first launch.
- On Windows 11 systems with **Smart App Control** enabled in enforcement mode (`WinError 4551`), Windows may block unsigned executables altogether until the binary is signed with a trusted code-signing certificate. In that case, you can run NoviVoca directly from source using Python 3.12 (`python -m novivoca`).
- You can inspect the complete source code in this repository and build the executable and installer yourself locally.

### Updating NoviVoca Without Losing Data
Your lessons, progress, statistics, and settings are stored strictly outside the installation directory in:
```text
%LOCALAPPDATA%\NoviVoca\novivoca.db
```
Running a newer version of `NoviVoca_Setup_*.exe` updates only the program files and automatically runs any database migrations without deleting or overwriting your learning data. Creating a manual backup via **Settings → Create backup** before major upgrades is still recommended good practice.

### Uninstalling NoviVoca
Uninstall via **Windows Settings → Apps → Installed apps → NoviVoca → Uninstall**. The uninstaller removes application binaries and shortcuts and asks explicitly whether you want to keep or remove your local database in `%LOCALAPPDATA%\NoviVoca` (default: **No / Keep data**).

---

## Polski

### Instalacja NoviVoca w systemie Windows 11 (64-bit)
1. Pobierz plik **`NoviVoca_Setup_v1.1.0.exe`** (oraz opcjonalnie `SHA256SUMS.txt`) ze strony [GitHub Releases](https://github.com/JPCON2003/NoviVoca/releases).
2. Uruchom pobrany instalator `NoviVoca_Setup_v1.1.0.exe`.
3. Wybierz język instalatora (**Polski** lub **English**).
4. Wybierz folder docelowy instalacji (domyślnie `%LOCALAPPDATA%\Programs\NoviVoca` — **nie wymaga uprawnień administratora**).
5. Opcjonalnie zaznacz utworzenie skrótu na pulpicie i kliknij **Instaluj**.
6. Po zakończeniu kliknij **Zakończ**, aby uruchomić NoviVoca. Nie jest wymagana instalacja Pythona ani dodatkowych bibliotek.

### Informacja o Windows SmartScreen i Smart App Control
Instalator `NoviVoca_Setup_v1.1.0.exe` oraz plik `NoviVoca.exe` nie posiadają płatnego podpisu cyfrowego Authenticode:
- W standardowej konfiguracji systemu Windows 11 funkcja Windows Defender SmartScreen może wyświetlić ostrzeżenie o nierozpoznanym wydawcy przy pierwszym uruchomieniu.
- Na komputerach z włączoną funkcją **Inteligentna kontrola aplikacji (Smart App Control)** w trybie wymuszania (`WinError 4551`) system Windows może zablokować uruchamianie niepodpisanych plików `.exe` do czasu opatrzenia ich zaufanym certyfikatem podpisywania kodu. W takiej sytuacji aplikację można uruchomić bezpośrednio ze źródeł przy użyciu Pythona 3.12 (`python -m novivoca`).
- Pełny kod źródłowy aplikacji jest publicznie dostępny w repozytorium i umożliwia samodzielne zbudowanie instalatora ze źródeł.

### Aktualizacja aplikacji bez utraty danych
Wszystkie lekcje, słówka, postępy nauki, wyniki egzaminów i ustawienia zapisywane są poza katalogiem instalacyjnym w lokalizacji:
```text
%LOCALAPPDATA%\NoviVoca\novivoca.db
```
Uruchomienie nowszej wersji instalatora zastępuje wyłącznie pliki programu i bezpiecznie wykonuje ewentualne migracje schematu bazy danych — Twoje postępy pozostają nienaruszone. Mimo to przed aktualizacją warto wykonać kopię zapasową w zakładce **Ustawienia → Utwórz kopię zapasową**.

### Deinstalacja
Odinstaluj aplikację standardowo w **Ustawienia systemu Windows → Aplikacje → Zainstalowane aplikacje → NoviVoca → Odinstaluj**. Deinstalator nie usuwa automatycznie Twojej bazy danych — na koniec zapyta wyraźnie, czy zachować dane w `%LOCALAPPDATA%\NoviVoca` (domyślna opcja: **Nie usuwaj**).
