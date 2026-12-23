#!/usr/bin/env python3
"""
Zo Veilig pricing checks (v3 intro-promo model). Exits non-zero on failure to gate CI.

Covers:
  1 monthly price consistency (single source of truth)
  2 activation price consistency
  3 today's payment (install choice) + intro promo maths, promoWas per package
  4 due today per install option (install + package x3 at 50%), all 11 combinations,
    plus the live Shopify SKUs/handles the theme resolves (2026-09-23)
  5 contract duration
  6 indicative contract value (activation + prepaid months + monthly * remaining months)
  7 add-on prices
  8 analytics purchase value
  9 no retired or superseded value appears in a theme file
 10 no theme file carries an independent price or duration
 11 commercial pricing status
 12 package display order
 13 Woning surcharge: unit, property values, monthly amounts, contract value, the products
    it is collected by (N0008 nami, E001 climax; K009.N / K009.C one-time for a bought package,
    2026-11-03) and no theme file naming those products itself
 14 packages by handle
 15 Huren/Kopen: koop figures per package and hardware add-on, never a promo figure
 16 Ontzorgpakket per package
 17 A102B camera subscription rides with ADC-750, at PKG_QTY (was flat 1 until 2026-10-28)

Run:  python3 scripts/check_pricing.py
"""

from decimal import Decimal, ROUND_HALF_UP
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PRICING = ROOT / "pricing"
THEME_DIRS = ["assets", "config", "layout", "locales", "sections", "snippets", "templates"]
cfg = json.loads((PRICING / "pricing.config.json").read_text(encoding="utf-8"))
gen = json.loads((PRICING / "pricing.generated.json").read_text(encoding="utf-8"))

failures: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    if ok:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}  {detail}")
        failures.append(f"{label} {detail}".strip())


