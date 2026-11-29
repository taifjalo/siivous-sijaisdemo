# Siivousvuorojen sijaisjako – minidemo

**Demo:** https://taifjalo.pythonanywhere.com (ei tunnuksia)
Kaikki tiedot ovat kuvitteellisia, eikä demolla ole yhteyttä oikeisiin järjestelmiin.

## Ratkaistava ongelma

Aamulla siivooja ilmoittaa olevansa poissa. Työnjohtajan pitää jakaa hänen päivän käyntinsä nopeasti niin,
että asiakkaalle tulee mieluiten tuttu siivooja ja käytännön rajoitteet täyttyvät: taidot, aikataulu
matka-aikoineen, päivän enimmäistyöaika, lemmikit, asiakkaan toiveet ja avaimet.

## Työnkulku

- **Perustyönkulku:** jakamattomalle käynnille (uusi asiakas) haetaan siivooja ehdotuksista.
- **Poikkeustilanne:** siivooja kirjataan poissaolevaksi, ja hänen käyntinsä siirtyvät listalle
  "Vaativat toimenpiteitä". Jokaiselle käynnille näytetään perustellut ehdotukset.
- **Erityistilanteet:** jos sopivaa sijaista ei ole, käynti siirretään tai asiakkaalle soitetaan.
  Jos avain on poissa olevalla siivoojalla, järjestelmä varoittaa. Palvelin tarkistaa valinnan
  uudelleen ennen tallennusta, eikä lomakkeen uudelleenlähetys tallenna samaa päätöstä kahdesti.

Kokeile: kirjaa Sara K. poissaolevaksi, avaa hänen käyntinsä ja valitse sijainen.

## Tärkeimmät valinnat

- **Järjestelmä ehdottaa, työnjohtaja päättää.** Jokainen ehdotus on perusteltu, ja myös poissuljetut
  siivoojat näytetään syineen ("Miksi ei muita?"). Jokainen päätös tallentuu päätöslokiin.
- **Kaksi sääntötyyppiä.** Ehdottomat säännöt sulkevat siivoojan pois (poissaolo, taito, lemmikit,
  asiakkaan esto, aikataulu matka-aikoineen, päivän enimmäistyöaika). Pisteytys järjestää loput:
  tuttu koti, vakiosiivooja, matka-aika, asiakkaan kieli ja tasainen kuormitus.
- **Tietosuoja.** Poissaolon syytä ei kysytä eikä tallenneta, ja asiakkaan viestiluonnos ei mainitse sitä.
- **Tekniikka.** Python, Flask ja SQLite. Säännöt ovat omassa moduulissaan (`matching.py`) ilman tietokanta-
  tai web-riippuvuuksia, joten ne voi testata erikseen. SQLite valittiin, koska demo ei tarvitse erillistä
  tietokantapalvelinta. Sama rakenne siirtyy MySQL- tai MariaDB-kantaan.
- **Demopäivä** lasketaan aina kuluvasta päivästä (viikonloppuna seuraava maanantai), joten demossa on
  aina käyntejä.

## Suunnittelukaaviot

**Tietomalli (ER).** Yhdeksän taulua ja niiden suhteet. Käynnillä on aina asiakas, mutta siivooja voi puuttua
(jakamaton käynti). Poissaolotaulussa on vain aikaväli, ei syytä.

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
        text end_date "ei syykenttää"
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
    AREA_TRAVEL {
        text area_a PK
        text area_b PK
        int minutes
    }
```

**Toimintakaavio: sairausaamu.** Poissaolon kirjauksesta asiakkaan viestiluonnokseen, mukana haara
"ei sopivaa sijaista".

```mermaid
flowchart TD
    start(["Aamu: siivooja ilmoittaa olevansa poissa"]) --> absence["Työnjohtaja kirjaa poissaolon<br>(vain aikaväli, ei syytä)"]
    absence --> list["Poissaolevan käynnit siirtyvät listalle<br>”Vaativat toimenpiteitä”"]
    list --> open["Työnjohtaja avaa käynnin"]
    open --> rules["Ehdottomat säännöt sulkevat pois syineen<br>ja pisteytys järjestää loput"]
    rules --> warn["Varoitukset näytetään<br>(esim. avain poissaolevalla)"]
    warn --> any{"Onko sopivia<br>sijaisia?"}
    any -- "Kyllä" --> choose["Työnjohtaja valitsee sijaisen"]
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
    more -- "Ei" --> stop(["Valmis"])
