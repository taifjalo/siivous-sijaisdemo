Demo: https://taifjalo.pythonanywhere.com (ei tunnuksia)
Koodi: https://github.com/taifjalo/siivous-sijaisdemo

Ongelma: aamulla siivooja ilmoittaa olevansa poissa, ja työnjohtajan pitää jakaa hänen käyntinsä nopeasti. Demo ehdottaa jokaiselle käynnille sopivat sijaiset perusteluineen ja näyttää, miksi muut eivät käy. Työnjohtaja valitsee sijaisen suoraan tai lähettää tarjouksen: paras ehdotus saa sen ensin, sitten kaksi seuraavaa, ja ensimmäinen hyväksyjä saa käynnin. Siivooja päättää itse lisäkäynnistä, ja kaikki tallentuu lokiin. Jos sijaista ei ole, käynti siirretään tai asiakkaalle soitetaan. Aikajana näyttää siivoojien päivän ja työajan siirtymineen, ja raportti kokoaa lokista, mitä käynneille päätettiin, kauanko poissaolon hoitaminen kesti ja miten lisätyö jakautui (myös CSV-vienti).

Kokeile: kirjaa Sara K. poissaolevaksi. Näet perustellut ehdotukset, avainvaroituksen ja tarjouksen siivoojille (vastaa siivoojan näkymässä), tilanteen ilman sopivaa sijaista, uuden tilauksen vahvistuksen ja lopuksi raportin. Jokainen kävijä saa oman demokopion.

Valinnat: ehdottomat säännöt (taito, aikataulu matka-aikoineen, työaika siirtymineen, lemmikit, asiakkaan toive) ja pisteytys (tuttu koti, matka-aika, kieli). Kahden työnjohtajan valinta tai kahden siivoojan hyväksyntä samaan aikaan ei tallennu kahdesti. Poissaolon syytä ei tallenneta. Python, Flask ja SQLite.

Testaus: 65 automaattista testiä (kattavuus 97 % sovelluskoodista) GitHub Actionsissa sekä käsin selaimessa.

Keskeneräistä: ei kirjautumista, matka-ajat ovat aluetasoisia ja pisteytyksen painot oletuksia. Tarkemmin README:ssä.

Tekoäly: käytin tekoälytyökalua ohjelmoinnin tukena. Rajasin ongelman, suunnittelin tietomallin ja säännöt sekä arvioin ja testasin ratkaisun (README: Tekoälyn käyttö).
