# 🗺️ Roadmap Projektu: Warhammer 40k Army Builder

**Cel główny:** Stworzenie darmowej, kompleksowej aplikacji dla graczy WH40k z pełną bazą zasad, lore i kreatorem armii, z poszanowaniem praw autorskich twórców.

---

## 🟡 FAZA 1: "Złoty Standard" i Fundamenty (Tylko Aeldari)
*Zanim dodamy inne armie, mechanika Aeldari musi działać w 100% idealnie.*

### Aspekty Techniczne:
* **Enhancements (Ulepszenia):** Dodanie systemu pozwalającego na doczepianie Ulepszeń do jednostek typu *Character*, wliczanie ich w koszt punktowy i uwzględnianie na wydruku PDF.
* **Edytor Uzbrojenia (Wargear):** Możliwość wyboru opcji broni dla modeli w oddziale (np. miecz vs broń ciężka dla Wraithlorda), tak aby na wydrukowanej karcie (Datasheet) pojawiały się tylko faktycznie wybrane bronie.
* **Zarządzanie Sesją:** Zapisywanie koszyka (armii) między sesjami, aby lista nie znikała po odświeżeniu strony, oraz opcja eksportu rozpiski (np. JSON).
* **Stratagemy:** Stworzenie nowej zakładki dla Aeldari z podziałem na Stratagemy *Core* oraz te przypisane do konkretnego *Detachmentu*.
* **Kwestie Prawne:** Dodanie w stopce na głównej stronie jasnego disclaimera prawnego informującego o źródłach (Wahapedia, Games Workshop) i niekomercyjnym charakterze projektu.

### Aspekty Wizualne:
* **Karty Jednostek:** Dodanie wirtualnych "zdjęć" jednostek na kartach w stylu grafiki fantasy (przygotowanych wcześniej).
* **Czytelność (Desktop & Mobile):** Dodanie ramek, poprawa czcionek głównych statystyk, uporządkowanie przycisków. Zbliżenie responsywności (wersji na telefon) do standardów aplikacji Games Workshop.

---

## 🟢 FAZA 2: Kompendium Wiedzy (Zasady i Lore)
*Rozbudowa aplikacji o narzędzia przydatne w trakcie samej rozgrywki.*

* **Codex Aeldari (Lore):** Zakładka wprowadzająca w klimat frakcji: historia, informacje o Światostatkach, kluczowe postacie, przykładowe schematy malowania.
* **Zakładka "Zasady Gry":** Menu boczne z rozwijanymi kategoriami tłumaczącymi zasady WH40k:
    * *Słowniczek Broni:* Np. co oznaczają *Lethal Hits*, *Sustained Hits* (wraz z przykładami rzutów kośćmi).
    * *Fazy Rundy:* Krok po roku wyjaśnione fazy (Dowodzenia, Poruszania, Strzelania, Szarży, Walki).
    * *Mechaniki Ogólne:* Co oznacza *Battle-shock* i jakie są jego konsekwencje.

---

## 🔵 FAZA 3: Wielkie Skalowanie i Sojusze (Cały Wszechświat)
*Gdy mechanika z Fazy 1 i 2 działa bezbłędnie dla Aeldari, przenosimy ten szablon na resztę frakcji.*

* **Dodanie pozostałych armii:** Space Marines, Chaos Space Marines, Tyranids, T'au Empire, Necrons, Imperial/Chaos Knights, Astra Militarum i reszta.
* **System Sojuszników (Allies):** Dodanie zasad łączenia armii. Dla Aeldari: możliwość legalnego dobierania jednostek *Harlequins* i *Anhrathe* (Corsairs) lub budowanie armii Ynnari. Dla innych: dodawanie Demonów do Chaosu czy Imperialnych Rycerzy do lojalistów.
* **Unifikacja:** Zapewnienie, że każda nowa armia posiada te same funkcjonalności (Stratagemy, Enhancements, uzbrojenie, wydruki) co Aeldari.

---

## 🟣 FAZA 4: Aktualizacja "UPDATE 4" (Testy i Szlifowanie)
*Ostateczna weryfikacja i dopięcie wszystkiego na ostatni guzik.*

* **Sprawdzenie frakcji Aeldari:** Jeżeli pierwsza armia będzie w pełni gotowa pod każdym względem, przechodzimy do masowego uzupełniania tym samym idealnym wzorem całej reszty frakcji z bazy danych.

---

## 🟤 FAZA 5: Nowy Interfejs i Szybkie Udostępnianie (Multipage App)
*Gdy wszystkie dane są gotowe, przebudowujemy całkowicie sposób poruszania się po stronie, aby ułatwić nawigację.*

* **Strona Główna (Hub):** Zastąpienie obecnego widoku siatką ładnych "kafelków" reprezentujących wszystkie armie.
* **Podstrony Frakcji:** Kliknięcie w kafel przenosi na dedykowaną stronę armii zawierającą sekcje: *Army Builder (koszyk + enhancements)*, *Stratagems*, *Lore/Codex* oraz *Zasady Gry*.
* **Szybkie Udostępnianie (Share via Link):** System kodujący Twoją armię bezpośrednio w adresie URL. Wysyłasz link znajomemu, on klika i od razu widzi całą Twoją rozpiskę w swojej przeglądarce bez pobierania żadnych plików.
* **Nawigacja i Motywy:**
    * Dodanie "Burger Menu" w lewym górnym rogu, pozwalającego na szybką zmianę frakcji bez wracania do strony głównej.
    * Automatyczna zmiana kolorystyki/motywu strony w zależności od wybranej frakcji.