def half_up(v: Decimal) -> int:
    return int(v.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


cfg_monthly: dict[str, int] = {}
for line in cfg["lines"]:
    for p in line["packages"]:
        pr = p["monthlyRecurringPrice"]
        if "amountCents" in pr:
            cfg_monthly[p["id"]] = pr["amountCents"]

priced = [p for p in gen["packages"] if p.get("purchasable")]
activation = cfg["activation"]["amountCents"]
promo_months = int(cfg["promo"]["months"])
promo_rate = Decimal(str(cfg["promo"]["ratePercent"])) / Decimal(100)

print("\n1. Monthly price consistency (single source of truth)")
for p in priced:
    check(p["monthlyRecurringPriceCents"] == cfg_monthly[p["id"]],
          f"{p['name']} monthly matches central config",
          f"generated={p['monthlyRecurringPriceCents']} config={cfg_monthly[p['id']]}")
for p in priced:
    check(p["monthlyRecurringPriceCents"] > 0,
          f"{p['name']} carries a positive provisional price",
          f"status={p.get('pricingStatus')} cents={p['monthlyRecurringPriceCents']}")

print("\n2. Activation price consistency")
# Repriced 2026-09-22 (Thijs, confirmed live): EUR 49,00 -> EUR 99,00, to align this fixed
# Climax/default installation fee with Nami's "Installatie aan huis" price.
check(activation == 9900, "activation is EUR 99,00", f"got {activation}")
check(len({p["activationPriceCents"] for p in priced}) == 1,
      "one activation value across all packages")
check(all(p["activationPriceCents"] == activation for p in priced),
      "every package uses the central activation value")

print("\n3. Today's payment (install choice) + intro promo")
cfg_promo_enabled = bool(cfg["promo"].get("enabled", True))
promo_active = bool(cfg["promo"].get("enabled")) and promo_rate > 0
for p in priced:
    m = p["monthlyRecurringPriceCents"]
    # Per unit, then x months: Shopify prices each unit of the package line on its own
    # (2495 x 50% -> 1248, x 3 = 3744), measured in real carts 2026-09-23.
    exp_promo_disc = promo_months * half_up(Decimal(m) * promo_rate) if cfg_promo_enabled else 0
    check(p["promoDiscountTotalCents"] == exp_promo_disc,
          f"{p['name']} prepaid amount = months x half_up(monthly x rate), per unit",
          f"got {p['promoDiscountTotalCents']} expected {exp_promo_disc}")
    # promoWas is the undiscounted worth of the prepaid period - the struck-through
    # figure on the actie page. A 3-month total, never a monthly rate.
    exp_promo_was = m * promo_months if cfg_promo_enabled else 0
    check(p["promoWasCents"] == exp_promo_was,
          f"{p['name']} promo was = monthly x months",
          f"got {p['promoWasCents']} expected {exp_promo_was}")
    if promo_active:
        check(p["promoDiscountTotalCents"] > 0,
              f"{p['name']} prepaid 3 months cost a positive amount today")
        check(p["promoWasCents"] > p["promoDiscountTotalCents"],
              f"{p['name']} promo was exceeds what's actually charged",
              f"was={p['promoWasCents']} charged={p['promoDiscountTotalCents']}")
check(half_up(Decimal("3742.5")) == 3743,
      "rounding is half-up, not banker's", "1.5 x 2495 must give 3743")
check(cfg["rounding"]["method"] == "ROUND_HALF_UP", "config declares ROUND_HALF_UP")
check(cfg["commitment"].get("retired") is True,
      "the 1.5x commitment is marked retired (superseded by promo)")
check(gen["promo"]["active"] == promo_active,
      "generated promo.active matches enabled AND rate > 0",
      f"got {gen['promo']['active']} expected {promo_active}")
if not promo_active:
    for p in priced:
        check(p["promoDiscountTotalCents"] == 0,
              f"{p['name']} promo discount is 0 while promo is inactive",
              f"got {p['promoDiscountTotalCents']}")

for p in priced:
    check("promoMonthlyCents" not in p,
          f"{p['name']} carries no retired promoMonthly figure",
          "the discounted-monthly-rate concept is retired; nothing may render it")
    check("promoProduct" not in p,
          f"{p['name']} carries no promoProduct fields",
          "the separate PROMO-* products are retired (2026-09-23); never create products")

# What the package line costs today, exactly as Shopify charges it (Thijs, 2026-09-23).
EXPECTED_PROMO_TOTAL_CENTS = {"inzicht": 2994, "zeker": 3744, "alert": 3744,
                              "beschermd": 5994, "protect": 5694}
for pkg_id, exp in EXPECTED_PROMO_TOTAL_CENTS.items():
    got = next((p["promoDiscountTotalCents"] for p in priced if p["id"] == pkg_id), None)
    check(got == exp, f"{pkg_id} promoDiscountTotalCents = {exp}", f"got {got}")

# The struck-through "was" figure on the actie page: 3 x the confirmed monthly rate
# (Alert 24,95 and Protect 37,95 confirmed by Thijs 2026-09-23).
EXPECTED_PROMO_WAS_CENTS = {"inzicht": 5985, "zeker": 7485, "alert": 7485,
                            "beschermd": 11985, "protect": 11385}
for pkg_id, exp in EXPECTED_PROMO_WAS_CENTS.items():
    got = next((p["promoWasCents"] for p in priced if p["id"] == pkg_id), None)
    check(got == exp, f"{pkg_id} promoWasCents = {exp}", f"got {got}")
check(gen["promo"]["packageCartQuantity"] == promo_months,
      "package goes in the cart at quantity promo.months",
      f"got {gen['promo'].get('packageCartQuantity')} expected {promo_months}")

print("\n4. Due today per install option (install + package x3 at 50%)")
# The 11 "Vandaag te betalen" combinations (Thijs, 2026-09-23): installation is NEVER
# discounted, at any tier; the package line (qty 3) gets Shopify's automatic 50%.
# due_today = install_option_cents + promoDiscountTotalCents, rounded per unit like
# Shopify - these equal what real carts are charged, to the cent.
EXPECTED_DUE_TODAY_CENTS = {
    "inzicht": {"geen": 2994, "telefonisch": 6494, "huis": 12894},
    "zeker": {"geen": 3744, "telefonisch": 7244, "huis": 13644},
    "alert": {"geen": 3744, "telefonisch": 7244, "huis": 13644},
    "beschermd": {"huis": 15894},
    "protect": {"huis": 15594},
}
check(sum(len(v) for v in EXPECTED_DUE_TODAY_CENTS.values()) == 11, "all 11 combinations are asserted")
by_id = {p["id"]: p for p in priced}
for pkg_id, expected_options in EXPECTED_DUE_TODAY_CENTS.items():
    p = by_id[pkg_id]
    due_today = p.get("dueToday", {})
    check(set(due_today.keys()) == set(expected_options.keys()),
          f"{p['name']} offers exactly the expected install options",
          f"got {sorted(due_today.keys())} expected {sorted(expected_options.keys())}")
    for opt_id, exp_cents in expected_options.items():
        got = due_today.get(opt_id, {}).get("amountCents")
        check(got == exp_cents,
              f"{p['name']} dueToday.{opt_id} = install + promo add-on",
              f"got {got} expected {exp_cents}")
    if p["installGroup"] == "nami":
        for opt_id, exp_cents in expected_options.items():
            install_cents = next(o["amountCents"] for o in gen["installationOptions"]["nami"]["options"] if o["id"] == opt_id)
            check(due_today[opt_id]["amountCents"] == install_cents + p["promoDiscountTotalCents"],
                  f"{p['name']} dueToday.{opt_id} = install_option.amountCents + promoDiscountTotalCents")
    else:
        check(due_today["huis"]["amountCents"] == activation + p["promoDiscountTotalCents"],
              f"{p['name']} dueToday.huis = activation + promoDiscountTotalCents")

# The only products sold on this site (verified live via Admin API, 2026-09-23). The
# theme resolves them by handle; SKUs are what Odoo and GA4 see. Never create products.
EXPECTED_PACKAGE_PRODUCTS = {
    # Inzicht/Zeker/Alert sell as A0071/A0072/A0073 since 2026-10-23 (Thijs); N0001-N0003 are
    # archived and internal-only.
    "inzicht": ("nami-langer-thuis-inzicht", "A0071"), "zeker": ("nami-langer-thuis-zeker", "A0072"),
    "alert": ("nami-mijn-thuis-alert", "A0073"), "beschermd": ("langer-thuis-beschermd", "LT-BES"),
    "protect": ("mijn-thuis-protect", "MT-PRO"),  # sku added to the config 2026-09-24 (packages by handle)
}
for pkg_id, (handle, sku) in EXPECTED_PACKAGE_PRODUCTS.items():
    p = by_id[pkg_id]
    check(p["productHandle"] == handle, f"{p['name']} product handle is {handle}", f"got {p['productHandle']}")
    check(p.get("sku") == sku, f"{p['name']} SKU is {sku}", f"got {p.get('sku')}")
EXPECTED_NAMI_INSTALL = {"geen": ("geen-installatie-nami", "N0006"),
                         "telefonisch": ("telefonische-ondersteuning-installatie-nami", "N0005"),
                         "huis": ("installatie-nami", "N0004")}
for o in gen["installationOptions"]["nami"]["options"]:
    check((o["productHandle"], o["sku"]) == EXPECTED_NAMI_INSTALL.get(o["id"]),
          f"nami install {o['id']} is {EXPECTED_NAMI_INSTALL.get(o['id'])}", f"got {(o['productHandle'], o['sku'])}")
check((gen["activation"]["productHandle"], gen["activation"]["sku"]) == ("climax-instalatie", "CL003"),
      "Climax installation is climax-instalatie / CL003",
      f"got {(gen['activation']['productHandle'], gen['activation']['sku'])}")

print("\n5. Contract duration")
check(cfg["contract"]["defaultTermMonths"] == 36, "default term is 36 months")
enabled = [o["months"] for o in cfg["contract"]["options"] if o["enabled"]]
check(set(enabled) == {12, 36}, "12 and 36 are commercially enabled", f"enabled={enabled}")
check(all(o["months"] in (12, 24, 36) for o in cfg["contract"]["options"]),
      "12, 24 and 36 are all supported by the model")
for p in priced:
    check(p["termMonths"] in enabled,
          f"{p['name']} term is commercially enabled", f"got {p['termMonths']}")

print("\n6. Indicative contract value")
for p in priced:
    m = p["monthlyRecurringPriceCents"]
    icv = p["indicativeContractValue"]
    exp_icv = activation + p["promoDiscountTotalCents"] + m * (p["termMonths"] - promo_months)
    check(icv["cents"] == exp_icv,
          f"{p['name']} ICV = activation + prepaid months + monthly x remaining months",
          f"got {icv['cents']} expected {exp_icv}")
    check(icv["recurringMonthsBilled"] == p["termMonths"] - promo_months,
          f"{p['name']} ICV bills term - prepaid months monthly",
          f"got {icv['recurringMonthsBilled']}")
    check(icv["cents"] > 0, f"{p['name']} ICV positive")
# Zeker 36099 confirmed by Thijs (9900 + 3744 + 9 x 2495); the rest by the same rule.
EXPECTED_ICV_CENTS = {"inzicht": 30849, "zeker": 36099, "alert": 36099,
                      "beschermd": 147729, "protect": 140829}
for pkg_id, exp in EXPECTED_ICV_CENTS.items():
    got = next((p["indicativeContractValue"]["cents"] for p in priced if p["id"] == pkg_id), None)
    check(got == exp, f"{pkg_id} ICV = {exp}", f"got {got}")

print("\n7. Add-on prices")
addons = {a["id"]: a for a in gen["addons"]}
check(addons["alarmcom-domotica"]["priceCents"] == 400,
      "Domotica is EUR 4,00", f"got {addons['alarmcom-domotica']['priceCents']}")
onz = addons["ontzorgpakket"]
check(onz["purchasable"] is False, "Ontzorgpakket is not purchasable")
check(onz["priceCents"] is None, "Ontzorgpakket carries no amount", f"got {onz['priceCents']}")
check(onz["display"] == cfg["labels"]["pricePending"], "Ontzorgpakket shows 'Prijs volgt'")
bundles = {b["id"]: b for b in gen["bundles"]}
check(bundles["camera-deurbel"]["priceWasCents"] == 1990
      and bundles["camera-deurbel"]["priceWasVerified"],
      "Camera + Deurbel keeps its verified was-price")
for bid in ("volledig-gerust", "zorg-opvolging"):
    check(bundles[bid]["priceWasCents"] is None, f"{bid} has no unverified was-price")

print("\n8. Analytics purchase value")
ta = cfg["tracking"]["momentA"]
check(ta["valueSource"] == "initialPaymentDueToday", "Moment A value is initialPaymentDueToday")
for p in priced:
    # initialPaymentDueTodayCents is the default/fallback figure (huis, i.e. before any
    # cheaper NAMI option is chosen) - matches dueToday.huis exactly, which always equals
    # activation + promo (NAMI's 'huis' option is priced identically to activation, 9900).
    check(p["initialPaymentDueTodayCents"] == activation + p["promoDiscountTotalCents"],
          f"{p['name']} Moment A default (huis) equals activation + promo add-on")
for param in ("monthlyRecurringPrice", "indicativeContractValue"):
    check(param in ta["extraParams"], f"Moment A sends {param} as a separate parameter")
check(cfg["tracking"]["momentB"]["valueSource"] == "indicativeContractValue",
      "Moment B value is indicativeContractValue")
check(cfg["tracking"]["momentB"]["status"] == "BLOCKED_PENDING_ODOO",
      "Moment B marked blocked until Odoo confirms")

print("\n9. Retired and superseded values absent from theme")
scan_files = [p for d in THEME_DIRS for p in (ROOT / d).rglob("*")
              if p.is_file() and p.suffix in {".liquid", ".json", ".css", ".js"}
              and "zv-pricing.liquid" not in p.name]
retired_patterns = {
    "Familie Plus": r"Familie\s*Plus",
    "EUR 99,00 activation": r"99,00",
    "EUR 73,95 cart total": r"73,95",
    "Domotica 4,95": r"€\s*4,95",
    "Pakketactivatie label": r"Pakketactivatie",
    "Totaal over looptijd label": r"Totaal over looptijd",
    # Retired 2026-09-23: the separate prepaid promo products (deleted from Shopify).
    "PROMO-* product SKU": r"PROMO-",
    "eerste-3-maanden-* product handle": r"eerste-3-maanden-",
    "zv_promo_live theme setting": r"zv_promo_live",
}
for label, pat in retired_patterns.items():
    hits = [f.name for f in scan_files
            if re.search(pat, f.read_text(encoding="utf-8", errors="ignore"))]
    check(not hits, f"'{label}' absent from theme", f"found in {hits}")

print("\n10. No independent prices or durations in theme")
# Guards the pricing SURFACES (cards, cart, checkout, configurator) against
# hardcoded money/terms that should come from zv-pricing.liquid. Purely editorial
# content templates legitimately mention durations in prose (contract pause periods,
# legal terms), so the DURATION scan skips them; the PRICE scan still covers everything.
CONTENT_TEMPLATES = {
    "page.klantenservice.json", "page.legal.json", "page.veelgestelde-vragen.json",
    "page.over-ons.json", "page.hoe-het-werkt.json",
}
price_re = re.compile(r"€\s*\d+[.,]\d{2}")
dur_re = re.compile(r"\b(12|24|36)\s*(maanden|mnd)\b", re.I)
independent = False
for f in scan_files:
    txt = f.read_text(encoding="utf-8", errors="ignore")
    if price_re.search(txt):
        independent = True
        check(False, f"{f.name} contains a literal price", f"{sorted(set(price_re.findall(txt)))}")
    if f.name not in CONTENT_TEMPLATES and dur_re.search(txt):
        independent = True
        check(False, f"{f.name} contains a literal duration",
              f"{sorted(set(m[0] for m in dur_re.findall(txt)))}")
if not independent:
    check(True, "no pricing surface carries an independent price or duration")

print("\n11. Commercial pricing status (confirmed vs provisional)")
KNOWN_STATUSES = {"CURRENT_WORKING", "PRICE_PENDING", "COMMERCIALLY_CONFIRMED"}
for p in gen["packages"]:
    st = p.get("pricingStatus")
    check(st in KNOWN_STATUSES, f"{p['name']} declares a known pricing status", f"status={st}")
    if p["lineId"] == "veilig-onderweg":
        check(st == "PRICE_PENDING" and not p["purchasable"],
              f"{p['name']} (Onderweg/LioGo) locked as PRICE_PENDING, not purchasable",
              f"status={st} purchasable={p['purchasable']}")
    label = {"CURRENT_WORKING": "PROVISIONAL", "PRICE_PENDING": "PENDING (locked)",
             "COMMERCIALLY_CONFIRMED": "CONFIRMED"}.get(st, st)
    print(f"        {p['lineName']}/{p['name']}: {label}")
check(cfg["labels"]["pricePending"] == "Prijs volgt",
      "central pending label is 'Prijs volgt'")

print("\n12. Package display order (pricing.config.json, never collection order)")
# Odoo's product sync appends a new/replacement product to the END of a Shopify collection
# (confirmed 2026-09-23: Inzicht and Alert) - every theme surface that renders package cards
# must order by pricing.config.json's lines[].packages[] sequence and skip an unknown
# finder_key, never trust the collection's own manual sort.
expected_order = [pkg["finderKey"] for line in cfg["lines"] for pkg in line["packages"] if pkg.get("finderKey")]
check(gen.get("packageOrder") == expected_order,
      "generated packageOrder matches pricing.config.json lines[].packages[] order",
      f"got {gen.get('packageOrder')} expected {expected_order}")
check(expected_order.index("aware") < expected_order.index("aware_plus") < expected_order.index("care"),
      "Langer Thuis order is Inzicht, Zeker, Beschermd", f"order={expected_order}")
check(expected_order.index("secure") < expected_order.index("guard") < expected_order.index("secure_plus"),
      "Mijn Thuis order is Alert, Protect, Vista", f"order={expected_order}")
snippet_text = (PRICING.parent / "snippets" / "zv-pricing.liquid").read_text(encoding="utf-8")
m = re.search(r"zv_package_order_fks = '([^']*)'", snippet_text)
check(m is not None and m.group(1).split("|") == expected_order,
      "snippets/zv-pricing.liquid's zv_package_order_fks matches the generated order",
      f"got {m.group(1) if m else None}")

print("\n13. Woning surcharge (Woning property + one priced line per platform: N0008 nami, E001 climax)")
# Spec §7, decisions by Thijs 2026-09-24 and 2026-09-25 (docs/woning-surcharge-research-2026-09-23.md,
# docs/woning-n0008-line-2026-09-25.md); Climax since 2026-10-27 (docs/a102b-e001-climax-woning-2026-10-27.md).
# The unit is surcharges[extra-etage]. Option N = N extra floors (or N x 100 m²) = N x unit per month
# from month 4, billed by Odoo. The cart also carries one line per Woning product (the surcharge
# entry whose appliesTo lists the package: N0008 for NAMI, E001 for Climax) at promo.months x
# floors, in the "Eerste 3 maanden" discount, so each floor costs promo.months x half_up(unit x
# rate) today. The ICV adds N x (that + unit x (termMonths - promo.months)) on every package that
# offers Woning. A package never resolves to another platform's Woning product.
etage = next((s for s in cfg["surcharges"] if s["id"] == "extra-etage"), None)
check(etage is not None, "config has surcharges[extra-etage]")
unit = etage["price"]["amountCents"] if etage else None
check(unit == 400, "extra-etage unit is EUR 4,00 per month", f"got {unit}")
check(addons.get("extra-etage", {}).get("priceCents") == unit,
      "generated addons[extra-etage] carries the same unit", f"got {addons.get('extra-etage')}")
woning = gen.get("woning") or {}
check(woning.get("surchargeId") == "extra-etage" and woning.get("unitCents") == unit,
      "generated woning block uses the extra-etage unit",
      f"got {woning.get('surchargeId')} / {woning.get('unitCents')}")
# The exact Woning property values Odoo must recognise (D1): no price in the value.
EXPECTED_WONING_VALUES = {1: "1 extra verdieping of 100 m²", 2: "2 extra verdiepingen of 200 m²"}
EXPECTED_WONING_MONTHLY_CENTS = {1: 400, 2: 800}
woning_opts = {o["floors"]: o for o in woning.get("options", [])}
check(sorted(woning_opts) == [1, 2], "exactly two Woning options, 1 and 2 floors",
      f"got {sorted(woning_opts)}")
for floors, value in EXPECTED_WONING_VALUES.items():
    o = woning_opts.get(floors, {})
    check(o.get("value") == value, f"Woning option {floors} property value is '{value}'",
          f"got {o.get('value')!r}")
    check("€" not in (o.get("value") or ""), f"Woning option {floors} value carries no price")
    check(o.get("monthlyCents") == EXPECTED_WONING_MONTHLY_CENTS[floors] == floors * unit,
          f"Woning option {floors} = {floors} x unit = {EXPECTED_WONING_MONTHLY_CENTS[floors]} per month",
          f"got {o.get('monthlyCents')}")
check(woning.get("legacyValuePrefix") == "Groter dan 100 m²",
      "legacy Woning values (prefix 'Groter dan 100 m²') are recognised",
      f"got {woning.get('legacyValuePrefix')!r}")
# The Woning products (N0008: Thijs, 2026-09-25; E001: Admin API, 2026-10-27). Never created or
# edited from this repo; the theme resolves each by handle and checks its first variant's SKU.
# One product per installGroup, and its appliesTo holds only packages of that installGroup, so a
# Climax package can never resolve to N0008 (or a NAMI package to E001).
EXPECTED_WONING_PRODUCTS = {
    "nami": ("extra-etage", "extra-etage-of-100m2", "N0008",
             ["nami-langer-thuis-inzicht", "nami-langer-thuis-zeker", "nami-mijn-thuis-alert"]),
    "climax": ("extra-etage-climax", "extra-etage-of-100m2-climax", "E001",
               ["langer-thuis-beschermd", "mijn-thuis-protect"]),
}
pkg_by_handle = {pkg.get("productHandle"): pkg for line in cfg["lines"] for pkg in line["packages"]}
woning_entries = [s for s in cfg["surcharges"] if s.get("shopify")]
got_products = {s.get("installGroup"): (s["id"], s["shopify"].get("handle"), s["shopify"].get("sku"),
                                        list(s.get("appliesTo") or [])) for s in woning_entries}
check(got_products == EXPECTED_WONING_PRODUCTS,
      "Woning products: N0008 for Inzicht/Zeker/Alert (nami), E001 for Beschermd/Protect (climax)",
      f"got {got_products}")
for s in woning_entries:
    check(s["price"]["amountCents"] == unit, f"surcharges[{s['id']}] has the extra-etage unit",
          f"got {s['price']['amountCents']}")
    wrong_group = [h for h in s.get("appliesTo") or []
                   if (pkg_by_handle.get(h) or {}).get("installGroup") != s.get("installGroup")]
    check(not wrong_group, f"surcharges[{s['id']}] appliesTo holds only {s.get('installGroup')} packages",
          f"got {wrong_group}")
check(sum(1 for s in woning_entries if s.get("woning")) == 1 and (etage or {}).get("woning"),
      "the Woning choice (heading, values, legacy prefix) exists once, on extra-etage")
gen_products = [(p.get("installGroup"), p.get("surchargeId"), p.get("handle"), p.get("sku"), p.get("appliesTo"))
                for p in woning.get("products", [])]
check(gen_products == [(g, *v) for g, v in EXPECTED_WONING_PRODUCTS.items()],
      "generated woning.products matches the config, in config order", f"got {gen_products}")
check("shopify" not in woning, "generated woning has no single-product shopify field any more")
applies = [h for _, _, _, hs in EXPECTED_WONING_PRODUCTS.values() for h in hs]
check(woning.get("appliesTo") == applies, "generated woning.appliesTo is every product's appliesTo",
      f"got {woning.get('appliesTo')}")
seen_twice = [h for h in applies if applies.count(h) > 1]
check(not seen_twice, "no package is in two Woning products' appliesTo", f"got {seen_twice}")
# What one floor costs today on a Woning line: promo.months units at half_up(unit x rate) each.
exp_today_per_floor = promo_months * half_up(Decimal(unit or 0) * promo_rate) if cfg_promo_enabled else 0
check(woning.get("todayCentsPerFloor") == exp_today_per_floor == 600,
      "one Woning floor costs 3 x half_up(400 x 50%) = 600 today",
      f"got {woning.get('todayCentsPerFloor')} rule {exp_today_per_floor}")
check(woning.get("cartQuantityPerFloor") == promo_months,
      "a Woning line holds promo.months units per floor", f"got {woning.get('cartQuantityPerFloor')}")
# Contract value per Woning option: N x (3 x half_up(unit x rate) + unit x (term - 3)):
# EUR 42/84 at 12 months (NAMI), EUR 138/276 at 36 months (Climax).
EXPECTED_WONING_ICV_CENTS = {"inzicht": {1: 4200, 2: 8400}, "zeker": {1: 4200, 2: 8400},
                             "alert": {1: 4200, 2: 8400}, "beschermd": {1: 13800, 2: 27600},
                             "protect": {1: 13800, 2: 27600}}
for p in priced:
    got = {w["floors"]: w["cents"] for w in p.get("woningContractValue", [])}
    exp = EXPECTED_WONING_ICV_CENTS.get(p["id"])
    check(exp is not None, f"{p['name']} has expected Woning contract values")
    is_applies = p.get("productHandle") in applies
    check(p.get("woningApplies") is is_applies, f"{p['name']} woningApplies is {is_applies}",
          f"got {p.get('woningApplies')}")
    if not is_applies:
        check(got == {} and exp == {}, f"{p['name']} (no Woning) has no Woning contract value", f"got {got}")
        continue
    for floors in (1, 2):
        rule = floors * (exp_today_per_floor + unit * (p["termMonths"] - promo_months))
        check(exp is not None and got.get(floors) == exp.get(floors) == rule,
              f"{p['name']} ({p['termMonths']} mnd) Woning {floors} adds {(exp or {}).get(floors)} = "
              f"{floors} x ({promo_months} x half_up(unit x rate) + unit x (term - {promo_months})) to the ICV",
              f"got {got.get(floors)} rule {rule}")
# The Liquid assigns Overzicht, /cart and the cards read (snippets/zv-pricing.liquid).
def snippet_int(name):
    mm = re.search(r"\{%- assign " + re.escape(name) + r" = (\d+) -%\}", snippet_text)
    return int(mm.group(1)) if mm else None
def snippet_str(name):
    mm = re.search(r"\{%- assign " + re.escape(name) + r" = '([^']*)' -%\}", snippet_text)
    return mm.group(1) if mm else None
check(snippet_int("zv_woning_unit_cents") == unit, "zv_woning_unit_cents matches the unit",
      f"got {snippet_int('zv_woning_unit_cents')}")
check(snippet_str("zv_woning_legacy_prefix") == woning.get("legacyValuePrefix"),
      "zv_woning_legacy_prefix matches the generated prefix")
check(snippet_str("zv_woning_heading") == woning.get("heading") and bool(woning.get("heading")),
      "zv_woning_heading matches the generated heading")
for floors, value in EXPECTED_WONING_VALUES.items():
    check(snippet_str(f"zv_woning_{floors}_value") == value, f"zv_woning_{floors}_value is '{value}'",
          f"got {snippet_str(f'zv_woning_{floors}_value')!r}")
    check(snippet_int(f"zv_woning_{floors}_cents") == EXPECTED_WONING_MONTHLY_CENTS[floors],
          f"zv_woning_{floors}_cents = {EXPECTED_WONING_MONTHLY_CENTS[floors]}",
          f"got {snippet_int(f'zv_woning_{floors}_cents')}")
for p in priced:
    pid = p["id"].replace("-", "_")
    for floors in (1, 2):
        exp = EXPECTED_WONING_ICV_CENTS.get(p["id"], {}).get(floors)
        name = f"zv_{pid}_woning_{floors}_icv_cents"
        check(snippet_int(name) == exp, f"{name} = {exp}" if exp is not None else f"{name} is not emitted",
              f"got {snippet_int(name)}")
exp_products = list(EXPECTED_WONING_PRODUCTS.values())
check(snippet_str("zv_woning_handles") == "|".join(h for _, h, _, _ in exp_products),
      "zv_woning_handles lists N0008's then E001's handle", f"got {snippet_str('zv_woning_handles')!r}")
check(snippet_str("zv_woning_skus") == "|".join(s for _, _, s, _ in exp_products),
      "zv_woning_skus is N0008|E001, parallel to zv_woning_handles", f"got {snippet_str('zv_woning_skus')!r}")
check(snippet_str("zv_woning_applies_by_product") == "|".join(",".join(hs) for _, _, _, hs in exp_products),
      "zv_woning_applies_by_product holds each product's packages, parallel to zv_woning_handles",
      f"got {snippet_str('zv_woning_applies_by_product')!r}")
check(snippet_str("zv_woning_applies_handles") == "|".join(applies), "zv_woning_applies_handles is every Woning package",
      f"got {snippet_str('zv_woning_applies_handles')!r}")
check(snippet_str("zv_woning_applies_fks") == "|".join(pkg_by_handle[h]["finderKey"] for h in applies),
      "zv_woning_applies_fks matches zv_woning_applies_handles", f"got {snippet_str('zv_woning_applies_fks')!r}")
for retired in ("zv_woning_handle", "zv_woning_sku"):
    check(snippet_str(retired) is None, f"{retired} (single product) is no longer emitted")
    stale = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
             if f.is_file() and f.suffix in {".liquid", ".json", ".js"}
             and re.search(re.escape(retired) + r"\b", f.read_text(encoding="utf-8", errors="ignore"))]
    check(not stale, f"no theme file reads the retired {retired}", f"found in {stale}")