```

**Käyttöönottokaavio.** Missä mikin osa ajetaan ja miten koodi kulkee GitHubista demoon.

```mermaid
flowchart LR
    dev["Kehittäjän kone"] -- "git push" --> code
    subgraph gh["GitHub"]
        code["Repositorio<br>taifjalo/siivous-sijaisdemo"]
        ci["GitHub Actions<br>pytest, 16 testiä"]
        code -- "jokainen push" --> ci
    end
    code -- "git pull ja Reload" --> pa
    browser["Työnjohtajan selain<br>(tietokone tai puhelin)"] -- "HTTPS" --> web
    subgraph pa["PythonAnywhere"]
        web["Verkkopalvelin<br>(HTTPS)"]
        static["Staattiset tiedostot<br>/static/"]
        flask["Flask-sovellus<br>app.py"]
        logic["Säännöt<br>matching.py"]
        repo["Tietokantakerros<br>repository.py"]
        sqlite[("demo.sqlite3<br>SQLite-tiedosto")]
        web -- "/static/" --> static
        web -- "WSGI" --> flask
        flask --> logic
        flask --> repo
        repo --> sqlite
    end
```

## Testaus

16 automaattista testiä (pytest): säännöt demon skenaariota vasten, rajatapaukset (matka-aika ja työajan
raja), tietosuoja (poissaolotaulussa ei ole syykenttää), web-työnkulku päästä päähän sekä se, ettei sama
päätös tallennu kahdesti. GitHub Actions
ajaa testit jokaisen muutoksen yhteydessä. Lisäksi testasin käyttöliittymän selaimessa tietokoneella
ja puhelimella.

## Käynnistys

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app run              # http://127.0.0.1:5000
```

Testit:

```bash
pip install -r requirements-dev.txt
pytest
```

Tietokanta luodaan ja täytetään kuvitteellisilla tiedoilla automaattisesti ensimmäisellä käynnistyksellä.

## Rajaukset ja keskeneräiset asiat

- Ei kirjautumista eikä käyttäjärooleja.
- Lomakkeissa ei ole CSRF-suojausta, koska demossa ei ole kirjautumista. Tuotannossa se lisättäisiin
  (esim. Flask-WTF).
- Viestejä ei lähetetä, demo tekee vain luonnoksen.
- Matka-ajat ovat aluetasoisia ja kuvitteellisia. Tuotannossa ne tulisivat reitityspalvelusta.
- Siivoojien ja asiakkaiden tietojen muokkausnäkymät puuttuvat.
- Pisteytyksen painot ovat oletuksia, jotka pitäisi säätää yhdessä työnjohdon kanssa.
- Demo on yhteinen kaikille käyttäjille. "Palauta demo alkutilaan" palauttaa lähtötilan.

## Jatkokehitys

Poissaoloilmoitus voisi tulla tekstiviestinä tai puheena samaan rajapintaan. Ihminen vahvistaisi aina
tulkinnan. Puhetta en ottanut mukaan, koska omassa kurssiarvioinnissani (Whisper, viisi omaa nauhoitetta)
suomen sanavirheprosentti oli malleilla 25–63 %. Se ei vielä riitä nimien ja aikojen tunnistamiseen.


## Tekoälyn käyttö

Käytin tekoälyavusteista kehitystyökalua suunnittelun tukena sekä Frontendin koodin ja testien kirjoittamisessa.
Rajasin ongelman, tein lopulliset valinnat, kävin koodin läpi ja testasin sen itse.
