"""
translator.py — Hybrydowe spolszczenie opisów zasad Warhammer 40k 10. edycji.

Złota zasada:
  Nazwy własne zdolności (np. "Deep Strike", "Herald of Ynnead"),
  słowa kluczowe broni (np. [LETHAL HITS], [HEAVY]),
  nazwy faz (Fight phase, Shooting phase, Command phase…) oraz
  statystyki (Wounds, Toughness, Hit roll, Wound roll…)
  POZOSTAJĄ po angielsku wewnątrz polskiego tekstu.

Tłumaczone są wyłącznie opakowania gramatyczne, spójniki i
powszechne zwroty opisowe.
"""

from __future__ import annotations

import re

# ─────────────────────────────────────────────────────────────────────────────
#  Pattern table
#  Rules:
#    • Dłuższe / bardziej szczegółowe wzorce ZAWSZE przed krótszymi.
#    • Używamy re.IGNORECASE — pierwsze słowo zamiany zawiera właściwą wielkość.
#    • Nazwy faz, statystyki i słowa kluczowe zostawiamy dosłownie.
# ─────────────────────────────────────────────────────────────────────────────

_PATTERNS: list[tuple[str, str]] = [

    # ── Normalizacja apostrofów (encoding artefacts) ──────────────────────────
    (r"[\u2018\u2019\u02bc\ufffd]s\b", r"'s"),   # model\u2019s → model's

    # ── Timing — "At the start / end of…" ────────────────────────────────────
    (r"At the start of your Command phase",
        "Na początku twojej Command phase"),
    (r"At the start of your opponent.?s Command phase",
        "Na początku Command phase przeciwnika"),
    (r"At the start of your Shooting phase",
        "Na początku twojej Shooting phase"),
    (r"At the start of your Movement phase",
        "Na początku twojej Movement phase"),
    (r"At the start of your Charge phase",
        "Na początku twojej Charge phase"),
    (r"At the start of the first battle round",
        "Na początku pierwszej rundy bitwy"),
    (r"At the start of each battle round",
        "Na początku każdej rundy bitwy"),
    (r"At the start of the battle",
        "Na początku bitwy"),

    (r"At the end of your Movement phase",
        "Na końcu twojej Movement phase"),
    (r"At the end of your Shooting phase",
        "Na końcu twojej Shooting phase"),
    (r"At the end of your Command phase",
        "Na końcu twojej Command phase"),
    (r"At the end of the Fight phase",
        "Na końcu Fight phase"),
    (r"At the end of your opponent.?s turn",
        "Na końcu tury przeciwnika"),
    (r"At the end of each turn",
        "Na końcu każdej tury"),
    (r"At the end of the turn",
        "Na końcu tury"),

    (r"Until the end of the phase",   "Do końca fazy"),
    (r"until the end of the phase",   "do końca fazy"),
    (r"Until the end of the turn",    "Do końca tury"),
    (r"until the end of the turn",    "do końca tury"),
    (r"Until the end of the battle",  "Do końca bitwy"),
    (r"until the end of the battle",  "do końca bitwy"),
    (r"Until the start of your next Command phase",
        "do początku twojej następnej Command phase"),
    (r"until the start of your next Command phase",
        "do początku twojej następnej Command phase"),

    # ── Timing — "once per…" / "in your … phase" ─────────────────────────────
    (r"Once per battle round",  "Raz na rundę bitwy"),
    (r"once per battle round",  "raz na rundę bitwy"),
    (r"Once per battle",        "Raz na bitwę"),
    (r"once per battle",        "raz na bitwę"),
    (r"Once per turn",          "Raz na turę"),
    (r"once per turn",          "raz na turę"),

    (r"In your Command phase",   "W twojej Command phase"),
    (r"in your Command phase",   "w twojej Command phase"),
    (r"In your Shooting phase",  "W twojej Shooting phase"),
    (r"in your Shooting phase",  "w twojej Shooting phase"),
    (r"In your Movement phase",  "W twojej Movement phase"),
    (r"in your Movement phase",  "w twojej Movement phase"),
    (r"In your Charge phase",    "W twojej Charge phase"),
    (r"in your Charge phase",    "w twojej Charge phase"),
    (r"In your Fight phase",     "W twojej Fight phase"),
    (r"in your Fight phase",     "w twojej Fight phase"),

    (r"Before the battle,",  "Przed bitwą,"),
    (r"before the battle,",  "przed bitwą,"),
    (r"during the battle",   "podczas bitwy"),

    # ── "Each time a/this model/unit…" triggers ───────────────────────────────
    (r"Each time a model in this unit makes a ranged attack",
        "Za każdym razem, gdy model w tej jednostce wykonuje atak dystansowy"),
    (r"each time a model in this unit makes a ranged attack",
        "za każdym razem, gdy model w tej jednostce wykonuje atak dystansowy"),
    (r"Each time a model in this unit makes a melee attack",
        "Za każdym razem, gdy model w tej jednostce wykonuje atak wręcz"),
    (r"each time a model in this unit makes a melee attack",
        "za każdym razem, gdy model w tej jednostce wykonuje atak wręcz"),
    (r"Each time a model in this unit makes an attack",
        "Za każdym razem, gdy model w tej jednostce wykonuje atak"),
    (r"each time a model in this unit makes an attack",
        "za każdym razem, gdy model w tej jednostce wykonuje atak"),

    (r"Each time this model makes a ranged attack",
        "Za każdym razem, gdy ten model wykonuje atak dystansowy"),
    (r"each time this model makes a ranged attack",
        "za każdym razem, gdy ten model wykonuje atak dystansowy"),
    (r"Each time this model makes a melee attack",
        "Za każdym razem, gdy ten model wykonuje atak wręcz"),
    (r"each time this model makes a melee attack",
        "za każdym razem, gdy ten model wykonuje atak wręcz"),
    (r"Each time this model makes an attack",
        "Za każdym razem, gdy ten model wykonuje atak"),
    (r"each time this model makes an attack",
        "za każdym razem, gdy ten model wykonuje atak"),
    (r"Each time this model makes a Normal",
        "Za każdym razem, gdy ten model wykonuje Normal"),
    (r"each time this model makes a Normal",
        "za każdym razem, gdy ten model wykonuje Normal"),

    (r"Each time the bearer.?s unit makes a Normal",
        "Za każdym razem, gdy jednostka noszącego wykonuje Normal"),
    (r"each time the bearer.?s unit makes a Normal",
        "za każdym razem, gdy jednostka noszącego wykonuje Normal"),

    (r"Each time an attack is allocated to this model",
        "Za każdym razem, gdy atak jest przypisany do tego modelu"),
    (r"each time an attack is allocated to this model",
        "za każdym razem, gdy atak jest przypisany do tego modelu"),
    (r"Each time an attack targets this model.?s unit",
        "Za każdym razem, gdy atak celuje w jednostkę tego modelu"),
    (r"each time an attack targets this model.?s unit",
        "za każdym razem, gdy atak celuje w jednostkę tego modelu"),
    (r"Each time an attack targets this unit",
        "Za każdym razem, gdy atak celuje w tę jednostkę"),
    (r"each time an attack targets this unit",
        "za każdym razem, gdy atak celuje w tę jednostkę"),
    (r"Each time an attack",
        "Za każdym razem, gdy atak"),
    (r"each time an attack",
        "za każdym razem, gdy atak"),

    (r"Each time a friendly model",  "Za każdym razem, gdy przyjazny model"),
    (r"each time a friendly model",  "za każdym razem, gdy przyjazny model"),
    (r"Each time a friendly unit",   "Za każdym razem, gdy przyjazna jednostka"),
    (r"each time a friendly unit",   "za każdym razem, gdy przyjazna jednostka"),

    (r"Each time this model is set up on the battlefield",
        "Za każdym razem, gdy ten model jest rozstawiany na polu bitwy"),
    (r"each time this model is set up on the battlefield",
        "za każdym razem, gdy ten model jest rozstawiany na polu bitwy"),
    (r"When this unit is set up on the battlefield",
        "Gdy ta jednostka jest rozstawiana na polu bitwy"),
    (r"when this unit is set up on the battlefield",
        "gdy ta jednostka jest rozstawiana na polu bitwy"),
    (r"When this model is set up on the battlefield",
        "Gdy ten model jest rozstawiany na polu bitwy"),
    (r"when this model is set up on the battlefield",
        "gdy ten model jest rozstawiany na polu bitwy"),

    (r"Each time this model Advances",  "Za każdym razem, gdy ten model wykonuje Advance"),
    (r"each time this model Advances",  "za każdym razem, gdy ten model wykonuje Advance"),

    (r"Each time you spend a Battle Focus token",
        "Za każdym razem, gdy wydajesz żeton Battle Focus"),
    (r"each time you spend a Battle Focus token",
        "za każdym razem, gdy wydajesz żeton Battle Focus"),

    # ── "When an enemy unit…" triggers ───────────────────────────────────────
    (r"[Ww]hen an enemy unit ends a Normal , Advance or Fall Back move within (\d+)\"",
        r"Gdy wroga jednostka kończy ruch Normal, Advance lub Fall Back w odległości \1\""),
    (r"[Ww]hen its unit is targeted with a Stratagem",
        "gdy jej jednostka jest celem Stratagematu"),
    (r"[Ww]hen this model is selected to shoot",
        "Gdy ten model zostaje wybrany do strzelania"),

    # ── "While this model…" conditionals ─────────────────────────────────────
    (r"While this model is leading a unit,",
        "Dopóki ten model prowadzi jednostkę,"),
    (r"while this model is leading a unit,",
        "dopóki ten model prowadzi jednostkę,"),

    (r"While this model has (\d+[-–]\d+) wounds remaining,",
        r"Dopóki ten model ma \1 pozostałych Wounds,"),
    (r"while this model has (\d+[-–]\d+) wounds remaining,",
        r"dopóki ten model ma \1 pozostałych Wounds,"),

    (r"While this model is within (\d+)\" of",
        r"Dopóki ten model jest w odległości \1\" od"),
    (r"while this model is within (\d+)\" of",
        r"dopóki ten model jest w odległości \1\" od"),
    (r"While this unit is within (\d+)\" of",
        r"Dopóki ta jednostka jest w odległości \1\" od"),
    (r"while this unit is within (\d+)\" of",
        r"dopóki ta jednostka jest w odległości \1\" od"),
    (r"while within (\d+)\" of",
        r"będąc w odległości \1\" od"),

    (r"While this model is on the battlefield",
        "Dopóki ten model jest na polu bitwy"),
    (r"while this model is on the battlefield",
        "dopóki ten model jest na polu bitwy"),
    (r"While a friendly AELDARI unit is within (\d+)\" of this model",
        r"Dopóki przyjazna jednostka AELDARI jest w odległości \1\" od tego modelu"),

    # ── Setup / deployment ────────────────────────────────────────────────────
    (r"after both players have deployed their armies and determined who has the first turn,",
        "po tym, jak obaj gracze rozstawili swoje armie i ustalili, kto idzie pierwszy,"),
    (r"If your army includes this model,",
        "Jeśli twoja armia zawiera ten model,"),
    (r"Before the battle, select one unit from your opponent.?s army",
        "Przed bitwą wybierz jedną jednostkę z armii przeciwnika"),
    (r"you can select one RANGERS or SHROUD RUNNERS unit from your army and redeploy that unit",
        "możesz wybrać jedną jednostkę RANGERS lub SHROUD RUNNERS ze swojej armii i ponownie ją rozstawić"),
    (r"set up on the battlefield",           "rozstaw na polu bitwy"),
    (r"deployed as a separate unit",         "rozstawiony jako osobna jednostka"),
    (r"place it into Strategic Reserves",    "umieść ją w Strategic Reserves"),
    (r"remove it from the battlefield",      "usuń ją z pola bitwy"),
    (r"remove this unit from the battlefield", "usuń tę jednostkę z pola bitwy"),
    (r"place it? into Strategic Reserves",   "umieść w Strategic Reserves"),

    # ── "can make a Normal move" / movement actions ───────────────────────────
    (r"make a Normal move of up to D6\"",    "wykonaj Normal move do D6\""),
    (r"make a Normal move of up to (\d+)\"", r"wykonaj Normal move do \1\""),
    (r"can make a Normal move",              "może wykonać Normal move"),
    (r"makes? a Normal , Advance , Fall Back or Charge move",
        "wykonuje Normal, Advance, Fall Back lub Charge move"),
    (r"Normal , Advance , Fall Back or Charge move",
        "Normal, Advance, Fall Back lub Charge move"),
    (r"Normal , Advance or Fall Back move",  "Normal, Advance lub Fall Back move"),
    (r"ends a Normal , Advance or Fall Back move",
        "kończy ruch Normal, Advance lub Fall Back"),
    (r"is not eligible to declare a charge",  "nie może deklarować szarży"),
    (r"declare a charge",                     "zadeklaruj szarżę"),
    (r"do not make an Advance roll for it",
        "nie wykonuj rzutu Advance dla tej jednostki"),
    (r"add 6\" to the Move characteristic",  "dodaj 6\" do Move characteristic"),

    # ── Hit / Wound / Damage rolls ────────────────────────────────────────────
    (r"a successful unmodified Hit roll scores a Critical Hit",
        "udany niemodyfikowany Hit roll daje Critical Hit"),
    (r"re-roll a Hit roll of 1",       "przerzuć Hit roll o wyniku 1"),
    (r"re-roll the Hit roll",          "przerzuć Hit roll"),
    (r"re-roll the Wound roll",        "przerzuć Wound roll"),
    (r"re-roll the Damage roll",       "przerzuć rzut Damage"),
    (r"re-roll the saving throw",      "przerzuć Saving Throw"),
    (r"re-roll Advance rolls",         "przerzuć rzuty Advance"),
    (r"re-roll Charge rolls",          "przerzuć rzuty Charge"),
    (r"re-roll any rolls made for that unit", "przerzuć dowolne rzuty wykonane dla tej jednostki"),
    (r"re-roll any or all Hit rolls",  "przerzuć dowolne lub wszystkie Hit roll"),
    (r"re-roll the Advance rolls",     "przerzuć rzuty Advance"),
    (r"you can re-roll",               "możesz przerzucić"),
    (r"can re-roll",                   "może przerzucić"),

    (r"add 1 to the Hit roll",         "dodaj 1 do Hit roll"),
    (r"add 1 to the Wound roll",       "dodaj 1 do Wound roll"),
    (r"add (\d+) to the Hit roll",     r"dodaj \1 do Hit roll"),
    (r"add (\d+) to the Wound roll",   r"dodaj \1 do Wound roll"),
    (r"subtract 1 from the Hit roll",  "odejmij 1 od Hit roll"),
    (r"subtract 1 from the Wound roll","odejmij 1 od Wound roll"),
    (r"subtract (\d+) from the Hit roll",   r"odejmij \1 od Hit roll"),
    (r"subtract (\d+) from the Wound roll", r"odejmij \1 od Wound roll"),
    (r"subtract (\d+) from that test", r"odejmij \1 od tego testu"),
    (r"subtract (\d+) from its Objective Control characteristic",
        r"odejmij \1 od jego Objective Control characteristic"),

    (r"halve the Damage characteristic of that attack",
        "podziel Damage characteristic tego ataku na pół"),
    (r"change the Damage characteristic of that attack to 0",
        "zmień Damage characteristic tego ataku na 0"),
    (r"a Damage characteristic of (\d+)", r"Damage characteristic równą \1"),
    (r"has a Toughness characteristic of (\d+)",
        r"posiada Toughness characteristic równą \1"),
    (r"to an unmodified 6",            "na niemodyfikowane 6"),
    (r"change the result of one Hit roll or one Wound roll",
        "zmień wynik jednego Hit roll lub Wound roll"),
    (r"made for a model in this unit",  "wykonanego dla modelu w tej jednostce"),

    # ── Invulnerable save / Feel No Pain ─────────────────────────────────────
    (r"The bearer has a (\d+)\+ invulnerable save",
        r"Noszący posiada \1+ invulnerable save"),
    (r"has a (\d+)\+ invulnerable save",  r"posiada \1+ invulnerable save"),
    (r"the first time a saving throw is failed for",
        "pierwszy raz, gdy Saving Throw nie powiedzie się dla"),
    (r"saving throw is failed for",     "Saving Throw nie powiedzie się dla"),
    (r"has the Feel No Pain (\d+)\+ ability",
        r"posiada zdolność Feel No Pain \1+"),
    (r"Feel No Pain (\d+)\+",          r"Feel No Pain \1+"),

    # ── Weapon ability tags [IN BRACKETS] ─────────────────────────────────────
    (r"have the \[([^\]]+)\] and \[([^\]]+)\] abilities",
        r"posiadają zdolności [\1] i [\2]"),
    (r"have the \[([^\]]+)\] ability",  r"posiadają zdolność [\1]"),
    (r"has the \[([^\]]+)\] ability",   r"posiada zdolność [\1]"),
    (r"the \[([^\]]+)\] and \[([^\]]+)\] abilities",
        r"zdolności [\1] i [\2]"),
    (r"the \[([^\]]+)\] ability",       r"zdolność [\1]"),
    (r"Weapons equipped by models in this unit have the",
        "Broń w tej jednostce posiada zdolność"),
    (r"Ranged weapons equipped by models in the bearer.?s unit have the",
        "Bronie dystansowe w jednostce noszącego posiadają zdolność"),
    (r"Ranged weapons equipped by models in this unit have the",
        "Bronie dystansowe w tej jednostce posiadają zdolność"),
    (r"Ranged weapons equipped by models in this unit",
        "Bronie dystansowe w tej jednostce"),

    # ── Targeting / selection ─────────────────────────────────────────────────
    (r"select one enemy unit \(excluding MONSTERS and VEHICLES\)",
        "wybierz jedną wrogą jednostkę (z wyjątkiem MONSTERS i VEHICLES)"),
    (r"select one enemy unit",          "wybierz jedną wrogą jednostkę"),
    (r"select one friendly AELDARI unit", "wybierz jedną przyjazną jednostkę AELDARI"),
    (r"select one friendly",            "wybierz jedną przyjazną"),
    (r"select one unit from your opponent.?s army",
        "wybierz jedną jednostkę z armii przeciwnika"),
    (r"select one unit from your army", "wybierz jedną jednostkę ze swojej armii"),
    (r"targeting that unit",            "celując w tę jednostkę"),
    (r"targeting an enemy unit",        "celując w wrogą jednostkę"),
    (r"that targets that enemy unit",   "który celuje w tę wrogą jednostkę"),
    (r"that targets a unit that can FLY",
        "który celuje w jednostkę mogącą FLY"),
    (r"that unit must take a Battle-shock test",
        "ta jednostka musi wykonać Battle-shock test"),
    (r"was eligible to fight this phase",
        "była uprawniona do walki w tej fazie"),
    (r"that unit is not eligible to fight this phase",
        "ta jednostka nie jest uprawniona do walki w tej fazie"),
    (r"hit by one or more of those attacks",
        "trafiony przez jeden lub więcej z tych ataków"),
    (r"destroyed a model in that enemy unit",
        "zniszczyłeś model w tej wrogiej jednostce"),

    # ── Stratagem / CP ────────────────────────────────────────────────────────
    (r"you can target this unit with the Heroic Intervention Stratagem for 0CP",
        "możesz wybrać tę jednostkę jako cel Stratagematu Heroic Intervention za 0CP"),
    (r"can do so even if you have already used that Stratagem on a different unit this phase",
        "możesz to zrobić nawet jeśli użyłeś już tego Stratagematu na innej jednostce w tej fazie"),
    (r"targeted with a Stratagem",      "celem Stratagematu"),
    (r"that Stratagem",                 "tego Stratagematu"),
    (r"reduce the CP cost of that usage of that Stratagem by 1CP",
        "zmniejsz koszt CP użycia tego Stratagematu o 1CP"),
    (r"you gain (\d+)CP",              r"otrzymujesz \1CP"),
    (r"you gain 1 Battle Focus token",  "otrzymujesz 1 żeton Battle Focus"),
    (r"roll one D6: on a (\d)\+,",     r"rzuć jedną D6: na \1+,"),

    # ── Positioning ───────────────────────────────────────────────────────────
    (r"within Engagement Range of one or more enemy units",
        "w Engagement Range jednej lub więcej wrogich jednostek"),
    (r"within Engagement Range of",    "w Engagement Range"),
    (r"not within Engagement Range",   "poza Engagement Range"),
    (r"within (\d+)\" of this model",  r"w odległości \1\" od tego modelu"),
    (r"within (\d+)\" of this unit",   r"w odległości \1\" od tej jednostki"),
    (r"within (\d+)\" of and visible to",
        r"w odległości \1\" od i widzianego przez"),
    (r"within (\d+)\" of",            r"w odległości \1\" od"),
    (r"within range of an objective marker",  "w zasięgu markera celu"),
    (r"within half range",             "w połowie zasięgu"),
    (r"on the battlefield",            "na polu bitwy"),
    (r"from the battlefield",          "z pola bitwy"),

    # ── Transport ─────────────────────────────────────────────────────────────
    (r"that disembarked from this TRANSPORT this turn",
        "który w tej turze wyokrętował się z tego TRANSPORT"),
    (r"embarked within this TRANSPORT",  "zaokrętowany w tym TRANSPORT"),
    (r"embarked within another TRANSPORT", "zaokrętowany w innym TRANSPORT"),
    (r"is split into two units",
        "zostaje podzielona na dwie jednostki"),
    (r"each containing as equal a number of models as possible",
        "każda z możliwie równą liczbą modeli"),
    (r"make a note of which models form each of the two new units",
        "zanotuj, które modele tworzą każdą z dwóch nowych jednostek"),

    # ── Battle Focus / Agile Manoeuvre / Aspect Shrine ────────────────────────
    (r"perform an Agile Manoeuvre",     "wykonać Agile Manoeuvre"),
    (r"performing an Agile Manoeuvre",  "wykonywania Agile Manoeuvre"),
    (r"spend a Battle Focus token to enable that unit to perform an Agile Manoeuvre",
        "wydajesz żeton Battle Focus, aby ta jednostka mogła wykonać Agile Manoeuvre"),
    (r"for each Aspect Shrine token this unit has",
        "za każdy żeton Aspect Shrine tej jednostki"),
    (r"Place an? (\w+) token next to the unit",
        r"Umieść żeton \1 obok jednostki"),

    # ── Objective Control / Lone Operative ───────────────────────────────────
    (r"has the Lone Operative ability",  "posiada zdolność Lone Operative"),
    (r"unless it is leading a unit",    "o ile nie prowadzi jednostki"),
    (r"WRAITH CONSTRUCT models in that unit have the Feel No Pain (\d+)\+ ability",
        r"modele WRAITH CONSTRUCT w tej jednostce posiadają zdolność Feel No Pain \1+"),

    # ── "if this model…" / "if this unit…" ───────────────────────────────────
    (r"if this model is not within Engagement Range",
        "jeśli ten model nie jest w Engagement Range"),
    (r"if this unit is not within Engagement Range",
        "jeśli ta jednostka nie jest w Engagement Range"),
    (r"if this model is on the battlefield",
        "jeśli ten model jest na polu bitwy"),

    # ── after/before shooting/moving ─────────────────────────────────────────
    (r"After this model has finished making",
        "Po tym, jak ten model zakończył wykonywanie"),
    (r"after this model has shot,",    "po tym, jak ten model oddał strzały,"),
    (r"after that unit has shot,",     "po tym, jak ta jednostka oddała strzały,"),
    (r"after this unit has shot,",     "po tym, jak ta jednostka oddała strzały,"),
    (r"just after selecting a target for this model",
        "zaraz po wybraniu celu dla tego modelu"),
    (r"roll one D6 for the target unit and every other unit within (\d+)\"",
        r"rzuć jedną D6 dla jednostki docelowej i każdej innej jednostki w odległości \1\""),
    (r"the unit being rolled for is struck by",
        "jednostka, dla której rzucasz, zostaje trafiona przez"),
    (r"after this model has finished making",
        "po tym, jak ten model zakończył wykonywanie"),

    # ── "until that attack is resolved" ──────────────────────────────────────
    (r"until that attack is resolved",  "do momentu rozstrzygnięcia tego ataku"),

    # ── Shooting phase specifics ──────────────────────────────────────────────
    (r"select one of the abilities below",  "wybierz jedną z poniższych zdolności"),
    (r"this model.?s ([A-Z][a-z ]+) has that ability",
        r"ten model posiada zdolność \1"),
    (r"has that ability",               "posiada tę zdolność"),
    (r"can use this ability",           "może użyć tej zdolności"),
    (r"can use it",                     "może jej użyć"),

    # ── D-impaler / D-rift specifics ─────────────────────────────────────────
    (r"roll one D6 for the target unit",
        "rzuć jedną D6 dla jednostki docelowej"),
    (r"on a (\d+)\+, the unit being rolled for is struck by a D-rift",
        r"na \1+, jednostka zostaje trafiona przez D-rift"),
    (r"re-roll a Damage roll of 1. If that attack targets a TITANIC unit, you can re-roll the Damage roll instead",
        "przerzuć rzut Damage o wyniku 1. Jeśli atak celuje w jednostkę TITANIC, możesz przerzucić cały rzut Damage"),

    # ── Missing mid-sentence fragments ───────────────────────────────────────
    (r"reduce the CP cost of that usage of that Stratagem by 1CP",
        "zmniejsz koszt CP użycia tego Stratagematu o 1CP"),
    (r"reduce the CP cost of that",     "zmniejsz koszt CP tego"),
    (r"add (\d+) to Advance and Charge rolls made for that unit",
        r"dodaj \1 do rzutów Advance i Charge wykonanych dla tej jednostki"),
    (r"add (\d+) to Advance and Charge rolls",
        r"dodaj \1 do rzutów Advance i Charge"),
    (r"rolls? made for that unit",      "rzuty wykonane dla tej jednostki"),
    (r"rolls? made for this unit",      "rzuty wykonane dla tej jednostki"),
    (r"if that unit is not within Engagement Range",
        "jeśli ta jednostka nie jest w Engagement Range"),
    (r"if that unit contains",          "jeśli ta jednostka zawiera"),
    (r"while it is performing",         "podczas wykonywania"),
    (r"while it is not within",         "gdy nie jest w"),
    (r"it can make a",                  "może wykonać"),
    (r"it can use",                     "może użyć"),
    (r"it can",                         "może"),
    (r"Instead,",                       "Zamiast tego,"),
    (r"instead,",                       "zamiast tego,"),
    (r"When doing so,",                 "Robiąc to,"),
    (r"when doing so,",                 "robiąc to,"),
    (r"after that unit has shot,",      "po tym, jak ta jednostka oddała strzały,"),
    (r"after this unit has shot,",      "po tym, jak ta jednostka oddała strzały,"),
    (r"made for that unit",             "wykonane dla tej jednostki"),
    (r"made for this unit",             "wykonane dla tej jednostki"),
    (r"for that unit",                  "dla tej jednostki"),
    (r"for this unit",                  "dla tej jednostki"),
    (r"to enable that unit to",         "aby ta jednostka mogła"),
    (r"to enable this unit to",         "aby ta jednostka mogła"),
    (r"is not eligible to fight",       "nie jest uprawniona do walki"),
    (r"eligible to fight",              "uprawniona do walki"),
    (r"was eligible to",                "była uprawniona do"),
    (r"Before the battle, at the start of the Declare Battle Formations step,",
        "Przed bitwą, na początku kroku Declare Battle Formations,"),
    (r"you can re-roll Advance rolls made for that unit",
        "możesz przerzucić rzuty Advance wykonane dla tej jednostki"),
    (r"and you can re-roll any rolls made for that unit",
        "i możesz przerzucić dowolne rzuty wykonane dla tej jednostki"),
    (r"you can re-roll",                "możesz przerzucić"),
    (r"and you can",                    "i możesz"),
    (r"you can",                        "możesz"),
    (r"of models in that unit",         "modeli w tej jednostce"),
    (r"of models in this unit",         "modeli w tej jednostce"),
    (r"for each (\w+) token it has",    r"za każdy posiadany żeton \1"),
    (r"its ([A-Z][a-zA-Z ']+) weapon",  r"jego broń \1"),
    (r"usage of that Stratagem",        "użycia tego Stratagematu"),
    (r"(?<!\w)by 1CP(?!\w)",            "o 1CP"),
    (r"(?<!\w)and(?!\w)",               "i"),
    (r"(?<!\w)or(?!\w)",                "lub"),

    # ── Common connectors / conditionals ─────────────────────────────────────
    (r"If your army includes this model,",
        "Jeśli twoja armia zawiera ten model,"),
    (r"excluding CHARACTER models",    "z wyjątkiem modeli CHARACTER"),
    (r"that contains one or more other models",
        "zawierająca jeden lub więcej innych modeli"),
    (r"If it does,",      "Jeśli tak zrobi,"),
    (r"if it does,",      "jeśli tak zrobi,"),
    (r"If you do,",       "Jeśli tak zrobisz,"),
    (r"if you do,",       "jeśli tak zrobisz,"),
    (r"In addition,",     "Ponadto,"),
    (r"in addition,",     "ponadto,"),
    (r"Otherwise,",       "W przeciwnym razie,"),
    (r"otherwise,",       "w przeciwnym razie,"),
    (r"you can select",   "możesz wybrać"),
    (r"you can remove",   "możesz usunąć"),
    (r"you can ignore any or all modifiers to that attack.?s Ballistic Skill characteristic and any or all modifiers to the Hit roll",
        "możesz zignorować dowolne lub wszystkie modyfikatory do Ballistic Skill characteristic tego ataku i do Hit roll"),
    (r"ignore any vertical distance when determining the total distance",
        "ignoruj wszelki dystans pionowy przy wyznaczaniu całkowitego dystansu"),

    # ── "this model" / "this unit" / "the bearer" ────────────────────────────
    (r"one model from your army with this ability",
        "jeden model z twojej armii z tą zdolnością"),
    (r"one or more WRAITH CONSTRUCT",   "jedną lub więcej WRAITH CONSTRUCT"),
    (r"one or more friendly WRAITH CONSTRUCT",
        "jedną lub więcej przyjaznych WRAITH CONSTRUCT"),
    (r"one or more friendly",           "jedną lub więcej przyjaznych"),
    (r"one or more enemy units",        "jedną lub więcej wrogich jednostek"),
    (r"friendly AELDARI model",         "przyjaznym modelem AELDARI"),
    (r"friendly AELDARI unit",          "przyjazną jednostką AELDARI"),
    (r"friendly model",                 "przyjaznym modelem"),
    (r"friendly unit",                  "przyjazną jednostką"),
    (r"enemy unit",                     "wrogą jednostkę"),
    (r"enemy units",                    "wrogich jednostek"),
    (r"the bearer.?s unit",             "jednostka noszącego"),
    (r"the bearer",                     "noszący"),
    (r"that unit",                      "tej jednostki"),
    (r"this unit",                      "tej jednostki"),
    (r"this model",                     "ten model"),
    (r"that model",                     "ten model"),
    (r"models? in this unit",           "model w tej jednostce"),
    (r"Designer.?s Note:",              "Nota projektanta:"),

    # ── Dice / number expressions ─────────────────────────────────────────────
    (r"roll one D6",    "rzuć jedną D6"),
    (r"roll one D3",    "rzuć jedną D3"),
    (r"on a (\d)\+,",  r"na \1+,"),
    (r"up to D3\+3\"",  "do D3+3\""),
    (r"up to D6\"",     "do D6\""),
    (r"regains up to D3 lost wounds",   "odzyskuje do D3 utraconych Wounds"),
    (r"regains (\d+) lost wound",       r"odzyskuje \1 utracone Wounds"),

    # ── Aspect Shrine token explanation (truncated in data) ──────────────────
    (r"Designer.?s Note: Place an? (\w+) token next to the unit for each (\w+) token it has",
        r"Nota projektanta: Umieść żeton \1 obok jednostki dla każdego posiadanego żetonu \2"),
]