ph_text = (PRICING.parent / "snippets" / "zv-package-handles.liquid").read_text(encoding="utf-8")
blk = ph_text.split("when 'woning'", 1)[1].split("when '", 1)[0] if "when 'woning'" in ph_text else ""
check(f"echo '{snippet_str('zv_woning_handles')}'" in blk and f"echo '{snippet_str('zv_woning_skus')}'" in blk,
      "zv-package-handles.liquid 'woning' lists both Woning products")
# The theme reads the Woning products only through the generated snippets: no theme file outside
# them may name a Woning SKU or handle itself.
GENERATED_THEME_FILES = {"zv-pricing.liquid", "zv-item-names.liquid", "zv-package-handles.liquid"}
for _, w_handle, w_sku, _ in exp_products:
    for label, needle in (("SKU", w_sku), ("handle", w_handle)):
        hits = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
                if needle and f.is_file() and f.suffix in {".liquid", ".json", ".css", ".js"}
                and f.name not in GENERATED_THEME_FILES
                and needle in f.read_text(encoding="utf-8", errors="ignore")]
        check(not hits, f"no theme file hardcodes the Woning product {label} ({needle})", f"found in {hits}")

# Koop Woning (2026-11-03): the ONE-TIME line a bought package's floors ride (K009.N nami, K009.C
# climax), replacing the 2026-10-28 stopgap that put them on the monthly N0008/E001 line. Created in
# Shopify Admin, never from this repo. Same rigor as the Huren side: one per Woning product, one
# equal flat price, resolved by handle + SKU, never promo maths, quantity = floors (no PKG_QTY).
EXPECTED_WONING_KOOP = {
    "nami": ("koop-extra-etage-of-100m2", "K009.N"),
    "climax": ("koop-extra-etage-of-100m2-climax", "K009.C"),
}
EXPECTED_WONING_KOOP_UNIT_CENTS = 10000
koop_by_group = {s.get("installGroup"): ((s.get("koop") or {}).get("productHandle"), (s.get("koop") or {}).get("sku"))
                 for s in woning_entries}
