# Suunnittelukaaviot

**Tietomalli (ER).** Kymmenen taulua ja niiden suhteet. Käynnillä on aina asiakas, mutta siivooja voi puuttua
(jakamaton käynti). Poissaolotaulussa on vain aikaväli ja kirjausaika (raportin mittaria varten), ei syytä. Tarjoustaulussa ei ole syykenttää
kieltäytymiselle.

```mermaid
erDiagram
    CLEANERS ||--o{ CLEANER_SKILLS : "osaa"
    CLEANERS ||--o{ CLEANER_LANGUAGES : "puhuu"
    CLEANERS |o--o{ CUSTOMERS : "on vakiosiivooja"
    CUSTOMERS ||--o{ CUSTOMER_BLOCKS : "estää"
    CLEANERS ||--o{ CUSTOMER_BLOCKS : "on estetty"
    CUSTOMERS ||--o{ VISITS : "tilaa"
    CLEANERS |o--o{ VISITS : "hoitaa"
    CLEANERS ||--o{ ABSENCES : "on poissa"
    VISITS ||--o{ DECISION_LOG : "kirjataan"
    VISITS ||--o{ OFFERS : "tarjotaan"
    CLEANERS ||--o{ OFFERS : "saa tarjouksen"
    CLEANERS |o--o{ DECISION_LOG : "vanha / uusi siivooja"

    CLEANERS {
        int id PK
        text name
        text area
        int max_minutes_per_day
        int no_pet_homes "0 tai 1, ei syytä"
    }
    CLEANER_SKILLS {
        int cleaner_id PK, FK
        text skill PK
    }
    CLEANER_LANGUAGES {
        int cleaner_id PK, FK
        text language PK
    }
    CUSTOMERS {
        int id PK
        text name
        text area
        text pets
        text language
        text access
        int regular_cleaner_id FK "voi olla NULL"
    }
    CUSTOMER_BLOCKS {
        int customer_id PK, FK
        int cleaner_id PK, FK
    }
    VISITS {
        int id PK
        int customer_id FK
        int cleaner_id FK "NULL = jakamaton"
        text date
        text start_time
        int duration_min
        text service
        text status
    }
    ABSENCES {
        int id PK
        int cleaner_id FK
        text start_date
        text end_date
        text created_at "kirjausaika, ei syykenttää"
    }
    DECISION_LOG {
        int id PK
        text created_at
        int visit_id FK
        int old_cleaner_id FK
        int new_cleaner_id FK
        text action
        text reason
    }
    OFFERS {
        int id PK
        int visit_id FK
        int cleaner_id FK
        int round "1 tai 2"
        text status "open, accepted, declined, expired, cancelled"
        text sent_at
        text expires_at "ei syykenttää"
    }
    AREA_TRAVEL {
        text area_a PK
        text area_b PK
        int minutes
    }
```

**Toimintakaavio: sairausaamu.** Poissaolon kirjauksesta asiakkaan viestiluonnokseen ja päivän raporttiin,
mukana haarat "tarjous siivoojille" ja "ei sopivaa sijaista".

```mermaid
flowchart TD
    start(["Aamu: siivooja ilmoittaa olevansa poissa"]) --> absence["Työnjohtaja kirjaa poissaolon<br>(vain aikaväli, ei syytä)"]
    absence --> list["Poissaolevan käynnit siirtyvät listalle<br>”Vaativat toimenpiteitä”"]
    list --> open["Työnjohtaja avaa käynnin"]
    open --> rules["Ehdottomat säännöt sulkevat pois syineen<br>ja pisteytys järjestää loput"]
    rules --> warn["Varoitukset näytetään<br>(esim. avain poissaolevalla)"]
    warn --> any{"Onko sopivia<br>sijaisia?"}
    any -- "Kyllä" --> agreed{"Onko sijainen jo<br>sovittu puhelimessa?"}
    agreed -- "Kyllä" --> choose["Työnjohtaja valitsee sijaisen"]
    agreed -- "Ei" --> offer["Tarjous kierroksittain:<br>1. paras ehdotus, 2. kaksi seuraavaa<br>(asiakkaan nimi piilossa)"]
    offer --> taken{"Ottaako joku<br>vastausajassa?"}
    taken -- "Ensimmäinen hyväksyjä<br>(säännöt tarkistetaan)" --> save
    taken -- "Ei kukaan" --> back["Käynti palaa työnjohtajalle"]
    back -- "Soitto sijaiselle" --> choose
    back -- "Ei sijaista" --> decide
    choose --> check{"Palvelin tarkistaa<br>säännöt uudelleen"}
    check -- "Ei käy" --> error["Virheilmoitus"]
    error --> open
    check -- "Käy" --> save["Tallennus ja päätösloki"]
    save --> msg["Viestiluonnos asiakkaalle<br>(ei mainitse syytä)"]
    any -- "Ei" --> decide{"Työnjohtajan päätös"}
    decide -- "Siirrä" --> moved["Käynti siirretään toiseen päivään"]
    decide -- "Soita" --> phone["Asiakkaalle soitetaan"]
    moved --> log2["Päätösloki ja viestiluonnos"]
    phone --> log2
    msg --> more{"Käyntejä vielä<br>listalla?"}
    log2 --> more
    more -- "Kyllä" --> open
    more -- "Ei" --> report["Raportti lokista ja tarjouksista<br>(hoitoaika, lisätyön jakautuminen, CSV)"]
    report --> stop(["Valmis"])
```

**Käyttöönottokaavio.** Missä mikin osa ajetaan ja miten koodi kulkee GitHubista demoon.

```mermaid
flowchart LR
    dev["Kehittäjän kone"] -- "git push" --> code
    subgraph gh["GitHub"]
        code["Repositorio<br>taifjalo/siivous-sijaisdemo"]
        ci["GitHub Actions<br>pytest-testit ja kattavuus"]
        code -- "jokainen push" --> ci
    end
    code -- "git pull ja Reload" --> pa
    browser["Työnjohtajan ja siivoojan selain<br>(tietokone tai puhelin)"] -- "HTTPS" --> web
    subgraph pa["PythonAnywhere"]
        web["Verkkopalvelin<br>(HTTPS)"]
        static["Staattiset tiedostot<br>/static/"]
        flask["Flask-sovellus<br>app.py"]
        logic["Säännöt<br>matching.py"]
        offers["Tarjouskierrokset<br>offering.py"]
        views["Aikajana ja raportti<br>timeline.py, reporting.py"]
        repo["Tietokantakerros<br>repository.py"]
        sqlite[("demo.sqlite3<br>yhteinen demopäivä")]
        visitors[("visitor_dbs/<br>kävijöiden omat kopiot")]
        web -- "/static/" --> static
        web -- "WSGI" --> flask
        flask --> logic
        flask --> offers
        flask --> views
        views --> logic
        offers --> logic
        offers --> repo
        flask --> repo
        repo --> sqlite
        repo --> visitors
    end
```
