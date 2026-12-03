# Siivousvuorojen sijaisjako – minidemo

**Demo:** https://taifjalo.pythonanywhere.com (ei tunnuksia; verkossa ainakin 29.12.2026 asti)
Kaikki tiedot ovat kuvitteellisia, eikä demolla ole yhteyttä oikeisiin järjestelmiin.

**Kokeile (2 min):** kirjaa **Sara K.** poissaolevaksi. Aikajanalla hänen käyntinsä muuttuvat punaisiksi, ja
neljä käyntiä tarvitsee toimenpiteitä (punaisen käynnin voi avata suoraan aikajanalta):
- **Mäkinen:** perustellut ehdotukset ja "Miksi ei muita?". Valitse sijainen, niin näet asiakasviestin luonnoksen.
- **Nieminen:** avainvaroitus. Lähetä tarjous: Jari H. saa sen ensin. Vastaa hänen näkymässään "Ei käy", jolloin
  tarjous menee Mikolle ja Nooralle. Hyväksy Nooran näkymässä, niin käynti on hänen.
- **Lindholm:** sopivaa sijaista ei ole (ikkunanpesutaito ja kissa rajaavat kaikki pois), joten käynti siirretään tai asiakkaalle soitetaan.
- **Salo:** uusi tilaus ilman siivoojaa, ja asiakkaalle tehdään vahvistusviesti.
- **Raportti:** näet, mitä käynneille päätettiin, kauanko poissaolon hoitaminen kesti ja kenelle lisätyötä
  tarjottiin. Päätökset saa myös CSV-tiedostona.

Jokainen kävijä saa oman kopion demosta, joten kokeilu ei näy muille.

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
- **Tarjous siivoojalle:** työnjohtaja valitsee sijaisen suoraan (esim. puhelimessa sovittuaan) tai lähettää
  tarjouksen. Paras ehdotus saa tarjouksen ensin, sitten kaksi seuraavaa, ja ensimmäinen hyväksyjä saa käynnin.
  Jos kukaan ei ota käyntiä, se palaa työnjohtajalle.
- **Seuranta:** aikajana näyttää jokaisen siivoojan päivän klo 8–18 ja työajan siirtymineen suhteessa
  päivän enimmäistyöaikaan. Raportti kokoaa päätöslokista ja tarjouksista, mitä käynneille päätettiin,
  kauanko poissaolevan käyntien hoitaminen kesti kirjauksesta ja miten lisätyö jakautui. Päätökset voi
  ladata CSV-tiedostona esimerkiksi palkanlaskentaan tai Exceliin.
- **Erityistilanteet:** jos sopivaa sijaista ei ole, käynti siirretään tai asiakkaalle soitetaan.
  Jos avain on poissa olevalla siivoojalla tai valittu sijainen ei ole avaimen haltija, järjestelmä
  varoittaa. Palvelin tarkistaa valinnan uudelleen ennen tallennusta, eikä lomakkeen uudelleenlähetys
  tai kahden työnjohtajan samanaikainen valinta tallenna kahta päätöstä.

![Aikajana Saran poissaolon jälkeen: punaiset käynnit vaativat toimenpiteitä](docs/kuvakaappaus-aikajana.png)

## Tärkeimmät valinnat

- **Järjestelmä ehdottaa, työnjohtaja päättää.** Jokainen ehdotus on perusteltu, ja myös poissuljetut
  siivoojat näytetään syineen ("Miksi ei muita?"). Jokainen päätös tallentuu päätöslokiin.
- **Kaksi sääntötyyppiä.** Ehdottomat säännöt sulkevat siivoojan pois (poissaolo, taito, lemmikit,
  asiakkaan esto, aikataulu matka-aikoineen, päivän enimmäistyöaika siirtymineen). Pisteytys järjestää loput:
  tuttu koti, vakiosiivooja, matka-aika, asiakkaan kieli ja tasainen kuormitus.
- **Siivooja päättää itse lisäkäynnistä.** Lisätyö vaatii työntekijän suostumuksen (ellei siitä ole sovittu
  työsopimuksessa), ja osa-aikaisille on tarjottava lisätyötä ensisijaisesti (työsopimuslaki 2:5). Siksi käynti
  tarjotaan kierroksittain: ensin parhaalle ehdotukselle (usein tuttu siivooja), sitten kahdelle seuraavalle.
  Kaikille ei lähetetä kerralla, koska silloin nopein eikä sopivin saisi käynnin, ja moni saisi turhia
  ilmoituksia. Tarjouksessa näkyvät vain alue, aika, palvelu ja lemmikit; asiakkaan nimi ja kulkutiedot vasta
  hyväksynnän jälkeen. Kieltäytymisen syytä ei kysytä. Hyväksyessä säännöt tarkistetaan uudelleen, ja vain
  ensimmäinen hyväksyntä tallentuu. Raportti näyttää, kenelle lisätyötä on tarjottu ja kuka sen otti.