check(koop_by_group == EXPECTED_WONING_KOOP,
      "Woning koop products: K009.N for Inzicht/Zeker/Alert (nami), K009.C for Beschermd/Protect (climax)",
      f"got {koop_by_group}")
koop_prices = [(s.get("koop") or {}).get("price", {}).get("amountCents") for s in woning_entries]
check(len(set(koop_prices)) == 1 and koop_prices[0] == EXPECTED_WONING_KOOP_UNIT_CENTS,
      "both Woning koop products carry the same flat price, EUR 100,00 eenmalig", f"got {koop_prices}")
for s in woning_entries:
    k = s.get("koop") or {}
    check(not any("promo" in key.lower() for key in list(k) + list(k.get("price") or {})),
          f"surcharges[{s['id']}].koop carries no promo field")
    check(k.get("price", {}).get("per") == "eenmalig", f"surcharges[{s['id']}].koop is priced eenmalig",
          f"got {k.get('price', {}).get('per')!r}")
    check(k.get("productHandle") != (s.get("shopify") or {}).get("handle") and k.get("sku") != (s.get("shopify") or {}).get("sku"),
          f"surcharges[{s['id']}].koop is a different product than its Huren Woning line")
check(woning.get("koopUnitCents") == EXPECTED_WONING_KOOP_UNIT_CENTS,
      "generated woning.koopUnitCents is 10000 (flat, never promo-discounted)", f"got {woning.get('koopUnitCents')}")
check([(p.get("installGroup"), p.get("koopHandle"), p.get("koopSku")) for p in woning.get("products", [])]
      == [(g, *v) for g, v in EXPECTED_WONING_KOOP.items()],
      "generated woning.products carry the koop handle and SKU, in config order")
check(snippet_int("zv_woning_koop_unit_cents") == EXPECTED_WONING_KOOP_UNIT_CENTS,
      "zv_woning_koop_unit_cents = 10000", f"got {snippet_int('zv_woning_koop_unit_cents')}")
exp_koop = list(EXPECTED_WONING_KOOP.values())
check(snippet_str("zv_woning_koop_handles") == "|".join(h for h, _ in exp_koop),
      "zv_woning_koop_handles lists K009.N's then K009.C's handle, parallel to zv_woning_handles",
      f"got {snippet_str('zv_woning_koop_handles')!r}")
check(snippet_str("zv_woning_koop_skus") == "|".join(s for _, s in exp_koop),
      "zv_woning_koop_skus is K009.N|K009.C, parallel to zv_woning_koop_handles",
      f"got {snippet_str('zv_woning_koop_skus')!r}")
