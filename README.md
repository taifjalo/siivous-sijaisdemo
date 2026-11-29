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
  uudelleen ennen tallennusta.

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

## Testaus

15 automaattista testiä (pytest): säännöt demon skenaariota vasten, rajatapaukset (matka-aika ja työajan
raja), tietosuoja (poissaolotaulussa ei ole syykenttää) sekä web-työnkulku päästä päähän. GitHub Actions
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
- Viestejä ei lähetetä, demo tekee vain luonnoksen.
- Matka-ajat ovat aluetasoisia ja kuvitteellisia. Tuotannossa ne tulisivat reitityspalvelusta.
- Siivoojien ja asiakkaiden tietojen muokkausnäkymät puuttuvat.
- Pisteytyksen painot ovat oletuksia, jotka pitäisi säätää yhdessä työnjohdon kanssa.
- Demo on yhteinen kaikille käyttäjille. "Palauta demo alkutilaan" palauttaa lähtötilan.

## Jatkokehitys

Poissaoloilmoitus voisi tulla tekstiviestinä tai puheena samaan rajapintaan. Ihminen vahvistaisi aina
tulkinnan. Puhetta en ottanut mukaan, koska omassa kurssiarvioinnissani (Whisper, viisi omaa nauhoitetta)
suomen sanavirheprosentti oli malleilla 25–63 %. Se ei vielä riitä nimien ja aikojen tunnistamiseen.

## Ajankäyttö

[täydennä: noin X tuntia]

## Tekoälyn käyttö

Käytin tekoälyavusteista kehitystyökalua suunnittelun tukena sekä koodin ja testien kirjoittamisessa.
Rajasin ongelman, tein lopulliset valinnat, kävin koodin läpi ja testasin sen itse.
