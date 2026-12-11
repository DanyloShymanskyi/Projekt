# Ocena filmów — katalog produkcji, seanse i przypomnienia

Aplikacja webowa przygotowana w frameworku **Django** w ramach projektu z przedmiotu *Projektowanie internetowe* (grupa 9). Umożliwia przeglądanie katalogu filmów i seriali, wyszukiwanie i sortowanie, wystawianie ocen i opinii, zapisywanie się na seanse z limitem miejsc, zarządzanie listą „Do obejrzenia” (Watchlistą) oraz otrzymywanie przypomnień mailowych o nadchodzących seansach.

- **Wersja wdrożona (PythonAnywhere):** https://piprojs26zad9.pythonanywhere.com

## Wykorzystane technologie

- **Backend:** Python 3, Django 5.2.18, SQLite
- **Frontend:** HTML5, CSS3, Bootstrap 5 (`data-bs-theme="dark"`), szablony Django
- **Wdrożenie i narzędzia:** Git, GitHub, PythonAnywhere

## Najważniejsze funkcjonalności

- **Katalog filmów i seriali (`/`):** przeglądanie produkcji z metadanymi i średnią oceną, wyszukiwanie tekstowe po tytule i opisie (`q`), filtrowanie po typie i gatunku oraz sortowanie (alfabetycznie, najwyżej oceniane, najnowsze, najstarsze).
- **Szczegóły produkcji, głosowanie i komentarze (`/film/<id>/`):** prezentacja opisu, średniej oceny, formularza ocen w skali 1–10 z opcjonalną opinią (jeden głos na użytkownika z możliwością aktualizacji, ochrona przed XSS) oraz listy opinii użytkowników.
- **Ranking Top 10 (`/ranking/`):** zestawienie najwyżej ocenianych produkcji wraz z liczbą oddanych głosów i wyróżnieniem podium Top 3.
- **Seanse i zapisy (`/film/<id>/#seanse`, `/show/<id>/join/`, `/show/<id>/leave/`):** zapisy na zaplanowane seanse z kontrolą limitu miejsc i terminu w transakcjach atomowych, blokadą wielokrotnego zapisu oraz możliwością rezygnacji.
- **Przypomnienia mailowe (`send_reminders`, `/profile/email/`, `/show/<id>/remind/`):** konfiguracja poczty SMTP przez zmienne środowiskowe z bezpiecznym trybem plikowym (`filebased.EmailBackend`), rejestracja i edycja adresu e-mail, uruchamianie okresowe komendą zarządzającą, akcją zbiorczą w panelu `ShowAdmin` lub przyciskiem w profilu, historia wysyłek w `ReminderLog` oraz blokada duplikatów (`Booking.reminder_sent`).
- **Lista „Do obejrzenia” – Watchlista (`/film/<id>/watchlist/`, `/profile/#watchlista`):** dodawanie i usuwanie ulubionych tytułów z licznikiem zainteresowania.
- **Konta użytkowników, panel admina i obsługa błędów:** rejestracja, logowanie/wylogowanie, profil użytkownika (`/profile/`), panel administracyjny (`/admin/`), spójny ciemny motyw responsywny oraz dedykowane strony błędów `404.html` i `500.html`.

## Struktura projektu

```text
Projekt/
├── config/                  # Konfiguracja projektu Django (settings.py, urls.py, wsgi.py)
├── movies/                  # Główna aplikacja projektu
│   ├── management/commands/ # Komenda send_reminders do wysyłki przypomnień e-mail
│   ├── migrations/          # Migracje bazy danych (0001–0003)
│   ├── static/movies/       # Arkusze stylów (bootstrap.min.css, style.css)
│   ├── admin.py             # Konfiguracja panelu administracyjnego i akcji zbiorczych
│   ├── forms.py             # Formularze ocen, rejestracji i adresu e-mail
│   ├── models.py            # Modele: Production, Review, Show, Booking, ReminderLog, WatchlistItem
│   ├── reminders.py         # Logika budowania i wysyłki przypomnień e-mail
│   ├── urls.py              # Routing aplikacji
│   ├── views.py             # Widoki i kontrola uprawnień
│   └── test_*.py, tests.py  # Zestaw 44 testów automatycznych
├── templates/               # Szablony HTML (base.html, movies/, registration/, 404.html, 500.html)
├── manage.py
├── requirements.txt
└── README.md
```