# ─────────────────────────────────────────────────────────────────────────────
#  Weapon ability display names (keyword → properly capitalised English label)
#  Per the golden rule these stay in English; we just normalise capitalisation.
# ─────────────────────────────────────────────────────────────────────────────

_WEAPON_ABILITY_PREFIXES: list[tuple[str, str]] = [
    ("anti-character",  "Anti-Character"),
    ("anti-epic hero",  "Anti-Epic Hero"),
    ("anti-fly",        "Anti-Fly"),
    ("anti-infantry",   "Anti-Infantry"),
    ("anti-monster",    "Anti-Monster"),
    ("anti-vehicle",    "Anti-Vehicle"),
    ("rapid fire",      "Rapid Fire"),
    ("sustained hits",  "Sustained Hits"),
    ("melta",           "Melta"),
    ("anti-",           "Anti-"),
]

_WEAPON_ABILITY_EXACT: dict[str, str] = {
    "assault":          "Assault",
    "blast":            "Blast",
    "devastating wounds": "Devastating Wounds",
    "extra attacks":    "Extra Attacks",
    "hazardous":        "Hazardous",
    "heavy":            "Heavy",
    "ignores cover":    "Ignores Cover",
    "indirect fire":    "Indirect Fire",
    "lance":            "Lance",
    "lethal hits":      "Lethal Hits",
    "linked fire":      "Linked Fire",
    "pistol":           "Pistol",
    "precision":        "Precision",
    "psychic":          "Psychic",
    "torrent":          "Torrent",
    "twin-linked":      "Twin-Linked",
}


def translate_weapon_ability(ability: str) -> str:
    """Normalise capitalisation of a weapon rule keyword (stays English)."""
    key = ability.strip().lower()
    if key in _WEAPON_ABILITY_EXACT:
        return _WEAPON_ABILITY_EXACT[key]
    for prefix, display in _WEAPON_ABILITY_PREFIXES:
        if key.startswith(prefix):
            suffix = ability.strip()[len(prefix):].strip()
            return f"{display} {suffix}".strip() if suffix else display
    return ability.title()


# ─────────────────────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────────────────────

def translate_text(text: str) -> str:
    """
    Apply pattern-based hybrid translation to a WH40k rule description.

    English phase names, ability keyword names and stat names are preserved
    inside the Polish surrounding text.
    Matching is case-insensitive so mid-sentence phrases are caught too.
    """
    if not text or text in ("N/A", ""):
        return text
    result = text
    for pattern, replacement in _PATTERNS:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return result
