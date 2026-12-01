# Siivousvuorojen sijaisjako – minidemo

**Demo:** https://taifjalo.pythonanywhere.com (ei tunnuksia; verkossa ainakin 29.12.2026 asti)
Kaikki tiedot ovat kuvitteellisia, eikä demolla ole yhteyttä oikeisiin järjestelmiin.

**Kokeile (1 min):** kirjaa Sara K. poissaolevaksi, avaa hänen käyntinsä ja valitse sijainen.

![Ehdotukset poissa olevan siivoojan käynnille](docs/kuvakaappaus.png)

## Ratkaistava ongelma

Aamulla siivooja ilmoittaa olevansa poissa. Työnjohtajan pitää jakaa hänen päivän käyntinsä nopeasti niin,
että asiakkaalle tulee mieluiten tuttu siivooja ja käytännön rajoitteet täyttyvät: taidot, aikataulu
matka-aikoineen, päivän enimmäistyöaika, lemmikit, asiakkaan toiveet ja avaimet.

## Työnkulku

- **Perustyönkulku:** jakamattomalle käynnille (uusi tilaus) haetaan siivooja ehdotuksista, ja asiakkaalle
  tehdään vahvistusviestin luonnos.
- **Poikkeustilanne:** siivooja kirjataan poissaolevaksi, ja hänen käyntinsä siirtyvät listalle
  "Vaativat toimenpiteitä". Jokaiselle käynnille näytetään perustellut ehdotukset.
- **Erityistilanteet:** jos sopivaa sijaista ei ole, käynti siirretään tai asiakkaalle soitetaan.
  Jos avain on poissa olevalla siivoojalla, järjestelmä varoittaa. Palvelin tarkistaa valinnan
  uudelleen ennen tallennusta, eikä lomakkeen uudelleenlähetys tallenna samaa päätöstä kahdesti.

## Tärkeimmät valinnat

- **Järjestelmä ehdottaa, työnjohtaja päättää.** Jokainen ehdotus on perusteltu, ja myös poissuljetut
  siivoojat näytetään syineen ("Miksi ei muita?"). Jokainen päätös tallentuu päätöslokiin.
- **Kaksi sääntötyyppiä.** Ehdottomat säännöt sulkevat siivoojan pois (poissaolo, taito, lemmikit,
  asiakkaan esto, aikataulu matka-aikoineen, päivän enimmäistyöaika). Pisteytys järjestää loput:
  tuttu koti, vakiosiivooja, matka-aika, asiakkaan kieli ja tasainen kuormitus.
- **Tietosuoja.** Poissaolon syytä ei kysytä eikä tallenneta, ja asiakkaan viestiluonnos ei mainitse sitä.
- **Tekniikka.** Python, Flask ja SQLite. Säännöt ovat omassa moduulissaan (`matching.py`) ilman tietokanta-
  tai web-riippuvuuksia, joten ne voi testata erikseen. SQLite valittiin, koska demo ei tarvitse erillistä
  tietokantapalvelinta. Sama tietomalli siirtyy MySQL- tai MariaDB-kantaan pienin muutoksin (esim. TEXT-avaimet
  VARCHAR-tyypiksi ja päivämäärät DATE- ja TIME-tyypeiksi).
- **Demopäivä** lasketaan aina kuluvasta päivästä (viikonloppuna seuraava maanantai), joten demossa on
  aina käyntejä.
  Tietomalli, toimintakaavio ja käyttöönottokaavio: [docs/diagrams-images](docs/diagrams-images/) tai [docs/kaaviot.md](docs/kaaviot.md).

## Testaus

22 automaattista testiä (pytest): säännöt demon skenaariota vasten, rajatapaukset (matka-aika, päällekkäisyys
ja työajan raja), viestiluonnokset, tietosuoja (poissaolotaulussa ei ole syykenttää), web-työnkulku päästä
päähän sekä se, ettei sama päätös tallennu kahdesti. GitHub Actions ajaa testit jokaisen muutoksen
yhteydessä. Lisäksi testasin käyttöliittymän selaimessa tietokoneella ja puhelimella.

## Käynnistys

Vaatii Python 3.10:n tai uudemman.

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

Demon päivitys PythonAnywhereen (Bash-konsolissa): `bash deploy_pythonanywhere.sh`. Skripti hakee
uusimman koodin GitHubista ja käynnistää sovelluksen uudelleen.

## Rajaukset ja keskeneräiset asiat

- Ei kirjautumista eikä käyttäjärooleja.
- Lomakkeissa ei ole CSRF-suojausta, koska demossa ei ole kirjautumista. Tuotannossa se lisättäisiin
  (esim. Flask-WTF).
- Viestejä ei lähetetä, demo tekee vain luonnoksen. Luonnokset ovat suomeksi.
- Matka-ajat ovat aluetasoisia ja kuvitteellisia. Tuotannossa ne tulisivat reitityspalvelusta.
- Siivoojien ja asiakkaiden tietojen muokkausnäkymät puuttuvat.
- Pisteytyksen painot ovat oletuksia, jotka pitäisi säätää yhdessä työnjohdon kanssa.
- Päivän enimmäistyöaika lasketaan käyntien kestoista. Matka-aikaa ei lasketa siihen.
- Demo on yhteinen kaikille käyttäjille. "Palauta demo alkutilaan" palauttaa lähtötilan.

## Jatkokehitys

Poissaoloilmoitus voisi tulla tekstiviestinä tai puheena samaan rajapintaan, jos työpaikan käytäntö sen sallii. Ihminen vahvistaisi aina koneen tulkinnan. **Jos työnantaja edellyttää, että työntekijä ilmoittaa poissaolosta itse soittamalla**, työnjohtaja kirjaa poissaolon kuten demossa. Puhetta en ottanut mukaan, koska omassa kurssiarvioinnissani (Whisper, viisi omaa nauhoitetta) suomen sanavirheprosentti oli malleilla 25–63 %. Se ei vielä riitä nimien ja aikojen tunnistamiseen.

Samoja sääntöjä voisi käyttää myös uusiin tilauksiin: kun asiakas varaa itse ajan, järjestelmä tarjoaisi käynnin ensin siivoojille, joiden päivään se sopii ja joiden edellinen käynti on lähellä (demo laskee nämä jo). Jos kukaan ei hyväksy tietyssä ajassa, tilaus siirtyy työnjohtajalle. Toteutus pitäisi sovittaa työsopimuksiin ja yrityksen nykyiseen tapaan jakaa työt.

## Tekoälyn käyttö

Käytin tekoälytyökalua ohjelmoinnin tukena, ja se kirjoitti suuren osan koodista ja testeistä ohjeideni pohjalta. Itse rajasin ongelman, määrittelin työnkulun, suunnittelin tietomallin ja säännöt (ehdottomat säännöt ja pisteytys) sekä tein tekniset valinnat. Arvioin ja testasin tuotetun ratkaisun: kävin koodin läpi, kokeilin työnkulut selaimessa sekä tunnistin puutteita ja ohjasin niiden korjaamisen. Automaattiset testit tarkistavat säännöt jokaisen muutoksen yhteydessä.
