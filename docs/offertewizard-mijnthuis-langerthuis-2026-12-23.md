# Offertewizard: Mijn Thuis en Langer Thuis achter één startvraag (2026-12-23)

Pagina `/pages/zelf-samenstellen`. Bestanden: `sections/zelf-samenstellen-wizard.liquid`,
`assets/zv-offerte-wizard.js`, `templates/page.zelf-samenstellen.json` (layout `checklist`),
`wizardComponents` in `pricing/pricing.config.json`. Bronnen: Levi's "Beslisboom offertebuilder"
(10 dec 2026) en "Beslisboom Langer Thuis - Nami" (22 dec 2026).

Vervangt de wizard van 2026-12-11, die alleen een lead per e-mail verstuurde. Die versie stond uitsluitend
op preview-theme 190897357181 en is eerst ongewijzigd vastgelegd (commit 77e7bf2).

Live sinds 2026-12-23: de eerste versie (2b1e33d), de e-mailstap met twee opties op het uitkomstscherm (PR #195)
en telefoonveld, alleen Odoo en L3 uit het cart-attribuut (PR #196, e516914). Gegevens pas na de vragen en de
samenstelling van het scherm: `feature/offertewizard-fixes-2026-12-23`, nog niet op `main`.

## Schermen

1. **Startvraag** (Mijn Thuis / Langer Thuis), meteen bij binnenkomst.
2. **Vragen**, "Vraag x van N", Vorige / Volgende.
3. **Gegevens** ("Voor uw antwoorden"): e-mail en telefoon, verplicht, Vorige / Verder. Vooringevuld als ze al in
   `sessionStorage` staan. Eén keer per paginabezoek: na "Antwoorden wijzigen" gaat de laatste vraag direct naar de
   uitkomst. "Gegevens controleren" op de uitkomst opent dit scherm opnieuw.
4. **Uitkomst**: "Wij nemen contact met u op" / "Ook meteen kopen", of het contactblok.

**De bezoeker ziet de samenstelling niet** (Thijs, 2026-12-23). Daarom weg van het scherm: de productenlijst, en ook
de andere plekken waar hij alsnog te lezen was: de zin met de pakketnaam, de productnamen in de melding "niet online te
kopen" en het vooringevulde bericht op het contactformulier. `composition()` zet ze alleen in de
lead, het cart-attribuut en (via `details` in `zvOfferteLead`) onder het bericht van het contactformulier, bij het
versturen. De prijs bij "Ook meteen kopen" blijft staan; wat erin zit, ziet de klant pas op /cart. De instelling
"Inhoud basispakket" (`mt_base_contents`) had alleen die lijst en is weg.

## Wat wordt wanneer verstuurd

| Moment | Wat | Waarheen |
|---|---|---|
| Alle vragen en het gegevensscherm (e-mailadres en telefoonnummer) | niets | `sessionStorage` (`zvOfferteEmail`, `zvOfferteTelefoon`) |
| Afhaken vóór of op de uitkomst | niets | |
| "Wij nemen contact met u op" (primair) | e-mail, telefoon, alle vragen en antwoorden, samenstelling en interne notities, één lead | Odoo-webhook (`ZV_LEAD_ENDPOINT` via `ZVLeadWebhook`) |
| "Ook meteen kopen" → "Naar de winkelwagen" | alle vragen en antwoorden **behalve L3**, samenstelling, huren/kopen; geen e-mail of telefoon | cart-attribuut `__offerte_antwoorden`, komt mee op de order |
| Contactpad (groot project, sensor zonder alarm, niet bestelbaar) | niets bij het doorklikken; het contactformulier staat klaar met e-mail, telefoon, onderwerp en alle antwoorden | gaat weg, met de samenstelling en de reden eronder, als de klant dat formulier verstuurt, één lead |

- **Alleen Odoo.** De extra verzending naar Supabase `capture-lead` is weg uit de wizard, met de plaatshouders voor
  naam en telefoon. Het contactformulier zelf gebruikt `capture-lead` nog wel.
- **`lead_type` = `offertewizard-mijnthuis` of `offertewizard-langerthuis`** (tot dan `contact_page`), met
  `cta_location: offertewizard`. Of de Automation Rule in Odoo deze types kent is **niet geverifieerd**. De site ziet
  een fout niet (no-cors) en er is geen kopie in Supabase meer: kent Odoo ze niet, dan kan een lead ongemerkt
  verdwijnen.
- **Geen `name` in de lead**, de wizard vraagt geen naam. Zelfde als het Veilig Onderweg-formulier (`onderweg`).
- **Telefoon, lichte controle** (`phoneOk`): cijfers, spaties, een + vooraan en `- ( ) . /`, met 9 t/m 15 cijfers.
  Geen controle op land of bestaan. Het nummer gaat weg zoals het is ingetypt.
- **Toestemming:** het vaste vinkje (`zv-form-copy`, zie `docs/consent-checkboxes-2026-09-16.md`) staat bij de
  primaire knop, niet op het gegevensscherm. Er wordt nooit `consent: true` verstuurd zonder vinkje.
- De klant ziet alleen een foutmelding als er zeker niets weg kan (offline, geen webhook ingesteld). Een
  geweigerde verzending is niet te zien, zoals bij elk ander leadformulier. `log-webhook-failure` kent de bron
  `offertewizard` niet en slaat die fout dus ook niet op (zelfde gat als `contact_page` en de checklist).
- Dezelfde antwoorden kunnen na verzenden niet nog eens verstuurd worden; gewijzigde wel.
- Wie alleen koopt, stuurt geen lead. De antwoorden staan dan op de order.

### Privacy: wat de pixels zien (gemeten 2026-12-23)

Op de site draaien web pixels van Meta, Microsoft Clarity (sessie-opnames) en Google.

- **Zet e-mailadres of telefoonnummer nooit als tekst op de pagina.** Meta's pixel stuurt bij een klik de omliggende paginatekst
  mee. Een tussenversie op het testthema toonde het adres op de uitkomst en het stond in het verzoek naar Facebook
  (onderschept, nooit live geweest). In het invoerveld van
  het gegevensscherm gebeurt dat niet. Dat scherm staat ook buiten het `<form>`, want bij een form-submit krijgen pixels alle
  veldwaarden.
- **`__` maakt een cart-attribuut niet onzichtbaar voor pixels.** `__offerte_antwoorden` staat niet in `/cart.js` en
  is niet leesbaar in Liquid, maar Shopify zet het op elke pagina in de startgegevens voor de pixels (`init.data.cart`).
  In de meting stuurden Meta en Clarity het niet door. Google en de checkout zijn niet gemeten.
- **L3 staat daarom niet in het attribuut** ("onrustige nachten", "eten, drinken of naar het toilet":
  gezondheidsgegevens; besluit Thijs, 2026-12-23): `CART_OMIT = ['l3']` in `assets/zv-offerte-wizard.js`. De lead en
  het contactformulier houden de vraag wel. Het gekozen pakket (Zeker of Inzicht) staat gewoon op de order.
- Clarity neemt de vraagteksten op zoals op elke pagina; `data-clarity-mask` staat op het gegevensscherm.
- Het attribuut blijft aan de winkelwagen hangen, ook als de klant de wizardproducten verwijdert en iets anders
  bestelt. Een nieuwe wizardronde overschrijft het.

## Nog te bevestigen

| # | Aanname | Waar aan te passen | Wie |
|---|---|---|---|
| 1 | Basispakket alarmtak = Mijn Thuis Protect (MT-PRO / K005). Steun: Protects inhoud is precies Levi's basis (centrale, codebedienpaneel, rookmelder, fotobewegingsmelder, 2 sensoren) | sectie-instelling `mt_base_package`; telling in `BASE_CONTACTS` | Levi/Robi |
| 2 | "Hoeveel buitencamera's" = buitencamera wifi (HV04A / ADC-730) | sectie-instelling `buitencamera_default` | Levi/Robi |
| 3 | Centrale en codebedienpaneel: geen losse regel, zitten in het pakket | n.v.t. | Levi/Robi |
| 4 | Interne notities in cart-attribuut `_offerte_intern` | `INTERNAL_ATTR` | Robi |
| 5 | Of TM Odoo Integration de order-attributes `__offerte_antwoorden` en `_offerte_intern` naar de sale-order kopieert: **niet geverifieerd**, niets in deze repo wijst erop. Dat `__`-attributen op de order komen staat in Shopify's documentatie, maar is niet met een echte order getest | Odoo, één testorder | Robi |
| 6 | Of Odoo een lead met `lead_type` `offertewizard-mijnthuis` / `offertewizard-langerthuis` en zonder naam goed aanmaakt (no-cors: de site ziet een fout niet) | Odoo, één testlead per route, **vóór de merge** | Robi |

## Regels

**Route A, Mijn Thuis** (vraag 1: alarm / camera / beide)

| Antwoord | Komt erbij, bovenop het pakket |
|---|---|
| A2 deuren | magneetcontact x max(deuren - 2, 0) (2 zitten in Protect) |
| A3 ramen | magneetcontact x ramen |
| A4 bereikbaar op 1e etage (alleen bij 2+ woonlagen) | magneetcontact x aantal |
| 2 of 3 woonlagen | 1 PIR (overloop), uit Levi's tabel |
| A5 brandbeveiliging = ja | rookmelder x (woonlagen - 1) |
| C1 videodeurbel, C1b bedraad | Videodeurbel 750 |
| C1b opladen/batterij of weet niet | Videodeurbel 780 (accu) |
| C2 | buitencamera x aantal |
| Slotvraag | elk aangevinkt product x 1 |

A2b (balkondeur, alleen bij 1 deur) verandert het aantal niet: de tweede sensor uit het pakket gaat naar de
balkondeur of de meterkast. "6+" telt als 6, met een melding op de uitkomst. Dome en schijnwerper zijn aan de
slotvraag toegevoegd, omdat ze volgens de opdracht alleen daar bereikbaar zijn.

**Route B, Langer Thuis**: L3 nachten of eten/drinken/toilet = Zeker, anders Inzicht. L4: 2 of 3 woonlagen =
1 of 2 extra verdiepingen via de bestaande `Woning`-eigenschap en Woning-regel (N0008 x 3 per verdieping bij
huur, K009.N x 1 per verdieping bij koop). Notities: L1 = mijzelf "climax voorleggen", L2 = nee "geschiktheid
bespreken". Geen slotvraag: de losse producten zijn Climax/Alarm.com en horen niet bij NAMI.

**Naar contact in plaats van de winkelwagen**
1. Groot project: meer dan 4 videoproducten, of meer dan 10 magneetcontacten inclusief de 2 uit het pakket.
2. Een product is niet online te bestellen (bestaat niet, andere SKU, niet gepubliceerd of niet leverbaar). De
   melding zegt of de andere stand (huren/kopen) wel kan; welk product het is, staat alleen in de lead.
3. Een sensor zonder alarmsysteem (route camera met bijv. magneetcontact): werkt niet zonder centrale.

Bij 1 en 3 is dit het hele uitkomstscherm. Bij 2 verschijnt het in het koopgedeelte, en blijft "Wij nemen contact
met u op" gewoon beschikbaar.

Het contactformulier krijgt het e-mailadres, het telefoonnummer, alle vragen en antwoorden in het berichtveld, en
`Bron: Offertewizard`. Samenstelling en reden ziet de klant niet; ze komen bij het versturen onder het bericht. Nooit
de interne notities.

## Winkelwagen

- Eerst toevoegen, dan pas oude regels weghalen, met absolute aantallen: een mislukte poging kost de klant
  niets en opnieuw proberen stapelt niet. Een tweede wizardronde vervangt de eerste. Staat hetzelfde pakket er
  al via Oplossingen, dan blijven Ontzorgpakket en Woning behouden.
- Daarna CL003, Woning-regels, videodeurbel 750 en abonnementen volgens dezelfde regels als `zv-cart-guard`;
  op /cart hoeft de guard niets meer te herstellen.
- `/cart` en Overzicht herkennen gehuurde componenten aan de handle-lijst `zv_component_huur_handles`
  (groep Huren, telt in "Daarna", geen plus/min-knoppen). Zonder die lijst vielen ze onder "Eenmalige kosten".
- Glasbreukmelder heeft geen koop-product: in een gekochte samenstelling staat hij als "Alleen te huur".

## Bevindingen (Admin API en site, 2026-12-23)

- **CL002 (PIR), CL005 (rookmelder) en C00H01 (foto-PIR) zijn ACTIVE maar niet gepubliceerd, 0 voorraad, DENY.**
  Kopen met alarm in een woning met 2 of 3 lagen heeft altijd een PIR nodig en gaat dus nu altijd naar contact.
- **Losse huurproducten buiten H750 zitten niet in "Eerste 3 maanden"**: 3 maanden vooruit tegen vol tarief.
- **Interne notitie is niet volledig verborgen.** Niet op de pagina, wel in `/cart.js` en in de paginabron
  (Shopify's pixelscript zet alle cart-attributen daarin, ook die met `__`). Houd de tekst neutraal.
- **Gong/chime.** "Bestaande gong kan meestal hergebruikt worden" stond nergens op de site. Volgens
  `sections/camera-hardware.liquid` werkt de accudeurbel (780) niet op een bestaande bedrade gong en worden
  deurbellen altijd met chime geleverd. De tekst staat daarom alleen bij de bedrade deurbel; er komt nooit een
  chime-regel in de winkelwagen.
- **Gekochte camera's zonder abonnement.** Alleen ADC-750 heeft een abonnementsproduct (A102B), terwijl de site
  zegt dat alle camera's cloudopslag nodig hebben.
- **Alleen camera's: geen installatieregel**, er is geen installatieproduct voor.
- Route A vraagt woonlagen, maar rekent geen Climax-Woningtoeslag (E001); de opdracht noemt die niet.
- De regel "Elke maand kiezen meer dan {willekeurig getal} huishoudens…" uit de vorige versie is weg: het getal
  kwam uit `Math.random()`. Instelling `trust_text` toont alleen een regel als u die invult.

## Validatie

`check_pricing.py` (nieuw: §18), theme check 0 fouten, push naar een wegwerpthema (Shopify's eigen validator) en
19 scenario's in echte Chrome: beide routes, huur en koop, /cart en Overzicht, de drie contactpaden, dubbele
rondes, samenloop met Oplossingen, 503 op `/cart/update.js`, 429 op een product, terugnavigatie. Leads zijn
onderschept; er is niets naar Odoo of Supabase verstuurd en geen checkout afgerond.

E-mailstap en uitkomstscherm (zelfde dag): dezelfde scenario's opnieuw, plus stap 0 (leeg/ongeldig, Enter, terug,
herladen), afhaken (0 leads, het adres in geen enkel verzoek), lead op beide routes, dubbelklik, fout 500 en
geen verbinding met opnieuw proberen, adres wijzigen, lege samenstelling, de drie contactpaden met één lead,
het attribuut teruggelezen via de Storefront API, en de verzoeken naar Meta en Clarity onderschept en doorzocht.
Telefoonveld, alleen Odoo en L3 (zelfde dag): alles hierboven opnieuw op die code, plus geldige en ongeldige
nummers, geen enkel Supabase-verzoek vanuit de wizard, en telefoon mee naar het contactformulier.
Nieuwe volgorde en verborgen samenstelling (zelfde dag): alles opnieuw, plus de overgangen tussen de schermen en
een controle dat geen pakket- of productnaam op het scherm komt.