- **Siirtymät ovat työaikaa.** Päivän enimmäistyöaikaan lasketaan käyntien kestot ja siirtymät asiakkaalta
  toiselle, koska työpäivän aikainen siirtyminen työkohteesta toiseen on osa työtä (työaikalaki 872/2019).
  Matkaa kotoa ensimmäiselle käynnille ei lasketa. Työehtosopimus voi tarkentaa tätä.
- **Kaksi työnjohtajaa yhtä aikaa.** Tarkistus ja tallennus tehdään samassa UPDATE-lauseessa: tallennus
  onnistuu vain, jos käynti on yhä samassa tilassa kuin sivua avattaessa. Muuten työnjohtaja saa ilmoituksen
  "Käynti on jo käsitelty", eikä lokiin tule kahta päätöstä. Sama koskee kahta siivoojaa, jotka hyväksyvät
  tarjouksen yhtä aikaa.
- **Raportti syntyy lokista.** Työnjohtajan ei tarvitse koota raporttia käsin: luvut lasketaan tallennetuista
  päätöksistä ja tarjouksista. Hoitoaika mitataan jokaiselle poissaololle erikseen: kirjauksesta siihen, kun
  sen siivoojan viimeinen käynti on hoidettu. Jos samana päivänä on useampi poissaolo, raportti näyttää jokaisen
  ajan ja ylimpänä pisimmän. CSV:ssä sarakkeet erotetaan puolipisteellä ja tiedosto alkaa BOM-merkillä, jotta
  suomalaisen Excelin sarakkeet ja ääkköset toimivat. Kaavana suoritettavat solut muutetaan tekstiksi OWASP:n
  listan mukaan (alku =, +, -, @, sarkain, rivinvaihto tai näiden leveät muodot).
- **Tietosuoja.** Poissaolon syytä ei kysytä eikä tallenneta, ja asiakkaan viestiluonnos ei mainitse sitä.
- **Tekniikka.** Python, Flask ja SQLite. Säännöt ovat omassa moduulissaan (`matching.py`) ilman tietokanta-
  tai web-riippuvuuksia, joten ne voi testata erikseen. Tarjouskierrokset ovat moduulissa `offering.py`, aikajana moduulissa `timeline.py` ja raportti moduulissa
  `reporting.py`; myöskään niissä ei ole web-koodia.
  SQLite valittiin, koska demo ei tarvitse erillistä tietokantapalvelinta. Sama tietomalli siirtyy MySQL- tai MariaDB-kantaan pienin muutoksin (esim. TEXT-avaimet
  VARCHAR-tyypiksi ja päivämäärät DATE- ja TIME-tyypeiksi).
- **Oma demokopio jokaiselle kävijälle.** Demo on julkinen, ja sitä voi käyttää moni yhtä aikaa. Ensimmäinen
  muutos luo kävijälle oman tietokantakopion, jonka tunniste on allekirjoitetussa evästeessä. Yhteinen demopäivä
  pysyy koskemattomana, "Palauta demo alkutilaan" palauttaa vain oman kopion, ja yli kaksi päivää vanhat kopiot
  poistetaan, kun uusi kopio luodaan.
- **Demopäivä** lasketaan aina kuluvasta päivästä (viikonloppuna seuraava maanantai), joten demossa on
  aina käyntejä.
  Tietomalli, toimintakaavio ja käyttöönottokaavio: [docs/diagrams-images](docs/diagrams-images/) tai [docs/kaaviot.md](docs/kaaviot.md).

## Testaus

