# Lunch Lidingö – designdokument

Datum: 2026-09-25
Status: godkänd i brainstorming, väntar på granskning av spec

## Syfte

En enda webbsida som visar dagens lunch hos alla kända lunchrestauranger på Lidingö, så att man slipper besöka sju olika hemsidor. Primär användare: en pensionär som kollar på förmiddagen för att bestämma var han ska äta idag. Sekundärt: planera veckan.

## Restauranger i första versionen

| Namn | Källa | Format |
|---|---|---|
| Firren | https://firren.org/bistro/ | HTML, ett kort per veckodag med datum och en rätt, gemensamt pris i raden "Dagens lunch: 160 kr" |
| Ronneberga | https://ronneberga.se/restaurang/lunchmeny/ | HTML, rubriker måndag–fredag, svenska och engelska rader blandade, veckonummer i text ("v. 40") |
| Lidingö Golfrestaurang | https://www.lidingogolfrestaurang.com/ | HTML, rubriker Måndag–Fredag, kategorier Dagens/Buffé/Vegetarisk/Veckans lätta, "Vecka NN" i text |
| Pocket (Nordrest) | https://www.nordrest.se/restaurang/pocket-lidingo/ | HTML, rubriker Måndag–Fredag, tre rätter per dag med allergener |
| Lidingö Saluhall | https://www.lidingosaluhall.com/ | HTML, sektion `#lunchmeny-section` på startsidan, "Lunchmeny vecka NN", MÅNDAG–FREDAG i versaler, "VECKANS VEGETARISKA" |
| Bibliothek | https://bibliothek.nu/menyer | Länkar till PDF `Lunch-vNN-YYYY.pdf` eller `Lunch-vNN.pdf`, textbaserad PDF, samma meny hela veckan (kött, fisk, veg, soppa), flera veckor kan finnas |
| Brasserie Jernet | https://brasseriejernet.se/ | JavaScript-app; menyn hämtas från deras öppna Supabase-API, tabell `lunch_menu`, fem rader (day_of_week 1–5) med kött/fisk/veg och pris. API-adress och publik nyckel läses ur sidans JS-bundle vid körning, inte hårdkodas, eftersom bundle-namnet ändras vid deras deploy |

Lidingö Golfrestaurang är borttagen från sidan sedan 2026-09-26: deras sida ligger bakom Cloudflare och blockerar GitHubs servrar (403). Läsaren och testerna finns kvar, och en utkommenterad post i `restaurants.yaml` visar hur den läggs tillbaka.

Ankarlänkar i de ursprungliga adresserna (`#lunch`, `#meny`) ignoreras; hela sidan hämtas.

## Arkitektur

Statisk sida byggd av Python, publicerad via GitHub Pages från repot `rstening/lunch-lidingo` (privat konto, aldrig jobbkontot). Ett GitHub Actions-jobb kör varje morgon kl 08:47 svensk tid, och på vardagar även kl 10:23 och 12:23, eftersom Brasserie Jernet lägger in dagens rätt samma förmiddag, mellan ungefär 08:40 och 12:10. Jobbet startas utifrån av tjänsten cron-job.org (gratis, ägarens konto). Två jobb där, "Lunch morgon" och "Lunch vardagar", gör ett POST-anrop till GitHubs `workflow_dispatch` med en finkornig personlig nyckel som bara får starta jobb i det här repot (Actions: read and write, utan utgångsdatum). cron-job.org sköter sommar- och vintertid själv och mejlar ägaren om anropen börjar misslyckas. Bakgrund: i september 2026 startade GitHubs eget schema körningarna fem till åtta timmar för sent, oavsett klockslag, medan en manuell start går igång inom sekunder. GitHubs schema låg först kvar i workflowfilen som reserv, men togs bort den 5 oktober 2026: den kvällen gick alla sex reservraderna igång mellan kl 17 och 21:30 i stället för på förmiddagen, och en av körningarna misslyckades för att GitHub inte hittade någon ledig server, vilket gav ett felmejl. En reserv som kommer många timmar för sent hjälper inte den som kollar på morgonen, så nu finns bara `workflow_dispatch`. Slutar cron-job.org fungera körs alltså ingenting, men cron-job.org mejlar ägaren när anropen misslyckas. Varje körning committar om något ändrats, och sidan innehåller alltid en "Uppdaterad …"-tidsstämpel, så filerna skiljer sig mellan körningarna även när ingen meny ändrats. Flera commits per dag är därför avsiktligt, inte ett fel.