check(not re.search(r"zv_woning_koop_\w*(promo|icv|monthly|mnd)\w*", snippet_text),
      "no promo, ICV or monthly figure is emitted for the koop Woning line")
blk_koop = ph_text.split("when 'woning-koop'", 1)[1].split("when '", 1)[0] if "when 'woning-koop'" in ph_text else ""
check(f"echo '{snippet_str('zv_woning_koop_handles')}'" in blk_koop and f"echo '{snippet_str('zv_woning_koop_skus')}'" in blk_koop,
      "zv-package-handles.liquid 'woning-koop' lists both koop Woning products")
for w_handle, w_sku in exp_koop:
    for label, needle in (("SKU", w_sku), ("handle", w_handle)):
        hits = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
                if f.is_file() and f.suffix in {".liquid", ".json", ".css", ".js"}
                and f.name not in GENERATED_THEME_FILES
                and needle in f.read_text(encoding="utf-8", errors="ignore")]
        check(not hits, f"no theme file hardcodes the koop Woning product {label} ({needle})", f"found in {hits}")

# How the theme uses the koop Woning products (2026-11-03). The pages that need them are at Shopify's
# 20-unique-handle limit per page (all_products), so NO theme file may look them up by handle: they are
# read off the cart (zv-woning-koop-lines) or fetched from /products/<handle>.js and checked against the
# config SKU. A bought package's floors ride them at quantity = floors, never through the monthly line.
def theme_text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")
lookups = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*.liquid")
           if re.search(r"render 'zv-woning-variants'[^\n]*zv_woning_koop|all_products\[[^\n]*koop_handles", f.read_text(encoding="utf-8", errors="ignore"))]
check(not lookups, "no theme file resolves the koop Woning products with the all_products budget",
      f"found in {lookups}")
guard_txt = theme_text("snippets/zv-cart-guard.liquid")
check("resolveKoopWoningIds" in guard_txt and "v.sku === wp.koopSku" in guard_txt,
      "zv-cart-guard fetches a missing koop Woning variant and checks its SKU")
check("var koopTarget = koopWoningFloors(items, wp);" in guard_txt,
      "zv-cart-guard rule 5: the koop Woning target is the floors, no pkg_qty multiplier")
check("koopLines.forEach(function (it) {\n        if (wp.appliesFks" not in guard_txt,
      "zv-cart-guard: a bought package's floors no longer count towards the monthly Woning line")
opl_txt = theme_text("sections/oplossingen.liquid")
fn_koop = opl_txt.split("function woningKoopTargetQty", 1)[1].split("function woningKoopVariantId", 1)[0] if "function woningKoopTargetQty" in opl_txt else ""
check(bool(fn_koop) and "PKG_QTY" not in fn_koop and "Afname" in fn_koop,
      "oplossingen woningKoopTargetQty: bought packages only (Afname: Kopen), quantity = floors, no PKG_QTY")
fn_huur = opl_txt.split("function woningTargetQty", 1)[1].split("// Target quantity of one Woning product's one-time KOOP line", 1)[0] if "function woningTargetQty" in opl_txt else ""
check(bool(fn_huur) and "cardsBySku" not in fn_huur and "PKG_QTY" in fn_huur,
      "oplossingen woningTargetQty: monthly line, rented packages by handle only (a bought package's floors are not in it)")
check("v.sku === wp.koopSku" in opl_txt and "/products/' + encodeURIComponent(wp.koopHandle)" in opl_txt,
      "oplossingen resolves the koop Woning variant from /products/<handle>.js and checks its SKU")
ovz_txt = theme_text("sections/zv-checkout-overview.liquid")
check(re.search(r"assign woning_floor_log = woning_floor_log \| append: forloop.index0 \| append: ':' \| append: item_koop_woning_floors", ovz_txt) is None
      and "assign woning_koop_floor_log" in ovz_txt and "woning_koop_line_discounted" in ovz_txt,
      "Overzicht: a bought package's floors feed the koop Woning gate (quantity = floors, no discount), not the monthly one")
woning_markup = opl_txt.split('data-group="woning"', 1)[1].split("ltc_addons_group_html", 1)[0] if 'data-group="woning"' in opl_txt else ""
check(woning_markup.count("ltc__koop-only") == 2 and woning_markup.count("eenmalig") == 2 and woning_markup.count("/mnd") == 2,
      "the card's Woning options show '+€X/mnd' in Huren and '+€X eenmalig' in Kopen (one of each per option)")

print("\n14. Packages by handle (pricing.config.json, never a tagged collection)")
# The theme renders package cards, the pakket-matcher's product map and the homepage finder's
# product map by looping these handles with all_products[handle] (fix/packages-by-handle,
# 2026-09-24), so every package needs a product handle and the SKU its first variant carries.
all_pkgs = [(line["id"], pkg) for line in cfg["lines"] for pkg in line["packages"]]
for line_id, pkg in all_pkgs:
    check(bool(pkg.get("productHandle")), f"{line_id}/{pkg['id']} has a productHandle", f"got {pkg.get('productHandle')!r}")
    check(bool(pkg.get("sku")), f"{line_id}/{pkg['id']} has a sku", f"got {pkg.get('sku')!r}")
handles = [pkg.get("productHandle") for _, pkg in all_pkgs]
skus = [pkg.get("sku") for _, pkg in all_pkgs]
check(len(set(handles)) == len(handles), "package handles are unique", f"got {handles}")
check(len(set(skus)) == len(skus), "package skus are unique", f"got {skus}")
gen_lines = gen.get("linePackages") or []
check([l["lineId"] for l in gen_lines] == [l["id"] for l in cfg["lines"]],
      "generated linePackages follows pricing.config.json lines[] order")
for line in cfg["lines"]:
    gl = next((l for l in gen_lines if l["lineId"] == line["id"]), None)
    exp = [(p.get("finderKey"), p.get("productHandle"), p.get("sku")) for p in line["packages"]]
    got = [(p.get("finderKey"), p.get("handle"), p.get("sku")) for p in (gl or {}).get("packages", [])]
    check(got == exp, f"generated linePackages[{line['id']}] matches the config order, handles and skus", f"got {got}")
    lid = line["id"].replace("-", "_")
    check(snippet_str(f"zv_line_{lid}_handles") == "|".join(p.get("productHandle") or "" for p in line["packages"]),
          f"zv_line_{lid}_handles matches the config", f"got {snippet_str(f'zv_line_{lid}_handles')!r}")
    check(snippet_str(f"zv_line_{lid}_skus") == "|".join(p.get("sku") or "" for p in line["packages"]),
          f"zv_line_{lid}_skus matches the config", f"got {snippet_str(f'zv_line_{lid}_skus')!r}")
check(snippet_str("zv_all_package_handles") == "|".join(handles), "zv_all_package_handles lists every package in config order")
check(snippet_str("zv_all_package_skus") == "|".join(skus), "zv_all_package_skus lists every package sku in config order")

ph_text = (PRICING.parent / "snippets" / "zv-package-handles.liquid").read_text(encoding="utf-8")
for line in cfg["lines"]:
    hs = "|".join(p.get("productHandle") or "" for p in line["packages"])
    ss = "|".join(p.get("sku") or "" for p in line["packages"])
    blk = ph_text.split(f"when '{line['id']}'", 1)[1].split("when '", 1)[0] if f"when '{line['id']}'" in ph_text else ""
    check(f"echo '{hs}'" in blk and f"echo '{ss}'" in blk, f"zv-package-handles.liquid has {line['id']} handles and skus from the config")
check(f"echo '{'|'.join(handles)}'" in ph_text and f"echo '{'|'.join(skus)}'" in ph_text, "zv-package-handles.liquid 'all' lists every package in config order")

print("\n15. Huren/Kopen (koop figures, display only; intro promo is Huren only)")
# Confirmed by Thijs 2026-10-23: one-time hardware price + reduced monthly service fee. Huur
# (section 1) is unchanged by this; Vista and Veilig Onderweg never get a koop option.
EXPECTED_KOOP_CENTS = {"inzicht": (29900, 995), "zeker": (34900, 995), "beschermd": (84900, 1995),
                       "alert": (34900, 995), "protect": (79900, 1995)}
check(cfg.get("koop", {}).get("promoApplies") is False and gen.get("koop", {}).get("promoApplies") is False,
      "koop.promoApplies is false in config and generated output")
for p in gen["packages"]:
    exp = EXPECTED_KOOP_CENTS.get(p["id"])
    k = p.get("koop")
    if exp is None:
        check(k is None, f"{p['name']} has no koop option", f"got {k}")
        continue
    got = (k or {}).get("eenmaligCents"), (k or {}).get("maandelijksCents")
    check(got == exp, f"{p['name']} koop = {exp[0]} eenmalig + {exp[1]}/mnd", f"got {got}")
    check(not any("promo" in key.lower() for key in (k or {})), f"{p['name']} koop carries no promo figure",
          f"keys {sorted(k or {})}")
    check(exp[1] < p["monthlyRecurringPriceCents"], f"{p['name']} koop monthly is below the huur monthly")
    pid = p["id"].replace("-", "_")
    check((snippet_int(f"zv_{pid}_koop_eenmalig_cents"), snippet_int(f"zv_{pid}_koop_maandelijks_cents")) == exp,
          f"zv_{pid}_koop_* assigns match the config")