67 automaattista testiä (pytest), jotka kattavat 97 % sovelluskoodista: säännöt demon skenaariota vasten,
rajatapaukset (matka-aika, päällekkäisyys, työajan raja siirtymineen, avaimen luovutus ja sijaisen oma
poissaolo), tarjouskierrokset (kieltäytyminen, vastausajan päättyminen, kaksi samanaikaista hyväksyntää ja
sääntöjen uusi tarkistus hyväksyessä), viestiluonnokset, tietosuoja (poissaolo- ja tarjoustauluissa ei ole
syykenttää), aikajana ja raportti (sijainnit, työaika siirtymineen, hoitoaika myös kahdelle poissaololle, lisätyön jakautuminen, CSV:n
muoto ja kaavasuojaus), web-työnkulut päästä päähän, se, ettei sama päätös tallennu kahdesti edes kahden työnjohtajan
valitessa yhtä aikaa, sekä kävijöiden omat kopiot (kävijät eivät näe toistensa muutoksia, eikä muokattu eväste
voi valita tiedostoa). GitHub Actions ajaa testit ja kattavuusraportin jokaisen muutoksen yhteydessä. Lisäksi
testasin käyttöliittymän selaimessa tietokoneella ja puhelimella.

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
pytest                           # kattavuus: pytest --cov
```

Tietokanta luodaan ja täytetään kuvitteellisilla tiedoilla automaattisesti, myös silloin kun tietokannan rakenne
on muuttunut. Kävijän oma kopio syntyy ensimmäisestä muutoksesta.

Demon päivitys PythonAnywhereen (Bash-konsolissa): `bash deploy_pythonanywhere.sh`. Skripti hakee
uusimman koodin GitHubista ja käynnistää sovelluksen uudelleen.

## Rajaukset ja keskeneräiset asiat

- Ei kirjautumista eikä käyttäjärooleja: siivoojan näkymän voi avata kuka tahansa demon käyttäjä. CSV-vienti
  sisältää asiakkaiden nimet, joten tuotannossa sen saisi vain kirjautunut työnjohtaja.
- Raportti ja aikajana näyttävät vain kuluvan demopäivän.
- Lomakkeissa ei ole CSRF-suojausta, koska demossa ei ole kirjautumista. Tuotannossa se lisättäisiin
  (esim. Flask-WTF).
- Viestejä ja ilmoituksia ei lähetetä, demo tekee vain luonnoksen. Luonnokset ovat suomeksi.
- Matka-ajat ovat aluetasoisia ja kuvitteellisia. Tuotannossa ne tulisivat reitityspalvelusta.
- Siivoojien ja asiakkaiden tietojen muokkausnäkymät puuttuvat.
- Pisteytyksen painot ovat oletuksia, jotka pitäisi säätää yhdessä työnjohdon kanssa.
- Tarjouksen vastausaika on demossa kiinteä 30 min, ja demossa on painike, joka päättää sen heti. Tuotannossa
  vastausaika riippuisi siitä, kuinka pian käynti alkaa. Kiireellisessä tilanteessa työnjohtaja soittaa ja valitsee
  suoraan.
- Demossa ei ole taustatyötä. Vastausajan päättyminen tarkistetaan palvelimen kellosta aina, kun sivu avataan tai
  tarjoukseen vastataan, joten myöhästynyttä hyväksyntää ei tallenneta. Seuraava kierros lähtee kuitenkin vasta,
  kun joku avaa sivun. Tuotannossa ajastettu taustatyö sulkisi vanhentuneet tarjoukset ja lähettäisi ilmoitukset,
  vaikka kukaan ei avaisi sovellusta.
- Oma demokopio tunnistetaan evästeestä. Jos selain estää evästeet, muutokset eivät säily.
- Poissaolo kirjataan päivän tarkkuudella. Jos siivooja sairastuu kesken päivän, myös aamun jo tehty käynti
  näkyy käsiteltävänä, koska demossa päivän käynnit eivät merkitse itseään tehdyiksi. Tuotannossa poissaololle
  tulisi alkamisaika, ja vain sen jälkeen alkavat käynnit vapautuisivat.

## Jatkokehitys

Poissaoloilmoitus voisi tulla tekstiviestinä tai puheena samaan rajapintaan, jos työpaikan käytäntö sen sallii. Ihminen vahvistaisi aina koneen tulkinnan. **Jos työnantaja edellyttää, että työntekijä ilmoittaa poissaolosta itse soittamalla**, työnjohtaja kirjaa poissaolon kuten demossa. Puhetta en ottanut mukaan, koska omassa kurssiarvioinnissani (Whisper, viisi omaa nauhoitetta) suomen sanavirheprosentti oli malleilla 25–63 %. Se ei vielä riitä nimien ja aikojen tunnistamiseen.

Tarjousmalli toimii demossa työnjohtajan käynnistämänä. Seuraava askel olisi käyttää sitä myös asiakkaan itse varaamiin uusiin tilauksiin: varaus käynnistäisi tarjoukset automaattisesti siivoojille, joiden päivään käynti sopii ja joiden edellinen käynti on lähellä. Toteutus pitäisi sovittaa työsopimuksiin ja yrityksen nykyiseen tapaan jakaa työt.

CSV-vienti on ensimmäinen askel tiedonsiirtoon. Tuotannossa samat päätökset siirtyisivät palkanlaskentaan tai
raportointiin rajapinnan kautta, eikä tiedostoa tarvitsisi siirtää käsin.

## Tekoälyn käyttö

Käytin tekoälytyökalua ohjelmoinnin tukena, ja se kirjoitti suuren osan koodista ja testeistä ohjeideni pohjalta. Itse rajasin ongelman, määrittelin työnkulun, suunnittelin tietomallin ja säännöt (ehdottomat säännöt ja pisteytys) sekä tein tekniset valinnat. Arvioin ja testasin tuotetun ratkaisun: kävin koodin läpi, kokeilin työnkulut selaimessa sekä tunnistin puutteita ja ohjasin niiden korjaamisen. Automaattiset testit tarkistavat säännöt jokaisen muutoksen yhteydessä.