Flöde per körning:

1. **Scrape.** `python -m scraper` läser `restaurants.yaml` och kör varje restaurangs läsare. Varje läsare returnerar samma datastruktur (se nedan).
2. **Spara.** Resultatet slås ihop med föregående `data/menus.json`. Veckor slås ihop per läsare nycklat på (år, vecka): ny data skriver över gammal för samma vecka, veckor äldre än förra veckan tas bort. Misslyckade läsare behåller föregående post och får `last_success` oförändrad samt `error` satt.
3. **Bygg.** `python -m scraper.build` läser `data/menus.json` och skriver `docs/index.html`.
4. **Publicera.** Actions committar `data/menus.json` och `docs/index.html` och pushar. GitHub Pages serverar `docs/`. Misslyckas pushen hämtar jobbet main igen och gör ett nytt försök efter 20 och sedan 40 sekunder, högst tre försök totalt. Bakgrund: den 4 november 2026 svarade GitHub med "Internal Server Error" på en push, och körningen misslyckades fast menyerna var hämtade.

Om alla läsare misslyckas avbryts jobbet innan bygg och commit, så gårdagens sida ligger kvar.

### Mappstruktur

```
lunch-lidingo/
  restaurants.yaml              Lista: id, namn, adress, url, läsare
  scraper/
    __main__.py                 Kör alla läsare, slår ihop, skriver JSON
    build.py                    JSON -> docs/index.html
    model.py                    Datastruktur (Restaurant, WeekMenu, Dish)
    fetch.py                    Gemensam HTTP-hämtning med timeout och user-agent
    weeks.py                    Veckonummer, "idag", helg -> måndag
    readers/
      firren.py, ronneberga.py, golf.py, pocket.py, saluhallen.py, bibliothek.py, jernet.py
  data/menus.json
  docs/index.html
  docs/superpowers/specs/       Designdokument
  tests/
    fixtures/                   Sparade kopior av varje källa
    test_<läsare>.py            Ett test per läsare
    test_build.py, test_merge.py
  .github/workflows/daily.yml   Hämta, bygg, committa (startas av cron-job.org)
  .github/workflows/test.yml    Tester vid push
  requirements.txt
```

## Datastruktur

`data/menus.json`:

```json
{
  "generated_at": "2026-09-25T07:02:11Z",
  "restaurants": [
    {
      "id": "firren",
      "name": "Firren",
      "url": "https://firren.org/bistro/",
      "address": "…",
      "last_success": "2026-09-25T07:02:05Z",
      "error": null,
      "weeks": [
        {
          "year": 2026,
          "week": 40,
          "week_known": true,
          "days": {
            "1": [{"name": "Scampi Indiana med grönsaksris", "price": null, "tags": []}],
            "2": [...],
            "5": [...]
          },
          "notes": "I lunchen ingår salladsbuffé, kaffe …"
        }
      ]
    }
  ]
}
```

- `days` nycklas på ISO-veckodag 1–5 som sträng. Dag som saknas i källan utelämnas.
- `tags` är en lista av strängar ur mängden `veg`, `fisk`, `kött`, `soppa`, `buffé`, `lätt`. Tom lista om källan inte anger.
- `week_known` är false när källan inte anger vecka (Jernet). Då sätts `week` till innevarande vecka vid hämtning.
- `weeks` kan innehålla flera veckor (Bibliothek). Bygget visar innevarande vecka; om den saknas visas den senast tillgängliga med veckonotis.
- `error` är en kort sträng vid senaste misslyckande, annars null.

## Läsare

Gemensamma regler:

- Timeout 20 sekunder per hämtning, tydlig user-agent med länk till repot.
- En läsare som hittar noll rätter totalt kastar fel. Tom meny räknas som fel, aldrig som lyckat resultat.
- Läsare får bara `bytes`/`str` in (HTML, PDF, JSON) och ett datum; nätverk sköts av `fetch.py`. Det gör dem testbara mot fixtures.
- Veckonummer parsas där det finns: Ronneberga (`v. 40`), Golfrestaurangen (`Vecka 39`), Saluhallen (`vecka 40`), Bibliothek (filnamn `Lunch-v40-2026.pdf`; saknas året, som i `Lunch-v50.pdf`, väljs det år som ligger närmast i dag). Firren har datum per dag (`2026-12-14`), veckan räknas från dem, och i andra hand från rubriken `Vecka 51 · 2026`. Pocket saknar veckoangivelse och antas vara innevarande vecka. Jernet: varje rad hör till den vecka då raden senast ändrades (fältet `updated_at`, svensk tid), eftersom Jernet fyller i varje dags rad samma dag.