## Instrukcja uruchomienia lokalnego

1. **Pobranie repozytorium** (na gałęzi z pełnym kodem po połączeniu `danylo-frontend` i `myroslav-backend`):
   ```bash
   git clone https://github.com/DanyloShymanskyi/Projekt.git
   cd Projekt
   git checkout danylo-frontend
   git pull origin myroslav-backend
   ```

2. **Utworzenie i aktywacja środowiska wirtualnego:**
   - Windows (PowerShell):
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - Linux / macOS:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Instalacja zależności:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Wykonanie migracji bazy danych:**
   ```bash
   python manage.py migrate
   ```

5. **Utworzenie konta administratora (opcjonalnie do panelu `/admin/`):**
   ```bash
   python manage.py createsuperuser
   ```

6. **Uruchomienie serwera deweloperskiego:**
   ```bash
   python manage.py runserver
   ```
   Aplikacja będzie dostępna pod adresem `http://127.0.0.1:8000/`, a panel administracyjny pod `http://127.0.0.1:8000/admin/`.

### Wysyłka przypomnień i testy automatyczne

- Ręczne lub okresowe (cron / Scheduled Task) uruchomienie przypomnień dla seansów w ciągu najbliższych 24 godzin:
  ```bash
  python manage.py send_reminders --hours 24
  ```
- Uruchomienie pełnego pakietu testów automatycznych:
  ```bash
  python manage.py test
  ```

### Konfiguracja produkcyjna (PythonAnywhere)

W pliku WSGI / zmiennych środowiskowych na serwerze produkcyjnym należy ustawić:
- `DJANGO_DEBUG=0`
- `DJANGO_SECRET_KEY=<losowy_klucz>`
- `DJANGO_ALLOWED_HOSTS=<domena>.pythonanywhere.com`
- opcjonalnie dla zewnętrznego serwera SMTP: `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USE_TLS`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_DEFAULT_FROM_EMAIL` (domyślnie używany jest bezpieczny `filebased.EmailBackend` zapisujący wiadomości w `sent_emails/`).

Po pobraniu zmian na serwerze należy wykonać:
```bash
python manage.py migrate
python manage.py collectstatic --noinput
```
a następnie przeładować aplikację przyciskiem **Reload** w zakładce **Web**.

## Podział pracy w zespole (Grupa 9)

- **Mirosław (`myroslav-backend`) — warstwa backendowa:**
  - zaprojektowanie modeli danych (`Production`, `Review`, `Show`, `Booking`, `ReminderLog`, `WatchlistItem`), migracji (`0001`–`0003`) i ograniczeń bazodanowych (`UniqueConstraint`, `CheckConstraint`),
  - implementacja widoków, routingu, formularzy (`ReviewForm`, `RegisterForm`, `ProfileEmailForm`), atomowych transakcji zapisu/rezygnacji, wyszukiwania i sortowania oraz listy „Do obejrzenia”,
  - konfiguracja i logika przypomnień mailowych (`settings.py`, `reminders.py`, komenda `send_reminders`),
  - konfiguracja panelu administracyjnego (`admin.py` wraz z akcją zbiorczą i dziennikiem `ReminderLogAdmin`) oraz testy backendowe (`tests.py`, `test_bookings.py`, `test_extensions.py`).

- **Danylo (`danylo-frontend`) — warstwa frontendowa i prezentacja:**
  - przygotowanie i dopracowanie wszystkich szablonów HTML (`base.html`, `catalog.html`, `detail.html`, `screenings.html`, `bookings.html`, `profile.html`, `ranking.html`, `login.html`, `register.html`, `404.html`, `500.html`),
  - stworzenie spójnego ciemnego motywu wizualnego (`movies/static/movies/style.css` + Bootstrap 5), responsywności (desktop/mobile), kolorowanych komunikatów walidacji, etykiet statusów i formularzy,
  - testy renderowania szablonów (`test_pages.py`, `test_screening_pages.py`, `test_extension_pages.py`), dokumentacja projektu oraz wdrożenie i weryfikacja na PythonAnywhere.