# The Shopify Koop products (Admin API, 2026-10-24): a cart line with Afname: Kopen maps back to
# its package only through these handles. They are never a huur package handle and never carry
# Woning as a priced N0008 line (property only, Thijs 2026-10-24).
EXPECTED_KOOP_PRODUCTS = {"inzicht": ("koop-inzicht", "K001"), "zeker": ("koop-zeker", "K002"),
                          "beschermd": ("koop-beschermd", "K003"), "alert": ("koop-alert", "K004"),
                          "protect": ("koop-protect", "K005")}
for pkg_id, (handle, sku) in EXPECTED_KOOP_PRODUCTS.items():
    k = next((p.get("koop") or {} for p in gen["packages"] if p["id"] == pkg_id), {})
    check((k.get("productHandle"), k.get("sku")) == (handle, sku), f"{pkg_id} Koop product is {handle} / {sku}",
          f"got {(k.get('productHandle'), k.get('sku'))}")
koop_handles = [h for h, _ in EXPECTED_KOOP_PRODUCTS.values()]
check(not set(koop_handles) & set(p.get("productHandle") for p in gen["packages"]),
      "no Koop product handle is a huur package handle")
check(not set(koop_handles) & set(gen["woning"]["appliesTo"]),
      "no Koop product handle is in the Woning appliesTo list (Woning on Koop is property only)")
exp_map = "|".join(f"{EXPECTED_KOOP_PRODUCTS[p['id']][0]}:{p['finderKey']}" for p in gen["packages"] if p["id"] in EXPECTED_KOOP_PRODUCTS)
check(snippet_str("zv_koop_fk_by_handle") == exp_map, "zv_koop_fk_by_handle maps each Koop product to its package",
      f"got {snippet_str('zv_koop_fk_by_handle')!r}")
EXPECTED_KOOP_ADDON_CENTS = {"huur-video-deurbel-750": 29900, "huur-afstandsbediening": 4000}
got_addons = {a["productHandle"]: a["eenmaligCents"] for a in gen.get("koop", {}).get("addons", [])}
check(got_addons == EXPECTED_KOOP_ADDON_CENTS, "koop add-ons are Videodeurbel 29900 and Afstandsbediening 4000",
      f"got {got_addons}")
check(snippet_str("zv_koop_addon_cents_by_handle") == "|".join(f"{h}:{c}" for h, c in got_addons.items()),
      "zv_koop_addon_cents_by_handle matches the generated add-ons")
# Videodeurbel (2026-10-27): Huren = H750 (huur-video-deurbel-750), Kopen = ADC-750 (koop-video-deurbel-750),
# both resolved by handle in the theme (Admin API, 2026-10-27: EUR 9,55/mnd and EUR 299,00).
vd = next((a for a in cfg.get("addonNames", []) if a.get("name") == "Videodeurbel"), {})
check((vd.get("productHandle"), vd.get("sku")) == ("huur-video-deurbel-750", "H750"), "Videodeurbel Huren is huur-video-deurbel-750 / H750",
      f"got {(vd.get('productHandle'), vd.get('sku'))}")
check((vd.get("koopProduct") or {}) == {"handle": "koop-video-deurbel-750", "sku": "ADC-750"}, "Videodeurbel Kopen is koop-video-deurbel-750 / ADC-750",
      f"got {vd.get('koopProduct')}")

# Afstandsbediening (2026-10-27): Huren = H0010 (huur-afstandsbediening), Kopen = CL004
# (koop-afstandsbediening), both by handle exactly like Videodeurbel. Climax only (the NAMI cards never
# list it); Videodeurbel is Koop-only on the NAMI cards (one row, ADC-750 + A102B), a Huren/Kopen choice
# on the Climax cards. Those scopes live in the card markup, which only a real cart can test.
ab = next((a for a in cfg.get("addonNames", []) if a.get("name") == "Afstandsbediening"), {})
check((ab.get("productHandle"), ab.get("sku")) == ("huur-afstandsbediening", "H0010"), "Afstandsbediening Huren is huur-afstandsbediening / H0010",
      f"got {(ab.get('productHandle'), ab.get('sku'))}")
check((ab.get("koopProduct") or {}) == {"handle": "koop-afstandsbediening", "sku": "CL004"}, "Afstandsbediening Kopen is koop-afstandsbediening / CL004",
      f"got {ab.get('koopProduct')}")
check(snippet_str("zv_koop_addon_product_by_handle") ==
      "huur-video-deurbel-750:koop-video-deurbel-750|huur-afstandsbediening:koop-afstandsbediening",
      "zv_koop_addon_product_by_handle maps each hardware add-on's Huren handle to its Koop handle",
      f"got {snippet_str('zv_koop_addon_product_by_handle')!r}")
# The Koop variant comes from the handle, never a theme setting: the Afstandsbediening setting was
# never filled in (its Kopen side read 'binnenkort' for months) and is retired, so it can't go empty again.
retired_setting = "zv_koop_variant_afstandsbediening"
stale = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
         if f.is_file() and f.suffix in {".liquid", ".json", ".js"} and retired_setting in f.read_text(encoding="utf-8", errors="ignore")]
check(not stale, f"the retired {retired_setting} theme setting is gone from the theme and its schema", f"found in {stale}")
check(not re.search(r"settings\.zv_koop_variant_(videodeurbel|afstandsbediening)", "".join(
        f.read_text(encoding="utf-8", errors="ignore") for d in THEME_DIRS for f in (ROOT / d).rglob("*") if f.is_file() and f.suffix in {".liquid", ".js"})),
      "no theme file reads a Koop setting for a hardware add-on")
# Koop monthly service-fee products ride with their package's Koop line (2026-11-02,
# docs/koop-maandelijks-product-sync-2026-11-02.md; supersedes the same-day koopMaandelijks-in-
# Daarna fix, docs/koop-maandelijks-cart-2026-11-02.md). K001.1-K005.1 are real Shopify products
# (Admin API) that ride with K001-K005 exactly like A102B rides with ADC-750: no bespoke
# koopMaandelijks code should remain anywhere in the theme, since the generic rider handling
# already counts a rider's price into "Daarna" and renders its line like any other add-on.
cart_txt = (ROOT / "sections" / "zv-cart.liquid").read_text(encoding="utf-8")
ovz_koop_txt = (ROOT / "sections" / "zv-checkout-overview.liquid").read_text(encoding="utf-8")
opl_koop_txt = (ROOT / "sections" / "oplossingen.liquid").read_text(encoding="utf-8")
stale_snippet = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
                 if f.is_file() and "zv-koop-maandelijks" in f.read_text(encoding="utf-8", errors="ignore")]
check(not stale_snippet, "no theme file still references the retired zv-koop-maandelijks snippet", f"found in {stale_snippet}")
check("Hoort bij uw gekochte videodeurbel" not in cart_txt + ovz_koop_txt + opl_koop_txt,
      "the old A102B-only rider caption is gone from every template that had it")
EXPECTED_KOOP_MAANDELIJKS_RIDERS = {
    "koop-inzicht-maand": ("K001.1", "koop-inzicht", "K001"),
    "koop-zeker-maand": ("K002.1", "koop-zeker", "K002"),
    "koop-beschermd-maand": ("K003.1", "koop-beschermd", "K003"),
    "koop-alert-maand": ("K004.1", "koop-alert", "K004"),
    "koop-protect-maand": ("K005.1", "koop-protect", "K005"),
}
got_riders_by_handle = {r["productHandle"]: (r["sku"], r["ridesWith"]["handle"], r["ridesWith"]["sku"])
                        for r in gen.get("addonRiders", [])}
check(got_riders_by_handle.get("camera-abonnement-videodeurbel-1200-clips") == ("A102B", "koop-video-deurbel-750", "ADC-750"),
      "A102B still rides with ADC-750, unaffected by the new riders")
for handle, exp in EXPECTED_KOOP_MAANDELIJKS_RIDERS.items():
    check(got_riders_by_handle.get(handle) == exp, f"{handle} rides with its package's own Koop product",
          f"got {got_riders_by_handle.get(handle)}")
exp_rider_by_lead = "|".join(
    ["koop-video-deurbel-750:camera-abonnement-videodeurbel-1200-clips"]
    + [f"{lead}:{handle}" for handle, (_, lead, _) in EXPECTED_KOOP_MAANDELIJKS_RIDERS.items()])
check(snippet_str("zv_addon_rider_by_lead") == exp_rider_by_lead,
      "zv_addon_rider_by_lead includes all 6 lead:rider pairs, in config order",
      f"got {snippet_str('zv_addon_rider_by_lead')!r}")
# Oplossingen's handle budget (2026-11-02): the page is at Shopify's 20-unique-handle cap, so it renders
# zv-addon-riders with a narrowed map holding only the add-on-level pair (A102B/ADC-750), never the 5
# package-level pairs. With the full map those 10 extra lookups starve the package loop and every
# package card goes blank. /cart and Overzicht keep the full map (rule 7 adds the "(maand)" riders).
opl_rider_map = snippet_str("zv_addon_rider_by_lead_oplossingen")
check(opl_rider_map == "koop-video-deurbel-750:camera-abonnement-videodeurbel-1200-clips",
      "zv_addon_rider_by_lead_oplossingen is exactly the A102B/ADC-750 pair", f"got {opl_rider_map!r}")
