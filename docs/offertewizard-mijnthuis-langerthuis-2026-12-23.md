# Offertewizard: Mijn Thuis en Langer Thuis achter één startvraag (2026-12-23)

Pagina `/pages/zelf-samenstellen`. Bestanden: `sections/zelf-samenstellen-wizard.liquid`,
`assets/zv-offerte-wizard.js`, `templates/page.zelf-samenstellen.json` (layout `checklist`),
`wizardComponents` in `pricing/pricing.config.json`. Bronnen: Levi's "Beslisboom offertebuilder"
(10 dec 2026) en "Beslisboom Langer Thuis - Nami" (22 dec 2026).

Vervangt de wizard van 2026-12-11, die alleen een lead per e-mail verstuurde. Die versie stond uitsluitend
op preview-theme 190897357181 en is eerst ongewijzigd vastgelegd (commit 77e7bf2).

## Nog te bevestigen vóór live

| # | Aanname | Waar aan te passen | Wie |
|---|---|---|---|
| 1 | Basispakket alarmtak = Mijn Thuis Protect (MT-PRO / K005). Steun: Protects inhoud is precies Levi's basis (centrale, codebedienpaneel, rookmelder, fotobewegingsmelder, 2 sensoren) | sectie-instelling `mt_base_package`; telling in `BASE_CONTACTS` | Levi/Robi |
| 2 | "Hoeveel buitencamera's" = buitencamera wifi (HV04A / ADC-730) | sectie-instelling `buitencamera_default` | Levi/Robi |
| 3 | Centrale en codebedienpaneel: geen losse regel, zitten in het pakket | n.v.t. | Levi/Robi |
| 4 | Interne notities in cart-attribuut `_offerte_intern` | `INTERNAL_ATTR` | Robi |
| 5 | Of TM Odoo Integration order-attributes naar de sale-ordernotitie kopieert: **niet geverifieerd**, niets in deze repo wijst erop | Odoo | Robi |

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
   melding noemt het product, en of de andere stand (huren/kopen) wel kan.
3. Een sensor zonder alarmsysteem (route camera met bijv. magneetcontact): werkt niet zonder centrale.

Het contactformulier krijgt een leesbare samenvatting in het berichtveld en `Bron: Offertewizard`. Nooit de
interne notities en nooit het antwoord op L3 (gezondheid).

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
  (Shopify's pixelscript zet alle cart-attributen daarin). Een dubbele underscore (`__offerte_intern`) verbergt dat
  volgens Shopify wel; of het dan op de order komt is niet getest.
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