Särskilt per läsare:

- **Ronneberga:** engelska rader (efter `monday`, `Tuesday` osv.) hoppas över. Rätter separeras på radbrytningar inom dagens block.
- **Golfrestaurangen:** rader med prefix `Buffé:`, `Vegetarisk:`, `Veckans lätta:` får motsvarande tagg; första raden utan prefix är dagens rätt. Allergenmarkeringar `(L)(G)(Ä)` behålls i texten.
- **Pocket:** allergenraden (`Gluten • Laktos • Ägg`) läggs till rättens text på en egen rad. `Veckans fisk` ger tagg `fisk`.
- **Saluhallen:** bara texten mellan `#lunchmeny-section` och nästa sektion används. `VECKANS VEGETARISKA` läggs på alla fem dagar med tagg `veg`. Sallader och priser under det ignoreras i första versionen.
- **Bibliothek:** alla PDF-länkar som matchar `Lunch-v(\d+)` med eller utan `-(\d{4})` hämtas. Texten delas i kött/fisk/veg/soppa. Pris tas från `(\d+)kr` vid rätten. Står i stället ett pris på en egen rad (`185:-`) gäller det alla fyra rätterna. Samma fyra rätter sätts på alla fem dagar. Rätter med rubriken "affärslunch", "alltid på" och nedåt ignoreras.
- **Jernet:** JS-bundle-adressen läses ur startsidans HTML, Supabase-URL och anon-nyckel ur bundlen med regex, sedan `GET /rest/v1/lunch_menu?select=*&order=day_of_week.asc`. Fält `meat_name`, `fish_name`, `vegetarian_name` med pris blir tre rätter per dag. Fungerar endast så länge deras nyckel är publik i bundlen, vilket är hur deras egen sida fungerar.

## Felhantering och veckokontroll

- Fel i en läsare loggas som varning med restaurang-id och orsak; övriga fortsätter.
- Post med `error` och `last_success` äldre än 7 dagar visas som "Kunde inte hämta menyn, se restaurangens sida." Orden "se restaurangens sida" är en understruken länk till restaurangens egen sida (`url` i `restaurants.yaml`). Länken har samma färg som resten av notisen (`--text-2`), och det är bara understrykningen som visar att den går att trycka på. Nyare visas med notisen "Senast hämtad 24 september."
- Veckokontroll: den exakta innevarande veckan visas utan notis. Finns bara äldre veckor visas ingen meny utan notisen "Veckans meny är inte upplagd än." Finns bara senare veckor visas ingen meny utan notisen "Veckans meny saknas." En gammal eller framtida veckas rätter visas alltså aldrig som den här veckans. Alla notiser är hela meningar med punkt. Lunchtiden och sidfotens rader är etiketter utan punkt.
- Actions-jobbet failar (och GitHub mejlar) bara när alla läsare misslyckas eller bygget kraschar.
- Hälsokoll: sist i jobbet öppnar `tools/halsokoll.py` ett GitHub-ärende för en restaurang som har misslyckats i minst 40 timmar, och stänger det när restaurangen fungerar igen. GitHub mejlar ägaren om nya ärenden. Steget får misslyckas utan att stoppa publiceringen.

## Sidan

En sida, `docs/index.html`, i HTML och CSS utan externa resurser. Ett litet inbäddat skript lägger till dragning i dagväljaren; utan skriptet fungerar sidan fullt ut med tryck.

