Demo: https://taifjalo.pythonanywhere.com (ei tunnuksia)
Koodi: https://github.com/taifjalo/siivous-sijaisdemo

Ongelma: aamulla siivooja ilmoittaa olevansa poissa, ja työnjohtajan pitää jakaa hänen käyntinsä nopeasti. Demo ehdottaa jokaiselle käynnille sopivat sijaiset perusteluineen ja näyttää, miksi muut eivät käy. Työnjohtaja päättää, ja päätös tallentuu lokiin. Jos sijaista ei ole, käynti siirretään tai asiakkaalle soitetaan.

Valinnat: ehdottomat säännöt (taito, aikataulu matka-aikoineen, työaika, lemmikit, asiakkaan toive) ja pisteytys (tuttu koti, matka-aika, kieli). Poissaolon syytä ei tallenneta. Python, Flask ja SQLite.

Testaus: 22 automaattista testiä GitHub Actionsissa sekä käsin selaimessa.

Keskeneräistä: ei kirjautumista, matka-ajat ovat aluetasoisia ja pisteytyksen painot oletuksia. Tarkemmin README:ssä.
