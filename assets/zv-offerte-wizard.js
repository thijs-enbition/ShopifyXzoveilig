/* Zo Veilig offertebuilder — beslisboom (2026-12-11, naar Levi's "Beslisboom offertebuilder"-doc,
   10 dec 2026). Vervangt volledig de eerdere package-matching wizard (2026-11-17 t/m 2026-12-01):
   geen pakketadvies meer, puur de beslisboom + productaantallen uit het doc.

   Route (Q1) -> alarmtak A1-A5 (indien alarm/beide) -> cameratak C1-C2 (indien camera/beide, na de
   alarmtak bij "beide") -> laatste vraag (optioneel, eigen producten toevoegen). compute() berekent de
   exacte productaantallen uit de Productregels-tabellen in het doc; geverifieerd tegen de 3
   voorbeeldoffertes (eengezinswoning, appartement, tussenwoning met uitbouw) — alle drie kloppen exact.

   Zoals de vorige wizard: geen product wordt hier verkocht, geen winkelwagen, niets op de pagina zelf
   buiten de neutrale "advies is klaar"-melding. describe() bouwt de volledige productlijst MET
   prijsindicatie (nieuw t.o.v. de vorige wizard, op Thijs' verzoek 2026-12-11) en gaat ongewijzigd mee
   als description/message van de lead naar Odoo (lead_type 'zelfsamenstellen').

   PRODUCTS hieronder = huidige Huur/Koop-catalogusprijzen (2026-12-11). Centrale unit en Binnencamera
   hebben geen enkel Shopify-product (actief of gearchiveerd) — "prijs n.t.b.". Codebedienpaneel,
   Foto-PIR (koop) en Glasbreukmelder (koop) hebben alleen een prijs via een niet-actief/gearchiveerd
   product (flag:true) — getoond, maar met "(prijs ter controle)" en buiten de totalen. Chime staat op
   €0,00 op beide gearchiveerde chime-producten en wordt behandeld als inbegrepen bij de videodeurbel.
   Dit koppelt niets aan echte Shopify-producten/varianten — puur tekst + indicatie voor de lead. */
