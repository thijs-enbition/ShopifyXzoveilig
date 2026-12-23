/* Zo Veilig offertewizard (/pages/zelf-samenstellen, 2026-12-23): Mijn Thuis (route A) en Langer Thuis
   (route B) achter één startvraag. Vragen en rekenregels: Levi's twee beslisbomen.

   Stap 0 vraagt e-mailadres en telefoonnummer; die en de antwoorden blijven in de browser tot de uitkomst.
   Pas daar gaat er iets weg: "Wij nemen contact met u op" = één lead naar Odoo met de gegevens en alle
   antwoorden (sendLead), "Ook meteen kopen" = Cart API en /cart, met de antwoorden als cart-attribuut. Groot project, sensoren zonder alarm of
   een product dat niet online te bestellen is: /pages/contact, vooringevuld.
   Uitleg, aannames en open punten: docs/offertewizard-mijnthuis-langerthuis-2026-12-23.md.

   Producten (handle + SKU), pakketten, prepaid-aantal en regels die meeliften komen uit #zv-pricing-config
   (pricing.config.json). Prijzen, variant-id's en beschikbaarheid worden live gelezen uit
   /products/<handle>.js: geen all_products, want dat stopt bij 20 handles per pagina. */
(function () {
  'use strict';
  var root = document.querySelector('[data-zv-wizard]');
  if (!root) return;

  /* ---- Makkelijk aan te passen ---- */
  // Groot project: meer dan dit aantal gaat naar contact in plaats van de winkelwagen.
  var MAX_VIDEO = 4;      // videodeurbel + buitencamera's + binnencamera's
  var MAX_CONTACTS = 10;  // magneetcontacten in totaal, inclusief die in het basispakket
  // Zit in het basispakket (Mijn Thuis Protect), dus telt niet als losse regel.
  // TODO(Levi/Robi): hoort bij de aanname "basispakket = Protect" (sectie-instelling mt_base_package).
  var BASE_CONTACTS = 2;
  // Twee cart-attributen, die Shopify op de order zet. Geen van beide wordt door het thema getoond.
  // TODO(Robi): controleren of de Odoo-ordersync deze order-attributes overneemt in de sale-ordernotitie.
  //  - _offerte_intern: korte notities voor het nabelgesprek. Leesbaar in /cart.js, dus neutraal houden.
  //  - __offerte_antwoorden: alle vragen en antwoorden. "__" houdt het uit /cart.js en Liquid, maar NIET uit
  //    de gegevens die Shopify op elke pagina aan de web pixels (Meta, Google) aanbiedt (gemeten 2026-12-23).
  var INTERNAL_ATTR = '_offerte_intern';
  var ANSWERS_ATTR = '__offerte_antwoorden';
  // Vragen die niet in het cart-attribuut mogen (data-name). L3 gaat over gezondheid (besluit Thijs,
  // 2026-12-23). De lead en het contactformulier bevatten wel alle antwoorden.
  var CART_OMIT = ['l3'];
  var INTERNAL_CLIMAX = 'climax voorleggen';        // L1 = voor mijzelf
  var INTERNAL_SUITABLE = 'geschiktheid bespreken'; // L2 = woont niet alleen

  // TODO(Robi): Odoo moet deze twee lead_types kennen (tot 2026-12-23 stuurde de wizard contact_page).
  var LEAD_TYPE = { 'mijn-thuis': 'offertewizard-mijnthuis', 'langer-thuis': 'offertewizard-langerthuis' };
  var EMAIL_KEY = 'zvOfferteEmail', EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  // Telefoon: lichte controle. Cijfers, spaties, een + vooraan en - ( ) . / als scheiding, met 9 t/m 15 cijfers
  // (9 = Belgisch vast nummer, 10 = Nederlands, 15 = internationaal maximum).
  var PHONE_KEY = 'zvOfferteTelefoon', PHONE_RE = /^\+?[\d\s().\/-]+$/;
  function phoneOk(val) { var d = val.replace(/\D/g, '').length; return PHONE_RE.test(val) && d >= 9 && d <= 15; }

  var BRON = 'Offertewizard';             // regel-eigenschap op het pakket, zoals elke andere add-flow
  var MARK = '_bron', MARK_VALUE = 'offertewizard'; // op losse producten (die hebben geen pakketgegevens)
  var KOOP_SUFFIX = ' (koop)';            // zelfde schrijfwijze als sections/oplossingen.liquid
  var CLIMAX_ONLY = ['magneetcontact', 'pir', 'foto_pir', 'rookmelder', 'glasbreukmelder']; // werken niet zonder alarmcentrale
  var OUTDOOR = ['buitencamera_wifi', 'buitencamera_dome', 'buitencamera_floodlight'];
  var BELL_WIRED = 'videodeurbel_bedraad', BELL_BATTERY = 'videodeurbel_accu';
  var SOLUTION = { 'mijn-thuis': 'Mijn Thuis', 'langer-thuis': 'Langer Thuis' };

  var CFG = {};
  try { CFG = JSON.parse(document.getElementById('zv-pricing-config').textContent); } catch (e) { /* blijft leeg: alles gaat dan naar contact */ }
  var PKG_QTY = (CFG.promo && CFG.promo.packageCartQuantity) || 0;
  var COMPONENTS = {};
  ((CFG.wizardComponents) || []).forEach(function (c) { COMPONENTS[c.id] = c; });
  var PACKAGES = {};
  (CFG.packages || []).forEach(function (p) { if (p.finderKey) PACKAGES[p.finderKey] = p; });
  var WONING = CFG.woning || { options: [], products: [] };
  var RIDERS = CFG.addonRiders || [];

  function $(id) { return root.querySelector('#' + id); }
  var form = $('zvwForm'), bar = $('zvwBar'), count = $('zvwCount'), err = $('zvwErr');
  var nav = $('zvwNav'), back = $('zvwBack'), next = $('zvwNext'), stepNotes = $('zvwStepNotes');
  var result = $('zvwResult'), modeEl = $('zvwMode'), itemsEl = $('zvwItems'), priceEl = $('zvwPrice');
  var notesEl = $('zvwNotes'), leadEl = $('zvwLead'), cartErr = $('zvwCartErr'), cartBtn = $('zvwCart'), edit = $('zvwEdit');
  var mailStep = $('zvwMailStep'), mailInput = $('zvwMail'), mailErr = $('zvwMailErr'), telInput = $('zvwTel'), telErr = $('zvwTelErr');
  var askEl = $('zvwAsk'), askForm = $('zvwAskForm'), askOk = $('zvwAskOk'), askErr = $('zvwAskErr'), consent = $('zvwConsent');
  var sendBtn = $('zvwSend'), buyBtn = $('zvwBuy'), buyEl = $('zvwBuyPanel');
  var steps = Array.prototype.slice.call(form.querySelectorAll('.zvw-step'));
  var gateStep = steps[0], curEl = gateStep, gate = null;

  /* ---- Antwoorden ---- */
  function checked(name) { return Array.prototype.slice.call(form.querySelectorAll('input[name="' + name + '"]:checked')); }
  function multi(name) { return checked(name).map(function (e) { return e.value; }); }
  function v(name) { return multi(name)[0] || null; }
  function n(name) { return parseInt(v(name), 10) || 0; }   // "6plus" telt als 6
  function alarmOn() { return gate === 'mijn-thuis' && (v('route') === 'alarm' || v('route') === 'beide'); }
  function cameraOn() { return gate === 'mijn-thuis' && (v('route') === 'camera' || v('route') === 'beide'); }

  function applicable(step) {
    switch (step.getAttribute('data-name')) {
      case 'gate': return false;
      case 'route': case 'extra': return gate === 'mijn-thuis';
      case 'a1': case 'a2': case 'a3': case 'a5': return alarmOn();
      case 'a2b': return alarmOn() && n('a2') === 1;
      case 'a4yes': return alarmOn() && n('a1') >= 2;
      case 'a4count': return alarmOn() && n('a1') >= 2 && v('a4yes') === 'ja';
      case 'c1': case 'c2': return cameraOn();
      case 'c1b': return cameraOn() && v('c1') === 'ja';
      default: return gate === 'langer-thuis';   // l1 t/m l4
    }
  }
  function visibleSteps() { return steps.filter(applicable); }
  function answered(step) { return step.hasAttribute('data-optional') || checked(step.getAttribute('data-name')).length > 0; }

  /* ---- Beslisbomen -> samenstelling ---- */
  function compute() {
    var out = { gate: gate, fk: null, floors: 0, parts: [], internal: [], capped: false, big: false, needsAlarm: false };
    var byId = {};
    function add(id, qty) {
      if (!(qty > 0)) return;
      if (!byId[id]) { byId[id] = { id: id, qty: 0 }; out.parts.push(byId[id]); }
      byId[id].qty += qty;
    }
    if (gate === 'langer-thuis') {
      var l3 = multi('l3');
      out.fk = (l3.indexOf('nachten') !== -1 || l3.indexOf('eten') !== -1) ? 'aware_plus' : 'aware';
      out.floors = Math.max(n('l4') - 1, 0);
      if (v('l1') === 'mijzelf') out.internal.push(INTERNAL_CLIMAX);
      if (v('l2') === 'nee') out.internal.push(INTERNAL_SUITABLE);
      return out;
    }
    if (alarmOn()) {
      var layers = n('a1');
      out.fk = root.getAttribute('data-base-fk');
      add('magneetcontact', Math.max(n('a2') - BASE_CONTACTS, 0) + n('a3') + (layers >= 2 && v('a4yes') === 'ja' ? n('a4count') : 0));
      if (layers >= 2) add('pir', 1);                          // overloop
      if (v('a5') === 'ja') add('rookmelder', layers - 1);     // één per verdieping, de eerste zit in het pakket
    }
    if (cameraOn()) {
      if (v('c1') === 'ja') add(v('c1b') === 'bedraad' ? BELL_WIRED : BELL_BATTERY, 1);
      add(root.getAttribute('data-outdoor-camera'), n('c2'));
    }
    multi('extra').forEach(function (id) { add(id, 1); });

    var video = 0, contacts = out.fk ? BASE_CONTACTS : 0;
    out.parts.forEach(function (p) {
      if (isVideo(p.id)) video += p.qty;
      if (p.id === 'magneetcontact') contacts += p.qty;
      if (!out.fk && CLIMAX_ONLY.indexOf(p.id) !== -1) out.needsAlarm = true;
    });
    out.big = video > MAX_VIDEO || contacts > MAX_CONTACTS;
    out.capped = visibleSteps().some(function (s) { return v(s.getAttribute('data-name')) === '6plus'; });
    return out;
  }
  function isVideo(id) { return CLIMAX_ONLY.indexOf(id) === -1; }

  /* ---- Notities ---- */
  function noteTexts() {
    if (gate === 'langer-thuis') return ['De sensoren werken via wifi (2,4 GHz). Twijfelt u of de woning wifi heeft? Wij denken graag mee.'];
    if (gate !== 'mijn-thuis') return [];
    var parts = compute().parts, list = [], outdoor = 0;
    parts.forEach(function (p) { if (OUTDOOR.indexOf(p.id) !== -1) outdoor += p.qty; });
    if (cameraOn() || parts.some(function (p) { return isVideo(p.id); })) {
      list.push('Voor camera\'s en een videodeurbel is een stabiel wifinetwerk nodig. Twijfelt u over het bereik? Wij denken graag mee.');
    }
    if (outdoor) {
      list.push((outdoor === 1 ? 'Voor de buitencamera' : 'Voor elk van de ' + outdoor + ' buitencamera\'s') + ' is een vrij stopcontact in de buurt nodig (binnen ongeveer 2 meter). Is dat er niet? Wij denken graag mee.');
    }
    // Alleen bij de bedrade deurbel: de accudeurbel werkt niet op een bestaande bedrade gong (camera-hardware.liquid).
    if (parts.some(function (p) { return p.id === BELL_WIRED; })) list.push('Uw bestaande gong kan meestal hergebruikt worden.');
    return list;
  }
  function paintNotes(el, texts) {
    var html = texts.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('');
    if (el.innerHTML !== html) el.innerHTML = html;
    el.hidden = !texts.length;
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function money(cents) { return (cents / 100).toLocaleString('nl-NL', { style: 'currency', currency: 'EUR' }); }

  /* ---- Stappen ---- */
  function clearMissing() {
    err.hidden = true;
    steps.forEach(function (s) { s.classList.remove('is-missing'); });
  }
  function missing(step, text) { step.classList.add('is-missing'); err.textContent = text; err.hidden = false; }

  function show(stepEl, moveFocus) {
    var vis = visibleSteps(), i = vis.indexOf(stepEl);
    if (i < 0) stepEl = gateStep;
    curEl = stepEl;
    result.hidden = mailStep.hidden = true;
    form.hidden = false;
    steps.forEach(function (s) { s.hidden = s !== stepEl; });
    var onGate = stepEl === gateStep;
    nav.hidden = false;
    next.hidden = count.hidden = onGate;
    bar.style.width = onGate ? '8%' : ((i + 1) / (vis.length + 1) * 100) + '%';
    count.textContent = onGate ? '' : 'Vraag ' + (i + 1) + ' van ' + vis.length;
    next.textContent = i === vis.length - 1 && !onGate ? 'Toon mijn samenstelling' : 'Volgende';
    form.querySelectorAll('[data-zvw-gate]').forEach(function (b) { b.classList.toggle('is-on', b.getAttribute('data-zvw-gate') === gate); });
    var lg = stepEl.querySelector('legend'), who = v('l1');
    if (who && lg.hasAttribute('data-text-' + who)) lg.textContent = lg.getAttribute('data-text-' + who);
    paintNotes(stepNotes, onGate ? [] : noteTexts());
    clearMissing();
    if (moveFocus) { lg.focus({ preventScroll: true }); toTop(); }
  }
  function toTop() {
    if (root.getBoundingClientRect().top >= 0) return;
    var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    root.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
  }

  /* ---- Stap 0: e-mailadres en telefoonnummer (alleen in deze browser bewaard) ---- */
  var email = '', phone = '', mailFromResult = false;
  try {
    email = window.sessionStorage.getItem(EMAIL_KEY) || '';
    phone = window.sessionStorage.getItem(PHONE_KEY) || '';
  } catch (x) { /* dan alleen in het geheugen */ }
  mailInput.value = email;
  telInput.value = phone;
  function mark(input, errEl, ok) {
    errEl.hidden = ok;
    if (ok) input.removeAttribute('aria-invalid'); else input.setAttribute('aria-invalid', 'true');
    return ok;
  }
  function showMail(moveFocus) {
    form.hidden = result.hidden = count.hidden = true;
    mark(mailInput, mailErr, true);
    mark(telInput, telErr, true);
    mailStep.hidden = false;
    bar.style.width = '4%';
    if (moveFocus) { $('zvwMailH').focus({ preventScroll: true }); toTop(); }
  }
  function mailDone() {
    var mail = mailInput.value.trim(), tel = telInput.value.trim();
    var mailGood = mark(mailInput, mailErr, EMAIL_RE.test(mail)), telGood = mark(telInput, telErr, phoneOk(tel));
    if (!mailGood || !telGood) { (mailGood ? telInput : mailInput).focus(); return; }
    email = mail;
    phone = tel;
    try {
      window.sessionStorage.setItem(EMAIL_KEY, email);
      window.sessionStorage.setItem(PHONE_KEY, phone);
    } catch (x) { /* blijft in het geheugen */ }
    if (mailFromResult) { mailFromResult = false; showResult(); } else show(gateStep, true);
  }
  $('zvwMailNext').addEventListener('click', mailDone);
  [[mailInput, mailErr], [telInput, telErr]].forEach(function (f) {
    f[0].addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); mailDone(); } });
    f[0].addEventListener('input', function () { mark(f[0], f[1], true); });
  });

  form.addEventListener('click', function (e) {
    var card = e.target.closest('[data-zvw-gate]');
    if (!card) return;
    gate = card.getAttribute('data-zvw-gate');
    show(visibleSteps()[0], true);
  });
  form.addEventListener('change', function (e) {
    clearMissing();
    // "Geen van beide" sluit de andere twee uit, en andersom.
    if (e.target.name === 'l3' && e.target.checked) {
      form.querySelectorAll('input[name="l3"]').forEach(function (o) {
        if (o !== e.target && (o.value === 'geen' || e.target.value === 'geen')) o.checked = false;
      });
    }
    var vis = visibleSteps(), i = vis.indexOf(curEl);
    count.textContent = 'Vraag ' + (i + 1) + ' van ' + vis.length;   // een antwoord kan vragen toevoegen of weghalen
    next.textContent = i === vis.length - 1 ? 'Toon mijn samenstelling' : 'Volgende';
    paintNotes(stepNotes, noteTexts());
  });
  back.addEventListener('click', function () {
    if (curEl === gateStep) { showMail(true); return; }
    var vis = visibleSteps(), i = vis.indexOf(curEl);
    show(i > 0 ? vis[i - 1] : gateStep, true);
  });
  edit.addEventListener('click', function () { show(visibleSteps().slice(-1)[0], true); });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (curEl === gateStep) return;
    if (!answered(curEl)) {
      missing(curEl, curEl.querySelector('input[type="checkbox"]') ? 'Kies minstens één optie.' : 'Kies een antwoord om verder te gaan.');
      curEl.querySelector('input').focus();
      return;
    }
    var vis = visibleSteps(), i = vis.indexOf(curEl);
    if (i < vis.length - 1) { show(vis[i + 1], true); return; }
    // Na teruggaan kan een eerdere vraag erbij gekomen zijn die nog open staat.
    var open = vis.filter(function (s) { return !answered(s); })[0];
    if (open) { show(open, true); missing(open, 'Beantwoord eerst deze vraag.'); return; }
    showResult();
  });

  /* ---- Producten live opzoeken ---- */
  // { id, price } als het product online te bestellen is, null als het niet bestaat, een andere SKU heeft
  // of niet leverbaar is. Een netwerkfout of 429/5xx is geen antwoord: die gooit, en wordt niet bewaard.
  var found = {};
  function lookup(prod) {
    if (!prod || !prod.handle) return Promise.resolve(null);
    if (!found[prod.handle]) {
      found[prod.handle] = window.fetch('/products/' + encodeURIComponent(prod.handle) + '.js').then(function (r) {
        if (r.status === 404) return null;
        if (!r.ok) throw new Error('product ' + r.status);
        return r.json().then(function (p) {
          var vr = p && p.variants && p.variants[0];
          return vr && vr.sku === prod.sku && vr.available ? { id: String(vr.id), price: vr.price } : null;
        });
      });
      found[prod.handle].catch(function () { delete found[prod.handle]; });
    }
    return found[prod.handle];
  }
  function woningProduct(fk) {
    return (WONING.products || []).filter(function (w) { return (w.appliesToFinderKeys || []).indexOf(fk) !== -1; })[0] || null;
  }
  function woningValue(floors) {
    var o = (WONING.options || []).filter(function (x) { return x.floors === floors; })[0];
    return o ? o.value : '';
  }
  function componentProduct(id, mode) {
    var c = COMPONENTS[id];
    if (!c) return { mode: mode, prod: null };
    return mode === 'koop' && c.koop ? { mode: 'koop', prod: c.koop } : { mode: 'huur', prod: c.huur };   // zonder koop-product: alleen huur
  }

  /* De regels voor de winkelwagen in deze stand, met live variant-id en prijs. units = wat de klant ziet
     (camera's, verdiepingen), qty = wat Shopify krijgt (huur: units x de vooruitbetaalde maanden). */
  function buildPlan(c, mode) {
    var lines = [], pkg = c.fk ? PACKAGES[c.fk] : null;
    function push(role, name, prod, lineMode, units, extra) {
      lines.push(Object.assign({ role: role, name: name, prod: prod, mode: lineMode, units: units, qty: lineMode === 'huur' ? units * PKG_QTY : units }, extra || {}));
    }
    if (c.fk) {
      var pkgProd = pkg && (mode === 'koop' ? (pkg.koop && { handle: pkg.koop.productHandle, sku: pkg.koop.sku }) : { handle: pkg.productHandle, sku: pkg.sku });
      push('package', SOLUTION[c.gate] + ' ' + (pkg ? pkg.name : ''), pkgProd, mode, 1);
      if (pkg && pkg.installGroup === 'climax') push('install', CFG.activation.label, { handle: CFG.activation.productHandle, sku: CFG.activation.sku }, 'once', 1);
      if (c.floors > 0) {
        var w = woningProduct(c.fk);
        push('woning', woningValue(c.floors), w && (mode === 'koop' ? { handle: w.koopHandle, sku: w.koopSku } : { handle: w.handle, sku: w.sku }), mode, c.floors);
      }
    }
    c.parts.forEach(function (p) {
      var pick = componentProduct(p.id, mode);
      push('component', COMPONENTS[p.id] ? COMPONENTS[p.id].name : p.id, pick.prod, pick.mode, p.qty, { id: p.id, rentOnly: mode === 'koop' && pick.mode === 'huur' });
    });
    RIDERS.forEach(function (r) {
      if (lines.some(function (l) { return l.prod && l.prod.handle === r.ridesWith.handle; })) push('rider', r.name, { handle: r.productHandle, sku: r.sku }, 'huur', 1);
    });
    return Promise.all(lines.map(function (l) { return lookup(l.prod); })).then(function (hits) {
      hits.forEach(function (h, i) { lines[i].variant = h; });
      return { mode: mode, fk: c.fk, pkg: pkg, lines: lines, missing: lines.filter(function (l) { return !l.variant; }), internal: c.internal, floors: c.floors };
    });
  }

  /* ---- Uitkomst ---- */
  var current = null, plan = null, run = 0, buying = false;   // buying = "Ook meteen kopen" staat open
  function mode() { return modeEl.querySelector('input:checked').value; }

  function showResult() {
    current = compute();
    form.hidden = mailStep.hidden = true;
    result.hidden = false;
    count.hidden = true;
    bar.style.width = '100%';
    paintResult();
    $('zvwResH').focus({ preventScroll: true });
    toTop();
  }

  function paintResult() {
    var c = current, empty = !c.fk && !c.parts.length, contactOnly = c.big || c.needsAlarm;
    var canBuy = !empty && !contactOnly, m = canBuy && buying ? mode() : 'huur', mine = ++run;
    plan = null;
    cartErr.hidden = leadEl.hidden = priceEl.hidden = true;
    itemsEl.hidden = empty;
    askEl.hidden = contactOnly;
    buyBtn.hidden = !canBuy;
    buyEl.hidden = !canBuy || !buying;
    buyBtn.setAttribute('aria-expanded', String(!buyEl.hidden));
    cartBtn.hidden = false;
    cartBtn.disabled = true;
    var pkg = c.fk && PACKAGES[c.fk];
    $('zvwResLead').textContent = empty ? 'U heeft nog geen producten gekozen. Wijzig uw antwoorden, of laat ons met u meedenken.'
      : pkg ? 'Bij uw antwoorden past ' + SOLUTION[c.gate] + ' ' + pkg.name + (c.parts.length || c.floors ? ', met deze uitbreiding' + (c.parts.length > 1 ? 'en' : '') + '.' : '.')
      : 'Deze producten passen bij uw antwoorden.';
    paintItems(c, m);
    paintNotes(notesEl, empty ? [] : noteTexts().concat(c.capped ? ['Waar u "6+" koos, rekenen wij met 6. Heeft u er meer nodig? Dan passen wij de samenstelling graag met u aan.'] : []));
    paintAsk();
    if (c.big) return toLead('Dit is een groter project', 'Bij meer dan ' + MAX_VIDEO + ' videoproducten of meer dan ' + MAX_CONTACTS + ' magneetcontacten nemen wij het plan graag eerst met u door. Zo weet u zeker dat alles goed op elkaar aansluit.', 'groot project');
    if (c.needsAlarm) return toLead('Hiervoor is een alarmsysteem nodig', 'De sensoren die u koos, werken alleen samen met een alarmsysteem. Kies bij de eerste vraag "Beide", of vraag ons om advies.', 'sensoren zonder alarmsysteem');
    if (buyEl.hidden) return;

    buildPlan(c, m).then(function (p) {
      if (mine !== run) return;
      if (p.missing.length || !PKG_QTY) return soldOut(p, mine);
      plan = p;
      paintPrice(p);
      cartBtn.disabled = false;
    }, function () {
      if (mine !== run) return;
      cartErr.textContent = 'Wij konden de producten niet ophalen. Controleer uw verbinding en probeer het opnieuw.';
      cartErr.hidden = false;
      cartBtn.textContent = 'Opnieuw proberen';
      cartBtn.disabled = false;
    });
    cartBtn.textContent = 'Naar de winkelwagen';
  }

  function paintItems(c, m) {
    var rows = [], pkg = c.fk && PACKAGES[c.fk];
    if (pkg) rows.push([1, SOLUTION[c.gate] + ' ' + pkg.name, c.gate === 'mijn-thuis' ? root.getAttribute('data-base-contents') : '']);
    if (c.floors) rows.push([0, woningValue(c.floors), 'Uitbreiding van uw pakket']);
    c.parts.forEach(function (p) {
      var meta = [];
      if (m === 'koop' && COMPONENTS[p.id] && !COMPONENTS[p.id].koop) meta.push('Alleen te huur');
      if (OUTDOOR.indexOf(p.id) !== -1) meta.push(p.qty === 1 ? 'Vrij stopcontact nodig' : 'Per camera een vrij stopcontact nodig');
      rows.push([p.qty, COMPONENTS[p.id] ? COMPONENTS[p.id].name : p.id, meta.join(' · ')]);
    });
    itemsEl.innerHTML = rows.map(function (r) {
      return '<li><span class="q">' + (r[0] ? r[0] + ' ×' : '+') + '</span><span><b>' + esc(r[1]) + '</b>' + (r[2] ? '<small>' + esc(r[2]) + '</small>' : '') + '</span></li>';
    }).join('');
  }

  // Dezelfde stuksprijzen als "Normaal maandbedrag" en "Eenmalige kosten" op /cart; installatie apart benoemd.
  function paintPrice(p) {
    var month = 0, once = 0;
    p.lines.forEach(function (l) {
      if (l.role === 'install') return;
      if (l.mode === 'huur') month += l.variant.price * l.units; else once += l.variant.price * l.units;
    });
    var amounts = [];
    if (once) amounts.push(money(once) + ' eenmalig');
    if (month) amounts.push(money(month) + ' per maand');
    var small = [];
    if (month) small.push('Het maandbedrag betaalt u de eerste ' + PKG_QTY + ' maanden vooruit.');
    if (p.pkg) small.push(p.pkg.installGroup === 'climax' ? 'Exclusief eenmalige installatie door onze monteur.' : 'Exclusief installatie, die kiest u in de winkelwagen.');
    small.push('Eventuele korting en het bedrag van vandaag ziet u in de winkelwagen.');
    priceEl.innerHTML = '<b>' + esc(amounts.join(' + ')) + '</b><small>' + esc(small.join(' ')) + '</small>';
    priceEl.hidden = false;
  }

  function soldOut(p, mine) {
    var names = p.missing.map(function (l) { return l.name; }).filter(function (x, i, a) { return x && a.indexOf(x) === i; });
    var verb = p.mode === 'koop' ? 'kopen' : 'huren';
    var list = names.length > 1 ? names.slice(0, -1).join(', ') + ' en ' + names[names.length - 1] : names[0];
    toLead('Dit regelen wij graag samen met u', (list ? list + (names.length > 1 ? ' zijn' : ' is') + ' op dit moment niet online te ' + verb + '.' : 'Deze samenstelling is op dit moment niet online te bestellen.') + ' Vraag advies aan, dan maken wij de samenstelling voor u compleet.', 'niet online te ' + verb + (list ? ' (' + list + ')' : ''));
    // Kan het in de andere stand wel, zeg dat dan.
    var other = p.mode === 'koop' ? 'huur' : 'koop';
    buildPlan(current, other).then(function (o) {
      if (mine === run && !o.missing.length && PKG_QTY) $('zvwLeadP').textContent += ' ' + (other === 'huur' ? 'Huren' : 'Kopen') + ' kan wel direct online.';
    }, function () { /* geen extra zin */ });
  }

  /* ---- Antwoorden als leesbare tekst ---- */
  function question(step) {
    var lg = step.querySelector('legend').cloneNode(true), sub = lg.querySelector('.zvw-sub');
    if (sub) sub.remove();
    return lg.textContent.trim();
  }
  function answer(step) {
    return checked(step.getAttribute('data-name')).map(function (i) { return i.nextElementSibling.textContent.trim(); }).join('; ') || 'Geen';
  }
  /* Alle zichtbare vragen met het gekozen antwoord, en de samenstelling. extra = regels voor deze bestemming.
     Zonder e-mailadres en telefoonnummer: die hebben de lead en de order in een eigen veld. */
  function report(extra, omit) {
    var out = ['Offertewizard ' + SOLUTION[current.gate], '', 'Antwoorden:'];
    visibleSteps().forEach(function (s) {
      if (!omit || omit.indexOf(s.getAttribute('data-name')) === -1) out.push('- ' + question(s) + ' ' + answer(s));
    });
    out.push('', 'Samenstelling:');
    if (itemsEl.hidden) out.push('- geen producten gekozen');
    else itemsEl.querySelectorAll('li').forEach(function (li) { out.push('- ' + (li.querySelector('.q').textContent + ' ').replace(/^\+ /, '') + li.querySelector('b').textContent); });
    if (current.capped) out.push('Bij "6+" is met 6 gerekend.');
    return out.concat(extra.length ? [''] : [], extra).join('\n');
  }
  function modeLine() { return 'Huren of kopen: ' + (mode() === 'koop' ? 'kopen' : 'huren') + '.'; }
  function subject() { return current.gate.replace('-', '_'); }   // onderwerpcodes van het contactformulier

  /* ---- "Wij nemen contact met u op": één lead, pas na deze klik ---- */
  var sentKey = '';   // gegevens + tekst van wat er al verstuurd is; andere antwoorden = opnieuw versturen kan
  function leadText() { return report(current.internal.length ? ['Intern: ' + current.internal.join('; ') + '.'] : []); }
  function leadKey() { return [email, phone, leadText()].join('\n'); }
  function paintAsk() {
    var sent = sentKey === leadKey();
    askOk.textContent = sent ? 'Bedankt, uw antwoorden zijn verstuurd. Onze klantenservice neemt contact met u op.' : '';
    askOk.hidden = !sent;
    askForm.hidden = sendBtn.hidden = sent;
    askErr.hidden = true;
  }
  function askError(text) { askErr.textContent = text; askErr.hidden = false; }
  /* Alleen de Odoo-webhook, zoals Vista, camera-hardware en de checklist. send() meldt niets terug (no-cors):
     een mislukte verzending zien wij hier dus niet, alleen dat er helemaal niets weg kan. */
  function sendLead() {
    if (sentKey === leadKey()) return;   // nooit twee keer dezelfde lead
    if (!consent.checked) { askError(askErr.getAttribute('data-consent-error')); consent.focus(); return; }
    if (!window.ZVLeadWebhook || !window.ZVMeasurement || !window.ZV_LEAD_ENDPOINT || navigator.onLine === false) {
      askError('Versturen is niet gelukt. Probeer het opnieuw, of bel ons op 088 122 11 11.');
      return;
    }
    window.ZVLeadWebhook.send(window.ZVMeasurement.buildCallbackLead({
      lead_type: LEAD_TYPE[gate], cta_location: 'offertewizard', email: email, phone: phone,
      contact_subject: subject(), message: leadText(), consent: true
    }), 'offertewizard');
    sentKey = leadKey();
    // Even wachten met wisselen: anders schuift de pagina onder de muis door en valt de tweede klik van een
    // dubbelklik op "Antwoorden wijzigen".
    sendBtn.disabled = true;
    sendBtn.textContent = 'Even geduld…';
    setTimeout(function () {
      sendBtn.disabled = false;
      sendBtn.textContent = 'Wij nemen contact met u op';
      paintAsk();
      askOk.focus({ preventScroll: true });
    }, 600);
  }
  sendBtn.addEventListener('click', sendLead);
  consent.addEventListener('change', function () { askErr.hidden = true; });
  $('zvwAskEdit').addEventListener('click', function () { mailFromResult = true; showMail(true); });
  buyBtn.addEventListener('click', function () { buying = !buying; paintResult(); });

  /* ---- Naar contact ---- */
  var leadReason = '';
  function toLead(title, text, reason) {
    leadReason = reason;
    $('zvwLeadH').textContent = title;
    $('zvwLeadP').textContent = text;
    leadEl.hidden = false;
    cartBtn.hidden = true;
  }
  /* Er gaat hier niets weg: het contactformulier staat straks klaar met e-mail, telefoon en antwoorden, en de klant
     leest, bewerkt en verstuurt dat zelf (één lead). Daarom zonder de interne notities. */
  $('zvwContact').addEventListener('click', function (e) {
    var url = root.getAttribute('data-contact-url');
    var extra = (buyEl.hidden ? [] : [modeLine()]).concat('Reden voor contact: ' + leadReason + '.');
    try {
      window.sessionStorage.setItem('zvOfferteLead', JSON.stringify({ summary: report(extra), subject: subject(), email: email, phone: phone }));
      url += '?bron=offertewizard';
    } catch (x) { /* zonder sessionStorage: het gewone, lege formulier */ }
    e.preventDefault();
    window.location.href = url + '#zv-contact-form';
  });
  modeEl.addEventListener('change', paintResult);

  /* ---- Naar de winkelwagen ---- */
  function api(url, body) {
    return window.fetch(url, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
      .then(function (r) { if (!r.ok) throw new Error(url + ' ' + r.status); return r.json(); });
  }
  function props(it) { return it.properties || {}; }
  function isOurs(it) { return props(it).Bron === BRON || props(it)[MARK] === MARK_VALUE; }
  function lineFk(it) {   // finder_key van een pakketregel, gehuurd of gekocht, anders null
    for (var fk in PACKAGES) {
      var p = PACKAGES[fk];
      if (props(it).Afname === 'Kopen' ? (p.koop && p.koop.productHandle === it.handle) : (p.productHandle && p.productHandle === it.handle)) return fk;
    }
    return null;
  }
  function addons(it) { return (props(it).Uitbreidingen || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean); }
  function sameProps(a, b) {
    a = a || {}; b = b || {};
    var ka = Object.keys(a), kb = Object.keys(b);
    return ka.length === kb.length && ka.every(function (k) { return String(a[k]) === String(b[k]); });
  }

  // De regels die add.js krijgt. De rest (installatie, woning, camera-abonnement) volgt uit de hele
  // winkelwagen, zie settle(). Een bedrade videodeurbel bij een pakket is, zoals op Oplossingen, een
  // uitbreiding van dat pakket: vastgelegd in Uitbreidingen, de regel zelf volgt in settle().
  function directLines(p, before) {
    var direct = [], bell = p.lines.filter(function (l) { return l.id === BELL_WIRED; })[0];
    p.lines.forEach(function (l) {
      if (l.role === 'package') {
        var pr = { 'Pakket': p.pkg.name, 'SKU': p.pkg.sku };
        if (p.mode === 'koop') pr.Afname = 'Kopen';
        pr.Oplossing = SOLUTION[current.gate];
        pr.Bron = BRON;
        var woning = woningValue(p.floors), extra = [];
        // Staat dit pakket er al (bijv. via Oplossingen), dan blijven de uitbreidingen behouden waar de wizard niet naar vraagt.
        before.items.forEach(function (it) {
          if (lineFk(it) !== p.fk) return;
          if (!woning && current.gate === 'mijn-thuis') woning = props(it).Woning || '';
          addons(it).forEach(function (a) {
            if (a.indexOf(COMPONENTS[BELL_WIRED].name) === 0 && (isOurs(it) || cameraOn())) return;
            if (extra.indexOf(a) === -1) extra.push(a);
          });
        });
        if (bell) extra.push(bell.name + (bell.mode === 'koop' ? KOOP_SUFFIX : ''));
        if (woning) pr.Woning = woning;
        if (extra.length) pr.Uitbreidingen = extra.join(', ');
        direct.push({ line: l, properties: pr });
      } else if (l.role === 'component' && !(l === bell && p.pkg)) {
        var mk = {}; mk[MARK] = MARK_VALUE;
        direct.push({ line: l, properties: mk });
      }
    });
    return direct;
  }

  // Eerste ronde: elke wizardregel op het juiste aantal, en regels van een eerdere wizardronde of van
  // hetzelfde pakket eruit. Absolute aantallen, dus een herhaalde poging stapelt niets op.
  function replaceUpdates(cart, p, direct) {
    var updates = {}, used = {};
    direct.forEach(function (d) {
      var hit = cart.items.filter(function (it) { return !used[it.key] && String(it.variant_id) === d.line.variant.id && sameProps(it.properties, d.properties); })[0];
      if (!hit) throw new Error('line not in cart: ' + d.line.name);
      used[hit.key] = true;
      if (hit.quantity !== d.line.qty) updates[hit.key] = d.line.qty;
    });
    cart.items.forEach(function (it) {
      if (!used[it.key] && (isOurs(it) || (p.fk && lineFk(it) === p.fk))) updates[it.key] = 0;
    });
    return updates;
  }

  // Tweede ronde: de regels die uit de hele winkelwagen volgen, met dezelfde regels als zv-cart-guard
  // (die op /cart nog steeds het laatste woord heeft).
  function derivedUpdates(cart, p) {
    var updates = {}, ids = {}, items = cart.items;
    p.lines.forEach(function (l) { ids[l.prod.handle] = l.variant.id; });
    function set(handle, target) {
      var lines = items.filter(function (it) { return it.handle === handle; });
      lines.forEach(function (it, i) { var q = i ? 0 : target; if (it.quantity !== q) updates[it.key] = q; });
      if (!lines.length && target > 0 && ids[handle]) updates[ids[handle]] = target;
    }
    var pkgs = items.map(function (it) { return { it: it, fk: lineFk(it), koop: props(it).Afname === 'Kopen' }; }).filter(function (x) { return x.fk; });
    function floors(it) {
      var o = (WONING.options || []).filter(function (x) { return x.value === props(it).Woning; })[0];
      if (o) return o.floors;
      return WONING.legacyValuePrefix && String(props(it).Woning || '').indexOf(WONING.legacyValuePrefix) === 0 ? 1 : 0;
    }
    set(CFG.activation.productHandle, pkgs.some(function (x) { return PACKAGES[x.fk].installGroup === 'climax'; }) ? 1 : 0);
    (WONING.products || []).forEach(function (w) {
      var rent = 0, buy = 0;
      pkgs.forEach(function (x) { if (w.appliesToFinderKeys.indexOf(x.fk) !== -1) { if (x.koop) buy += floors(x.it); else rent += floors(x.it); } });
      set(w.handle, rent * PKG_QTY);
      set(w.koopHandle, buy);
    });
    var bell = COMPONENTS[BELL_WIRED], bellKoop = false;
    if (bell) {
      ['huur', 'koop'].forEach(function (m) {
        var name = bell.name + (m === 'koop' ? KOOP_SUFFIX : '');
        var wanted = pkgs.some(function (x) { return addons(x.it).indexOf(name) !== -1; })
          || items.some(function (it) { return it.handle === bell[m].handle && props(it)[MARK] === MARK_VALUE; });
        set(bell[m].handle, wanted ? (m === 'huur' ? PKG_QTY : 1) : 0);
        if (m === 'koop') bellKoop = wanted;
      });
    }
    RIDERS.forEach(function (r) {
      var lead = r.ridesWith.handle;
      var on = bell && lead === bell.koop.handle ? bellKoop : items.some(function (it) { return it.handle === lead; });
      set(r.productHandle, on ? PKG_QTY : 0);
    });
    return updates;
  }

  function settle(p, direct, tries) {
    return api('/cart.js').then(function (cart) {
      // Altijd meesturen: leeg wist de notitie van een eerdere ronde (Shopify bewaart geen leeg attribuut).
      var body = { updates: replaceUpdates(cart, p, direct), attributes: {} };
      body.attributes[INTERNAL_ATTR] = p.internal.join('; ');
      body.attributes[ANSWERS_ATTR] = p.answers;
      return api('/cart/update.js', body);
    }).then(function (cart) {
      var updates = derivedUpdates(cart, p);
      return Object.keys(updates).length ? api('/cart/update.js', { updates: updates }) : cart;
    }).catch(function (e) {
      if (!tries) throw e;
      return new Promise(function (ok) { setTimeout(ok, 1000 * (3 - tries)); }).then(function () { return settle(p, direct, tries - 1); });
    });
  }

  function busy(on) {
    cartBtn.disabled = on;
    edit.disabled = buyBtn.disabled = sendBtn.disabled = on;
    modeEl.querySelectorAll('input').forEach(function (i) { i.disabled = on; });
    cartBtn.setAttribute('aria-busy', on ? 'true' : 'false');
    cartBtn.textContent = on ? 'Even geduld…' : 'Naar de winkelwagen';
  }
  function track(p) {
    var ZV = window.ZVMeasurement, l = p.lines.filter(function (x) { return x.role === 'package' || x.role === 'component'; })[0];
    try { if (ZV && ZV.addToCart && l) ZV.addToCart({ item_id: l.role === 'package' ? p.pkg.sku : l.prod.sku, item_name: l.role === 'package' ? p.pkg.name : l.name, item_brand: 'Zo Veilig', price: l.variant.price / 100, quantity: 1 }, { cta_location: 'offertewizard' }); } catch (e) { /* meten mag nooit blokkeren */ }
  }

  cartBtn.addEventListener('click', function () {
    if (!plan) { paintResult(); return; }   // "Opnieuw proberen"
    var p = plan;
    p.answers = report([modeLine()], CART_OMIT);
    cartErr.hidden = true;
    busy(true);
    api('/cart.js').then(function (before) {
      var direct = directLines(p, before);
      return api('/cart/add.js', { items: direct.map(function (d) { return { id: d.line.variant.id, quantity: d.line.qty, properties: d.properties }; }) })
        .then(function () { return settle(p, direct, 2); });
    }).then(function () {
      track(p);
      window.location.href = root.getAttribute('data-cart-url');
    }).catch(function () {
      busy(false);
      cartErr.textContent = 'Toevoegen aan de winkelwagen is niet gelukt. Probeer het opnieuw.';
      cartErr.hidden = false;
    });
  });
  // Terug vanaf /cart via de browsercache: de knop stond nog op "Even geduld…".
  window.addEventListener('pageshow', function (e) { if (e.persisted) busy(false); });

  showMail(false);
})();
