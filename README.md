# Lunch Lidingö

En sida med dagens lunch på restaurangerna på Lidingö: https://lunch.richardstening.com

Varje morgon kl 08:47,
och på vardagar även kl 10:23 och 12:23, hämtar GitHub Actions menyerna, och GitHub Pages visar sidan från mappen
`docs/`. Körningarna startas av tjänsten cron-job.org, eftersom GitHubs eget schema
visade sig starta flera timmar för sent. GitHubs schema används inte alls.

## Så funkar det

1. `python -m scraper` läser `restaurants.yaml`, hämtar varje restaurangs meny
   och skriver `data/menus.json`. Om en restaurang inte går att läsa ligger
   dess senaste meny kvar.
2. `python -m scraper.build` gör om JSON-filen till `docs/index.html`. Rätter
   som restaurangen inte märkt själv får en tagg (kött, fisk, veg eller soppa)
   gissad från orden i rätten, till exempel "kolja" eller "kyckling". Ordlistan
   ligger i `scraper/tags.py`. Är inget ord känt får rätten ingen tagg.
3. Actions committar och pushar filerna om de ändrats. Svarar GitHub med ett
   tillfälligt fel försöker jobbet igen, högst tre gånger.
4. `tools/halsokoll.py` öppnar ett ärende i repot om en restaurang har
   misslyckats i ungefär två dagar, och stänger det när den fungerar igen.
   GitHub mejlar ägaren när ett ärende öppnas. Misslyckas alla restauranger
   samtidigt stoppas jobbet, och då mejlar GitHub om den misslyckade körningen.

Notiserna på sidan betyder:

- "Veckans meny är inte upplagd än.": restaurangen har inte lagt upp den här
  veckans meny. Sidan visar aldrig en gammal veckas rätter som den här veckans.
- "Veckans meny saknas.": restaurangen har redan bytt till nästa vecka, men vi
  hann inte spara den här veckans meny.
- "Ingen meny är upplagd för den här dagen än.": veckans meny finns, men inte för just den dagen.
- "Kunde inte hämta menyn, se restaurangens sida.": hämtningen har inte
  fungerat på mer än 7 dagar, eller aldrig. Orden "se restaurangens sida" är
  en länk till restaurangens egen sida.
- "Senast hämtad 23 september.": senaste hämtningen misslyckades, men menyn
  från det datumet visas.

## Köra lokalt

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m scraper
.venv/bin/python -m scraper.build
open docs/index.html
```

## Lägga till en restaurang

Lägg till en rad i `restaurants.yaml` och en läsare i `scraper/readers/`
med funktionen `read(get, url, today)`. Spara en kopia av källan i
`tests/fixtures/` och skriv ett test.

## Engångsinställningar i GitHub

1. Settings → Pages → Build and deployment → Source: "Deploy from a branch",
   Branch: `main`, mapp `/docs`.
2. Settings → Actions → General → Workflow permissions: "Read and write permissions".
3. Actions → "Hämta menyer" → "Run workflow" för att köra första gången.

Repot måste vara publikt för att GitHub Pages ska fungera på ett gratiskonto.
Privata repon kräver GitHub Pro, Team eller Enterprise för Pages.

## Egen adress

Sidan ligger på https://lunch.richardstening.com. Hos GoDaddy (DNS för
richardstening.com) finns en CNAME-post `lunch` som pekar på
`rstening.github.io`, och filen `docs/CNAME` talar om adressen för GitHub
Pages. Domänen är verifierad i GitHub-kontots Pages-inställningar med en
TXT-post `_github-pages-challenge-rstening`. Sidan ber sökmotorer att inte
indexera den.