for handle, (_, lead, _) in EXPECTED_KOOP_MAANDELIJKS_RIDERS.items():
    check(f"{lead}:{handle}" not in opl_rider_map.split("|"),
          f"zv_addon_rider_by_lead_oplossingen excludes the package-level pair {lead}:{handle}")
opl_riders_src = (ROOT / "sections" / "oplossingen.liquid").read_text(encoding="utf-8")
check("render 'zv-addon-riders', map: zv_addon_rider_by_lead_oplossingen" in opl_riders_src
      and not re.search(r"render 'zv-addon-riders', map: zv_addon_rider_by_lead(?!\w)", opl_riders_src),
      "sections/oplossingen.liquid renders zv-addon-riders with the narrowed map, not the full one")
for tpl in ("zv-cart.liquid", "zv-checkout-overview.liquid"):
    check(re.search(r"render 'zv-addon-riders', map: zv_addon_rider_by_lead(?!\w)",
                    (ROOT / "sections" / tpl).read_text(encoding="utf-8")) is not None,
          f"sections/{tpl} still renders zv-addon-riders with the full map (rule 7 needs the package-level pairs)")
# Lead by handle (2026-11-02): /cart and Overzicht looked up all 12 handles of the 6 pairs and ran out of
# the 20-handle budget on the 5 package leads; a failed lookup kept the previous pair's lead (ADC-750), so
# any Videodeurbel got all 5 "(maand)" riders and a Koop package never got its own. The lead side now
# needs no lookup: zv-addon-riders emits the lead HANDLE (lead_by: 'handle') and rule 7 / Overzicht match
# the cart line's own handle. Oplossingen keeps the variant-id default its ADDON_RIDERS matches on.
rid_snip = (ROOT / "snippets" / "zv-addon-riders.liquid").read_text(encoding="utf-8")
check("lead_by != 'handle'" in rid_snip and "all_products[ar_kvp[0]]" in rid_snip.split("lead_by != 'handle'", 1)[1].split("endif", 1)[0],
      "zv-addon-riders looks the lead up only when lead_by is not 'handle'")
check("assign ar_lead = nil" in rid_snip and "assign ar_rider = nil" in rid_snip,
      "zv-addon-riders resets ar_lead/ar_rider each pair (a failed lookup must not keep the previous pair's value)")
for tpl in ("zv-cart.liquid", "zv-checkout-overview.liquid"):
    check(re.search(r"render 'zv-addon-riders', map: zv_addon_rider_by_lead, lead_by: 'handle'", (ROOT / "sections" / tpl).read_text(encoding="utf-8")) is not None,
          f"sections/{tpl} renders zv-addon-riders with lead_by: 'handle'")
check("lead_by" not in opl_riders_src, "sections/oplossingen.liquid still takes the variant-id lead (its ADDON_RIDERS matches variant ids)")
guard_src = (ROOT / "snippets" / "zv-cart-guard.liquid").read_text(encoding="utf-8")
check("it.handle === rd.lead" in guard_src and "variant_id) === rd.lead" not in guard_src,
      "zv-cart-guard rule 7 matches a lead line by handle, not variant id")
ovz_riders_src = (ROOT / "sections" / "zv-checkout-overview.liquid").read_text(encoding="utf-8")
# Liquid line items have no `handle` (only the Cart AJAX JSON does): it is item.product.handle here.
check("if item.product.handle == rpp[0]" in ovz_riders_src and "r_vid == rpp[0]" not in ovz_riders_src
      and "item.handle == rpp[0]" not in ovz_riders_src,
      "Overzicht's rider gate matches a lead line by item.product.handle, not variant id")
# Every package's own koopProduct (the lead) is a real, resolvable rider lead; none of the 5
# riders is also a one-time hardware koop_addon or carries Ontzorgpakket/koopEenmalig fields
# (the same guard A102B gets below, applied to all 5).
cfg_addon_by_handle = {a["productHandle"]: a for a in cfg.get("addonNames", [])}
for handle in EXPECTED_KOOP_MAANDELIJKS_RIDERS:
    entry = cfg_addon_by_handle.get(handle) or {}
    check(not {"koopEenmalig", "finderKeys", "koopProduct"} & set(entry),
          f"{handle} is no checkbox, koop row or Ontzorgpakket", f"keys {sorted(entry)}")
    check(entry.get("cartQuantity") == 1,
          f"{handle}'s cartQuantity is the stale reference value 1 (the theme syncs PKG_QTY)")
# 'koop-maandelijks' (2026-11-02): a narrower zv-package-handles line than 'rider' - exactly the 5
# package-service riders, never the camera-subscription one, so the theme can show accurate copy
# for a monthly service fee without reusing A102B's camera benefit text. See
# docs/koop-maandelijks-product-sync-2026-11-02.md.
kmblk = ph_text.split("when 'koop-maandelijks'", 1)[1].split("when '", 1)[0] if "when 'koop-maandelijks'" in ph_text else ""
exp_km_handles = "|".join(sorted(EXPECTED_KOOP_MAANDELIJKS_RIDERS, key=list(EXPECTED_KOOP_MAANDELIJKS_RIDERS).index))
exp_km_skus = "|".join(EXPECTED_KOOP_MAANDELIJKS_RIDERS[h][0] for h in EXPECTED_KOOP_MAANDELIJKS_RIDERS)
check(f"echo '{exp_km_handles}'" in kmblk and f"echo '{exp_km_skus}'" in kmblk,
      "zv-package-handles.liquid 'koop-maandelijks' lists exactly the 5 package-service riders, never A102B",
      f"block: {kmblk!r}")
check("camera-abonnement-videodeurbel-1200-clips" not in kmblk,
      "the camera-subscription rider is not in the 'koop-maandelijks' line")
# Regression guard: the copy fix itself. Each template that shows rider copy must check the
# narrower koop-maandelijks list BEFORE the generic rider list, so a package-service rider never
# falls through to the camera-subscription rider's benefit text.
cart_txt_km = (ROOT / "sections" / "zv-cart.liquid").read_text(encoding="utf-8")
ovz_txt_km = (ROOT / "sections" / "zv-checkout-overview.liquid").read_text(encoding="utf-8")
hidden_txt_km = (ROOT / "snippets" / "zv-hidden-cart-lines.liquid").read_text(encoding="utf-8")
check("zv_koop_maandelijks_variant_id_list" in cart_txt_km and cart_txt_km.index("zv_koop_maandelijks_variant_id_list contains item_vid") < cart_txt_km.index("is_rider -%}<div"),
      "zv-cart.liquid checks the koop-maandelijks list before the generic rider check")
check("zv_koop_maandelijks_variant_id_list" in ovz_txt_km and ovz_txt_km.index("zv_koop_maandelijks_variant_id_list contains item_vid") < ovz_txt_km.rindex("zv_rider_variant_id_list contains item_vid"),
      "zv-checkout-overview.liquid checks the koop-maandelijks list before the generic rider check")
check("zv_koop_maandelijks_variant_id_list" in hidden_txt_km,
      "zv-hidden-cart-lines.liquid resolves zv_koop_maandelijks_variant_id_list for /cart")

print("\n16. Ontzorgpakket per package (Thijs, 2026-10-27)")
# One Shopify product per package, picked by finder_key; Vista and Veilig Onderweg get none.
EXPECTED_ONTZORG = {"aware": ("maandelijks-ontzorg-inzicht-oh", "MOIOH"),
                    "aware_plus": ("maandelijks-ontzorg-zeker-oh", "MOZOH"),
                    "care": ("maandelijks-onderhoud-alarmsysteem", "OHC012"),
                    "secure": ("maandelijks-ontzorg-alert-oh", "MOAOH"),
                    "guard": ("maandelijks-onderhoud-alarmsysteem", "OHC012")}
got_onz = {fk: (a["productHandle"], a["sku"]) for a in gen.get("ontzorg", []) for fk in a["finderKeys"]}
check(got_onz == EXPECTED_ONTZORG, "Ontzorgpakket: Inzicht MOIOH, Zeker MOZOH, Beschermd/Protect OHC012, Alert MOAOH", f"got {got_onz}")
for fk in ("secure_plus", "liogo_solo", "liogo_guard"):
    check(fk not in got_onz, f"{fk} has no Ontzorgpakket")
check(snippet_str("zv_ontzorg_handle_by_fk") == "|".join(f"{fk}:{h}" for fk, (h, _) in got_onz.items()),
      "zv_ontzorg_handle_by_fk matches the generated mapping", f"got {snippet_str('zv_ontzorg_handle_by_fk')!r}")
# The archived duplicate (ontzorgpakket-inzicht, also SKU MOIOH, EUR 5,95) must never be looked up.
stale = [f.relative_to(ROOT).as_posix() for d in ("sections", "snippets", "layout", "templates", "assets")
         for f in (ROOT / d).rglob("*") if f.is_file() and "'ontzorgpakket-inzicht'" in f.read_text(encoding="utf-8", errors="ignore")]