- Rubrik "Dagens lunch på Lidingö", datum och veckodag, rad "Uppdaterad 25 sep 09:02".
- Flikar Mån–Fre byggs av dolda radioknappar (en `<input type="radio">` per dag) och `<label>`-element; CSS `:checked ~` visar sektionen för vald dag, utan JavaScript. Med skriptet kan man dessutom dra glasbrickan med finger eller mus; den snäpper till närmaste dag vid släpp, och en snabb svepning byter en dag i svepets riktning. Radioknappen för dagens dag är förvald (`checked`) vid sidbygget. På lördag och söndag är måndag förvald.
- Dagväljaren visar bara veckodagarna (Mån–Fre) på en rad. Ovalda dagar har sekundär textfärg, vald dag full textfärg och fet stil. Sidhuvudet visar datum och vecka för den valda dagen, till exempel "Tisdag 22 september.", och byts med CSS när man väljer en annan dag. Veckan står på en egen rad under, "Vecka 39.", och ändras inte när man byter dag. Dagens veckodag har en liten grön prick (#24cc5c, sidans enda accentfärg). På helger, när sidan visar nästa vecka, finns ingen prick.
- Per dag: en ruta per restaurang i fast ordning enligt `restaurants.yaml`. När sidan byggs tas allergenmärkning bort från rätterna. Rätter utan tagg från restaurangen får en gissad tagg från orden i rätten (`scraper/tags.py`): innehåller rätten "soppa" blir den soppa, ett ord som börjar på "veg" ger veg, annars avgör den huvudråvara som nämns först (till exempel "kolja", "kyckling", "tofu"), eftersom menyer skriver huvudråvaran först. "Långafilé med bacon" blir alltså fisk och "Havets wallenbergare" fisk. Är inget ord känt sätts ingen tagg, eftersom en felaktig tagg är värre än en saknad. Restaurangens egna etiketter ersätts aldrig, och datafilen ändras inte. Infotexten kortas till meningen om vad som ingår i lunchen, följd av läsarens egna extrarader (till exempel pensionärspris hos Pocket och pris per tid hos Saluhallen); datafilen behåller restaurangernas originaltext. Saluhallen har ett pris för alla rätter som beror på tiden. Vid rätterna visas det pris som gäller längst tid under dagen (i dag 160 kr för 11:00-14:00), och alla tider och priser står i infotexten. Firren har ett pris för alla dagens rätter ("Dagens lunch: 160 kr"), och det sätts på varje rätt. Rönneberga publicerar inget lunchpris. Lunchtider skrivs alltid som `HH:MM-HH:MM` i `restaurants.yaml`, till exempel `10:00-14:00`. Varje restaurang är en grupp utan ram: namn (länk till källan) och lunchtid på samma rad, sedan rätterna. Rättens text börjar alltid vid vänsterkanten; taggen står till höger, direkt före priset. Rätten går aldrig in under lunchtiden: rubriken (namn och lunchtid) och rätterna (text, tagg och pris) delar två kolumner med CSS subgrid, så den högra kolumnen blir så bred som det bredaste av lunchtid, tagg och pris, och rätten bryts till ny rad 8 px före den. Webbläsare utan subgrid får den tidigare raden, där rätten bara stannar före taggen. Grupperna skiljs åt med luft (48 px i mobil, 64 px på dator), inte med kort eller linjer. Bitext (lunchtid, tagg, pris, notiser) har den sekundära textfärgen.
- Restaurang utan rätter för dagen visas ändå, med "Ingen meny är upplagd för den här dagen än."
- All text i 16 px utom sidfoten och taggarna (14 px). Sidfoten har sekundär textfärg (#121212 med 59,5 % synlighet), utom copyright-raden som har färgen disabled (#121212 med 18,5 % synlighet); taggarna är runda kapslar med linjefärgen som fyllning och sekundär textfärg, hierarki med vikt och luft, hög kontrast, en smal spalt (max 640 px) på alla skärmar. Allt på svenska. Ingen vidare design i första versionen.

## Testning

- `tests/fixtures/` innehåller en sparad kopia per källa från 2026-09-25 (HTML, PDF, JSON).
- Ett test per läsare: kör läsaren på fixturen, kontrollerar antal dagar, veckonummer där det finns, och minst en känd rätt per läsare (t.ex. Firren måndag "Coq au vin (tupp i vin) med syltlök, bacon och pilaffris").
- Test av sammanslagning: veckor slås ihop per (år, vecka) där ny data skriver över gammal och veckor äldre än förra veckan tas bort; misslyckad läsare behåller föregående post; tom meny ger fel.
- Test av bygg: given JSON ger HTML som innehåller alla restaurangnamn och rätt dag markerad.
- `test.yml` kör `pytest` vid varje push. `daily.yml` kör hela kedjan mot riktiga källor.
- Lokalt kommando `python -m scraper && python -m scraper.build` för att se resultatet innan push.

## Manuella steg för Richard

1. Logga in `gh` med kontot `rstening` på den här datorn (Claude ger kommandot när det är dags).
2. I repot på GitHub: Settings → Pages → Deploy from branch → `main` / `/docs`.
3. I repot: Settings → Actions → General → Workflow permissions → "Read and write", så jobbet får committa.

## Utanför första versionen

Egen domän, filter på typ av mat, karta, öppettider, fler restauranger, snyggare design, mejlnotis vid enskilda restaurangfel.