(function () {
  'use strict';
  var root = document.querySelector('[data-zv-wizard]');
  if (!root) return;

  var zvwTrustEl = root.querySelector('#zvwTrust');
  if (zvwTrustEl) {
    var zvwTrustN = Math.floor(Math.random() * 90001) + 10000;
    zvwTrustEl.textContent = zvwTrustEl.getAttribute('data-template').replace('{n}', zvwTrustN.toLocaleString('nl-NL'));
  }

  var form = root.querySelector('#zvwForm');
  var steps = Array.prototype.slice.call(form.querySelectorAll('.zvw-step'));
  var bar = root.querySelector('#zvwBar');
  var count = root.querySelector('#zvwCount');
  var err = root.querySelector('#zvwErr');
  var back = root.querySelector('#zvwBack');
  var next = root.querySelector('#zvwNext');
  var result = root.querySelector('#zvwResult');
  var lead = root.querySelector('#zvwLead');
  var leadErr = root.querySelector('#zvwLeadErr');
  var done = root.querySelector('#zvwDone');
  var edit = root.querySelector('#zvwEdit');
  var curEl = steps[0];

  function checked(name) {
    return Array.prototype.slice.call(form.querySelectorAll('input[name="' + name + '"]:checked'));
  }
  function v(name) { var el = checked(name)[0]; return el ? el.value : null; }
  function n(name) {
    var el = checked(name)[0];
    if (!el) return 0;
    var d = el.getAttribute('data-n');
    return d !== null ? parseInt(d, 10) : (parseInt(el.value, 10) || 0);
  }
  function multi(name) { return checked(name).map(function (e) { return e.value; }); }

  function clearMissing() {
    err.hidden = true;
    steps.forEach(function (s) { s.classList.remove('is-missing'); });
  }

  /* A2b alleen bij 1 deur. A4(yes/count) alleen bij 2 of 3 woonlagen (count ook alleen als A4yes=ja).
     C1b alleen als C1=ja. A1/A2/A3/A5 (alarmtak) alleen bij route alarm/beide; C1/C2 (cameratak) alleen
     bij route camera/beide. "route" en "extra" (laatste vraag) altijd. */
  function applicable(step) {
    var name = step.getAttribute('data-name');
    var route = v('route');
    var alarmOn = route === 'alarm' || route === 'beide';
    var cameraOn = route === 'camera' || route === 'beide';
    switch (name) {
      case 'a1': case 'a2': case 'a3': case 'a5': return alarmOn;
      case 'a2b': return alarmOn && n('a2') === 1;
      case 'a4yes': return alarmOn && (v('a1') === '2' || v('a1') === '3');
      case 'a4count': return alarmOn && (v('a1') === '2' || v('a1') === '3') && v('a4yes') === 'ja';
      case 'c1': case 'c2': return cameraOn;
      case 'c1b': return cameraOn && v('c1') === 'ja';
      default: return true; // route, extra
    }
  }
  function visibleSteps() { return steps.filter(applicable); }

  function show(stepEl, moveFocus) {
    var vis = visibleSteps();
    var i = vis.indexOf(stepEl);
    if (i < 0) { i = 0; stepEl = vis[0]; }
    curEl = stepEl;
    result.hidden = true;
    form.hidden = false;
    count.hidden = false;
    steps.forEach(function (s) { s.hidden = s !== stepEl; });
    bar.style.width = ((i + 1) / (vis.length + 1) * 100) + '%';
    count.textContent = 'Vraag ' + (i + 1) + ' van ' + vis.length;
    back.hidden = i === 0;
    next.textContent = i === vis.length - 1 ? 'Toon mijn aanbeveling' : 'Volgende';
    clearMissing();
    if (moveFocus) {
      var lg = stepEl.querySelector('legend');
      if (lg) lg.focus({ preventScroll: true });
    }
  }

  /* De laatste vraag (eigen producten toevoegen) is optioneel — niets aanvinken mag. Elke andere vraag
     is verplicht (zelfde gedrag als de vorige wizard). */
  function answered(step) {
    if (step.hasAttribute('data-optional')) return true;
    return checked(step.getAttribute('data-name')).length > 0;
  }

  /* ---- Producten & prijzen (zie bestandskop) ---- */
  var EUR = function (num) { return '€' + num.toFixed(2).replace('.', ','); };
  var PRODUCTS = {
    centrale_unit:    { label: 'Centrale unit' },
    codebedienpaneel: { label: 'Codebedienpaneel', koop: 75.00, flag: true },
    rookmelder:       { label: 'Rookmelder', huur: 1.92, koop: 60.00 },
    foto_pir:         { label: 'Foto-PIR', huur: 3.99, koop: 125.00, flag: true },
    magneetcontact:   { label: 'Magneetcontact', huur: 1.92, koop: 60.00 },
    pir_normaal:      { label: 'PIR', huur: 1.92, koop: 60.00 },
    vdb750:           { label: 'Videodeurbel (bedraad)', huur: 9.55, koop: 299.00 },
    vdb780:           { label: 'Videodeurbel (oplaadbaar/accu)', huur: 13.58, koop: 425.00 },
    chime:            { label: 'Chime', included: 'inbegrepen bij de videodeurbel' },
    buitencamera:     { label: 'Buitencamera', huur: 15.17, koop: 475.00 },
    binnencamera:     { label: 'Binnencamera' },
    glasbreukmelder:  { label: 'Glasbreukmelder', huur: 2.40, koop: 75.00, flag: true }
  };
  var KIND_LABEL = { basis: 'basis', extra: 'extra', camera: 'camera', zelf: 'zelf toegevoegd' };

  function priceText(key, qty) {
    var p = PRODUCTS[key];
    if (p.included) return p.included;
    if (p.huur == null && p.koop == null) return 'prijs n.t.b.';
    var parts = [];
    if (p.huur != null) parts.push('Huur ' + EUR(p.huur * qty) + '/mnd');
    if (p.koop != null) parts.push('Koop ' + EUR(p.koop * qty) + ' eenmalig');
    return parts.join(' · ') + (p.flag ? ' (prijs ter controle)' : '');
  }
  function line(key, qty, kind, note) {
    return { key: key, qty: qty, kind: kind, note: note || '', label: PRODUCTS[key].label };
  }

  /* Berekent exact de Productregels-tabellen uit het doc. Geverifieerd tegen de 3 voorbeeldoffertes. */
  function compute() {
    var route = v('route');
    var alarmOn = route === 'alarm' || route === 'beide';
    var cameraOn = route === 'camera' || route === 'beide';
    var lines = [];
    var floors = 0, mcBasis = 0, mcExtra = 0;

    if (alarmOn) {
      floors = parseInt(v('a1'), 10) || 1;
      lines.push(line('centrale_unit', 1, 'basis'));
      lines.push(line('codebedienpaneel', 1, 'basis'));
      lines.push(line('rookmelder', 1, 'basis'));
      lines.push(line('foto_pir', 1, 'basis', floors === 1 ? 'hal' : 'woonkamer'));

      var doors = n('a2');
      mcBasis = 2;
      var mcPlacement = doors === 1
        ? (v('a2b') === 'ja' ? 'voordeur + balkondeur' : 'voordeur + meterkast')
        : 'eerste twee deuren';
      lines.push(line('magneetcontact', mcBasis, 'basis', mcPlacement));

      mcExtra += Math.max(doors - 2, 0);
      mcExtra += n('a3');
      if ((v('a1') === '2' || v('a1') === '3') && v('a4yes') === 'ja') mcExtra += n('a4count');
      if (mcExtra > 0) lines.push(line('magneetcontact', mcExtra, 'extra'));

      if (floors >= 2) lines.push(line('pir_normaal', 1, 'extra', 'overloop'));

      if (v('a5') === 'ja') {
        var rookExtra = Math.max(floors - 1, 0);
        if (rookExtra > 0) lines.push(line('rookmelder', rookExtra, 'extra'));
      }
    }

    var bellOn = false, cams = 0;
    if (cameraOn) {
      bellOn = v('c1') === 'ja';
      if (bellOn) {
        var t = v('c1b');
        lines.push(line(t === 'bedraad' ? 'vdb750' : 'vdb780', 1, 'camera'));
        lines.push(line('chime', 1, 'camera'));
      }
      cams = n('c2');
      if (cams > 0) lines.push(line('buitencamera', cams, 'camera'));
    }

    var extra = multi('extra'); // binnencamera, pir_normaal, magneetcontact, rookmelder, glasbreukmelder
    var extraQty = { binnencamera: 0, magneetcontact: 0 };
    extra.forEach(function (key) {
      if (extraQty[key] !== undefined) extraQty[key] = 1;
      lines.push(line(key, 1, 'zelf'));
    });

    var notes = [];
    if (cameraOn) notes.push('wifi');
    if (cams > 0) notes.push('stopcontact');
    var videoComponents = (bellOn ? 1 : 0) + cams + extraQty.binnencamera;
    var mcTotal = mcBasis + mcExtra + extraQty.magneetcontact;
    if (videoComponents > 4 || mcTotal > 10) notes.push('groot_project');

    return {
      route: route,
      answers: {
        A1: alarmOn ? floors + ' woonlaag/-lagen' : null,
        A2: alarmOn ? n('a2') + ' deur(en) begane grond' + (n('a2') === 1 ? (v('a2b') === 'ja' ? ' (met balkondeur)' : ' (geen balkondeur)') : '') : null,
        A3: alarmOn ? n('a3') + ' raam/ramen begane grond' : null,
        A4: (alarmOn && (v('a1') === '2' || v('a1') === '3')) ? (v('a4yes') === 'ja' ? n('a4count') + ' raam/deur op plat dak/uitbouw/balkon' : 'geen raam/deur op plat dak/uitbouw/balkon') : null,
        A5: alarmOn ? (v('a5') === 'ja' ? 'ja, volledige brandbeveiliging' : 'nee, alleen basis rookmelder') : null,
        C1: cameraOn ? (bellOn ? 'ja, videodeurbel (' + (v('c1b') === 'bedraad' ? 'bedraad' : v('c1b') === 'oplaad' ? 'oplaadbaar/batterijen' : 'weet niet/geen huidige deurbel') + ')' : 'nee') : null,
        C2: cameraOn ? cams + ' buitencamera(\'s)' : null
      },
      lines: lines,
      notes: notes
    };
  }

  var NOTE_TEXT = {
    wifi: 'Wifi: voor camera\'s en de videodeurbel is een stabiel wifinetwerk nodig. Twijfelt de klant over bereik of stabiliteit? Bespreken in het adviesgesprek.',
    stopcontact: 'Stopcontact: voor een buitencamera is een vrij stopcontact in de buurt nodig (ongeveer 2 meter). Is dat er niet? Bespreken in het adviesgesprek.',
    groot_project: 'Groot project: meer dan 4 videocomponenten of meer dan 10 magneetcontacten in totaal — uitgebreid beveiligingsplan, contact opnemen om het plan samen door te lopen.'
  };
  var ROUTE_LABEL = { alarm: 'Alleen alarm', camera: 'Alleen camera', beide: 'Alarm en camera' };

  /* Eén platte tekst voor de lead (geen JSON): antwoorden, productlijst MET prijsindicatie, notities en
     een totaalregel. Dit is de enige plek waar de prijsindicatie naartoe gaat — niets wordt op de
     pagina zelf getoond, geen winkelwagen, geen checkout. */
  function describe(c) {
    var lines = ['Offertebuilder (beslisboom).', 'Route: ' + (ROUTE_LABEL[c.route] || c.route) + '.'];
    Object.keys(c.answers).forEach(function (k) {
      if (c.answers[k] != null) lines.push(k + ': ' + c.answers[k] + '.');
    });

    lines.push('Producten:');
    var totalHuur = 0, totalKoop = 0, unpriced = 0;
    if (c.lines.length) {
      c.lines.forEach(function (ln) {
        var p = PRODUCTS[ln.key];
        lines.push('- ' + ln.label + ' x' + ln.qty + ' (' + KIND_LABEL[ln.kind] + (ln.note ? ', ' + ln.note : '') + ') — ' + priceText(ln.key, ln.qty) + '.');
        if (p.included) return;
        if (p.huur == null && p.koop == null) { unpriced++; return; }
        if (!p.flag) {
          if (p.huur != null) totalHuur += p.huur * ln.qty;
          if (p.koop != null) totalKoop += p.koop * ln.qty;
        }
      });
    } else {
      lines.push('- geen producten (geen route of geen extra\'s gekozen).');
    }

    lines.push('Notities: ' + (c.notes.length ? c.notes.map(function (k) { return NOTE_TEXT[k]; }).join(' ') : 'geen.'));
    lines.push('Prijsindicatie (bekende prijzen): Huur ' + EUR(totalHuur) + '/mnd · Koop ' + EUR(totalKoop) + ' eenmalig' + (unpriced ? ' — exclusief ' + unpriced + ' post(en) zonder actuele prijs.' : '.'));
    return lines.join('\n');
  }

  function showResult() {
    form.hidden = true;
    result.hidden = false;
    bar.style.width = '100%';
    count.hidden = true; // de resultaat-heading zegt het al
    var h = root.querySelector('#zvwResH');
    h.focus({ preventScroll: true });
    var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    root.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' });
  }

  form.addEventListener('change', clearMissing);

  back.addEventListener('click', function () {
    var vis = visibleSteps(), i = vis.indexOf(curEl);
    show(vis[Math.max(0, i - 1)], true);
  });
  edit.addEventListener('click', function () { show(visibleSteps().slice(-1)[0], true); });

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var step = curEl;
    if (!answered(step)) {
      step.classList.add('is-missing');
      err.textContent = step.querySelector('input[type="checkbox"]') ? 'Kies minstens één optie.' : 'Kies een antwoord om verder te gaan.';
      err.hidden = false;
      var first = step.querySelector('input'); if (first) first.focus();
      return;
    }
    var vis = visibleSteps(), i = vis.indexOf(step);
    if (i < vis.length - 1) { show(vis[i + 1], true); return; }
    /* Laatste stap: eerdere vragen opnieuw checken (route kan nog gewijzigd zijn na terug-navigatie,
       wat ook verandert welke stappen van toepassing zijn). */
    vis = visibleSteps();
    for (var k = 0; k < vis.length; k++) {
      if (!answered(vis[k])) { show(vis[k], true); vis[k].classList.add('is-missing'); err.textContent = 'Beantwoord eerst deze vraag.'; err.hidden = false; return; }
    }
    showResult();
  });

  /* ---- Contactformulier -> lead (ongewijzigd t.o.v. de vorige wizard) ---- */
  var fName = root.querySelector('#zvwName'), fEmail = root.querySelector('#zvwEmail'), fPhone = root.querySelector('#zvwPhone'), fConsent = root.querySelector('#zvwConsent');
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  function mark(input, bad) {
    var box = input.closest('.zvw-fld') || input.closest('.zvw-consent');
    if (box) box.classList.toggle('is-invalid', bad);
    input.setAttribute('aria-invalid', bad ? 'true' : 'false');
  }
  lead.addEventListener('input', function () { leadErr.hidden = true; });

  lead.addEventListener('submit', function (e) {
    e.preventDefault();
    var name = fName.value.trim(), email = fEmail.value.trim(), phone = fPhone.value.trim();
    var problems = [];
    if (!name) problems.push([fName, 'Vul uw naam in.']);
    if (!EMAIL.test(email)) problems.push([fEmail, 'Vul een geldig e-mailadres in.']);
    if (!phone) problems.push([fPhone, 'Vul uw telefoonnummer in.']);
    if (!fConsent.checked) problems.push([fConsent, lead.getAttribute('data-consent-error')]);
    [fName, fEmail, fPhone, fConsent].forEach(function (f) { mark(f, problems.some(function (p) { return p[0] === f; })); });
    if (problems.length) {
      leadErr.textContent = problems.map(function (p) { return p[1]; }).join(' ');
      leadErr.hidden = false;
      problems[0][0].focus();
      return;
    }
    if (!window.ZVLeadWebhook || !window.ZV_LEAD_ENDPOINT) {
      leadErr.textContent = 'Het versturen is niet gelukt. Probeer het later opnieuw of bel ons op 088 122 11 11.';
      leadErr.hidden = false;
      return;
    }
    leadErr.hidden = true;
    var description = describe(compute());
    var ctx = {
      lead_type: 'zelfsamenstellen',
      cta_location: 'zelf_samenstellen_wizard',
      source_page: 'zelf-samenstellen',
      name: name,
      phone: phone,
      email: email,
      description: description,
      message: description,
      consent: true
    };
    var rec;
    if (window.ZVMeasurement && window.ZVMeasurement.buildCallbackLead) {
      rec = window.ZVMeasurement.buildCallbackLead(ctx);
    } else {
      rec = Object.assign({ lead_source: 'website', lead_temperature: 'hot', page_url: window.location.href, timestamp: new Date().toISOString() }, ctx);
    }
    window.ZVLeadWebhook.send(rec, 'zelf_samenstellen_wizard');
    root.querySelector('#zvwSend').disabled = true;
    lead.hidden = true;
    edit.hidden = true;
    done.hidden = false;
    done.focus({ preventScroll: true });
  });

  show(steps[0], false);
})();