check(not stale, "no theme file looks up the archived ontzorgpakket-inzicht product", f"found in {stale}")

print("\n17. A102B camera subscription rides with a bought Videodeurbel (2026-10-27)")
# camera-abonnement-videodeurbel-1200-clips / A102B (EUR 3,50/mnd, Admin API 2026-10-27): one line
# whenever the cart holds a koop-video-deurbel-750 / ADC-750 line, none otherwise. Since 2026-10-28 it
# syncs at PKG_QTY like Ontzorgpakket (was flat quantity 1), and like it is in the "Eerste 3 maanden"
# discount (see its addonNames note; the scope lives in Admin, nothing here checks it).
# cartQuantity: 1 is a stale reference value.
a102b = next((a for a in cfg.get("addonNames", []) if a.get("sku") == "A102B"), {})
check(a102b.get("productHandle") == "camera-abonnement-videodeurbel-1200-clips",
      "A102B is camera-abonnement-videodeurbel-1200-clips", f"got {a102b.get('productHandle')!r}")
check(a102b.get("ridesWith") == {"handle": "koop-video-deurbel-750", "sku": "ADC-750"}
      and a102b.get("ridesWith") == (vd.get("koopProduct") or {}),
      "A102B rides with the Videodeurbel's Koop product, ADC-750", f"got {a102b.get('ridesWith')}")
check(a102b.get("cartQuantity") == 1, "A102B's cartQuantity stays the stale reference value 1 (the theme syncs PKG_QTY)", f"got {a102b.get('cartQuantity')}")
# The theme side of the 2026-10-28 reversal: all three writers use the package quantity, never a flat 1.
opl = (ROOT / "sections" / "oplossingen.liquid").read_text(encoding="utf-8")
grd = (ROOT / "snippets" / "zv-cart-guard.liquid").read_text(encoding="utf-8")
ovz = (ROOT / "sections" / "zv-checkout-overview.liquid").read_text(encoding="utf-8")
check("=== lead; }) ? (PKG_QTY || 1) : 0)" in opl, "syncAddonLines() syncs the A102B rider at PKG_QTY")
check("riderTarget = hasLead ? PKG_QTY : 0" in grd, "cart guard rule 7 keeps the A102B rider at pkg_qty")
check("r_rider_qty != r_rider_target" in ovz and "assign r_rider_target = zv_promo_package_qty" in ovz,
      "Overzicht's rider gate expects pkg_qty")
check("isKoop ? 1 : (PKG_QTY || 1)" in opl, "Huren Videodeurbel/Afstandsbediening sync at PKG_QTY, Koop at 1")
check(not {"koopEenmalig", "finderKeys", "koopProduct"} & set(a102b), "A102B is no checkbox, koop row or Ontzorgpakket",
      f"keys {sorted(a102b)}")
check("ODOO_ADDON_BILLING" in (a102b.get("note") or "") and "ODOO_ADDON_BILLING" in {u["id"] for u in cfg["unresolved"]},
      "A102B's note names the open Odoo billing question, and the config tracks it")
got_riders = [(r["productHandle"], r["sku"], r["ridesWith"]["handle"], r["cartQuantity"]) for r in gen.get("addonRiders", [])]
check(("camera-abonnement-videodeurbel-1200-clips", "A102B", "koop-video-deurbel-750", 1) in got_riders,
      "generated addonRiders includes A102B with ADC-750 (reference cartQuantity 1)", f"got {got_riders}")
check("koop-video-deurbel-750:camera-abonnement-videodeurbel-1200-clips" in snippet_str("zv_addon_rider_by_lead"),
      "zv_addon_rider_by_lead maps ADC-750's handle to A102B's", f"got {snippet_str('zv_addon_rider_by_lead')!r}")
rblk = ph_text.split("when 'rider'", 1)[1].split("when '", 1)[0] if "when 'rider'" in ph_text else ""
check("camera-abonnement-videodeurbel-1200-clips" in rblk and "A102B" in rblk,
      "zv-package-handles.liquid 'rider' lists A102B among possibly several riders")
names = json.loads(re.search(r'id="zv-item-names">(.*)</script>',
                             (ROOT / "snippets" / "zv-item-names.liquid").read_text(encoding="utf-8")).group(1))
check(names.get("camera-abonnement-videodeurbel-1200-clips") == a102b.get("name"),
      "A102B shows its config name, never the Shopify title", f"got {names.get('camera-abonnement-videodeurbel-1200-clips')!r}")
# Like the Woning products, the theme reads A102B only through the generated snippets.
for needle in ("A102B", "camera-abonnement-videodeurbel-1200-clips"):
    hits = [str(f.relative_to(ROOT)) for d in THEME_DIRS for f in (ROOT / d).rglob("*")
            if f.is_file() and f.suffix in {".liquid", ".json", ".css", ".js"}
            and f.name not in GENERATED_THEME_FILES and needle in f.read_text(encoding="utf-8", errors="ignore")]
    check(not hits, f"no theme file hardcodes {needle}", f"found in {hits}")

print("\n18. Offertewizard components: handle + SKU only, and /cart and Overzicht group them (2026-12-23)")
# Which product each wizard answer adds. Read live via the Admin API on 2026-12-23; a product swap in
# Admin/Odoo needs this table and pricing.config.json updated together.
WIZARD_COMPONENTS = {
    "magneetcontact": ("huur-magneetcontact-dc-23", "H0001", "koop-magneetcontact", "CL001"),
    "pir": ("huur-pir-bewegingsdetector", "H0003", "koop-pir-bewegingsdetector", "CL002"),
    "foto_pir": ("huur-huisdier-fotopir-bewegingsmelder", "H0004A", "koop-huisdier-fotopir-bewegingsmelder", "C00H01"),
    "rookmelder": ("huur-rookmelder", "H0011", "koop-rookmelder", "CL005"),
    "glasbreukmelder": ("huur-glasbreukmelder", "H002", None, None),
    "videodeurbel_bedraad": ("huur-video-deurbel-750", "H750", "koop-video-deurbel-750", "ADC-750"),
    "videodeurbel_accu": ("huur-video-deurbel-780-accu", "H780", "koop-video-deurbel-780", "ADC-780"),
    "buitencamera_wifi": ("huur-buitencamera-wifi", "HV04A", "koop-730-buitencamera-met-spotlight", "ADC-730"),
    "buitencamera_dome": ("huur-dome-camera", "H067", "koop-buitencamera-bedraad-dome-826", "ADC826"),
    "buitencamera_floodlight": ("huur-729-wifi-camera-floodlight-mickey", "H729", "koop-729-wifi-camera-floodlight-mickey", "ADC-MM"),
    "binnencamera": ("huur-binnencamera", "H515", "koop-binnencamera-516", "ADC-516"),
}
wiz = (cfg.get("wizardComponents") or {}).get("items", [])
got_wiz = {c["id"]: (c["huur"]["handle"], c["huur"]["sku"], (c["koop"] or {}).get("handle"), (c["koop"] or {}).get("sku")) for c in wiz}
check(got_wiz == WIZARD_COMPONENTS, "wizardComponents maps every answer to the pinned Huren/Kopen product", f"got {got_wiz}")
check(gen.get("wizardComponents") == wiz, "the generated config carries the same components")
# H750/ADC-750 are add-ons already grouped and counted by variant id: in the lists they would count twice.
for mode, idx in (("huur", 0), ("koop", 2)):
    want = [t[idx] for k, t in WIZARD_COMPONENTS.items() if t[idx] and k != "videodeurbel_bedraad"]
    got = snippet_str(f"zv_component_{mode}_handles").split("|")
    check(got == want, f"zv_component_{mode}_handles lists the {mode} components without the Videodeurbel 750", f"got {got}")
crt = (ROOT / "sections" / "zv-cart.liquid").read_text(encoding="utf-8")
for name, src in (("/cart", crt), ("Overzicht", ovz)):
    check("component_huur_handles: zv_component_huur_handles" in src, f"{name} groups rented components under Huren")
    check(re.search(r"or component_huur_list contains item_handle_key[^\n]*\n[^\n]*addon_month_cents", src) is not None,
          f"{name} counts rented components in 'Daarna'")
wiz_js = (ROOT / "assets" / "zv-offerte-wizard.js").read_text(encoding="utf-8")
wiz_sec = (ROOT / "sections" / "zelf-samenstellen-wizard.liquid").read_text(encoding="utf-8")
hits = sorted({s for t in WIZARD_COMPONENTS.values() for s in t if s and (s in wiz_js or s in wiz_sec)})
check(not hits, "the wizard names no component handle or SKU itself", f"found {hits}")
used = set(re.findall(r'name="extra" value="([a-z_]+)"', wiz_sec)) | set(re.findall(r'"value": "(buitencamera_[a-z]+)"', wiz_sec))
check(used and used <= set(WIZARD_COMPONENTS), "every product answer in the wizard is a known component", f"unknown {sorted(used - set(WIZARD_COMPONENTS))}")

print("\n" + "=" * 60)
if failures:
    print(f"FAILED: {len(failures)} check(s)")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print(f"All checks passed. {len(priced)} purchasable packages verified.")
sys.exit(0)
