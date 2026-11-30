# Checklist page: no way off the page (2026-11-30)

The checklist capture page (`/pages/checklist-langer-thuis`, see `docs/checklist-langer-thuis-2026-11-24.md`)
now renders in its own layout with no site navigation. Goal: a visitor who is filling in the checklist has no
clickable way to leave for the rest of the site.

## What changed

| File | Change |
|---|---|
| `layout/checklist.liquid` (new) | A copy of `layout/theme.liquid` minus: `{% sections 'header-group' %}`, `{% sections 'footer-group' %}`, `{% render 'zv-contact-fab' %}` + `zv-contact-fab.js`, and the two Odoo livechat `<script>` tags in `<head>`. Everything else is identical on purpose (Consent Mode defaults, GTM, fonts, CSS custom properties, `ZV_LEAD_ENDPOINT` and the webhook-failure globals, `zv-lead-webhook.js`, `zv-measurement.js`, `zv-track.js`, ...): the form depends on them. |
| `templates/page.checklist-langer-thuis.json` | Top-level `"layout": "checklist"`. |
| `sections/zv-checklist.liquid` | The breadcrumb's "Home" is a `<span>`, not a link to the homepage. |

The layout is called `checklist`, not `checklist-langer-thuis`: the section is generic (it is meant to be reused
for Mijn Thuis / Veilig Onderweg checklists), so any future checklist template gets the same shell by setting
`"layout": "checklist"`. Precedent for a per-template layout: `templates/password.json` -> `layout/password.liquid`.

## Exception: one link after a successful submit (2026-11-30)

The success box (`.zvc-ok` in `sections/zv-checklist.liquid`) now carries a second, lighter line: "Wilt u ook
verder kijken op onze site? Bekijk onze oplossingen." with a plain same-tab link to `zv-route` key `oplossingen`
(`/pages/oplossingen`). It is hidden with the box until the form is sent, so the page still has no way off while
the visitor is filling it in; after submit it is the only way forward (there is no header or footer). The thank-you
line stays bold, the extra line is `font-weight:400`, and the link is the same green (`#256b45`) underlined. The
submit JS only un-hides the box and never rewrites its text, so the sentence survives. Not part of the
`success_text` setting: it is theme markup, so editing the setting changes the thank-you line only.

## Left on purpose

- `{{ 'zv-contact-fab.css' | asset_url | stylesheet_tag }}` is still in `<head>` (identical to `theme.liquid`). It
  styles an element that is no longer rendered; harmless.
- `{% render 'zv-lio' %}` and `zv-lio.js` are still there: a hidden helper with no link, shown only on the
  `zv:lio` / `zv:cart:added` events or a click on `[data-zv-finder]` / `[data-zv-package-view]`. The checklist
  section has none of those, so it stays hidden (it was hidden in the QA run).
- The consent line's **Privacy** link (`snippets/zv-form-copy.liquid`, `target="_blank"`) stays: the AVG consent
  has to point at the privacy statement, and it opens a new tab, so the checklist is not left.
- The "088 122 11 11" `tel:` link in the server-error banner stays (opens the dialer, no navigation).
- The skip-to-content link (`#MainContent`) stays (accessibility, in-page anchor).

## Side effects to know about

- **The livechat bubble is gone on this page only.** Sitewide it is still loaded from `layout/theme.liquid`
  (the brief for this change says a 2026-11-03 "remove livechat entirely" decision was never applied there; not
  re-verified here). If livechat is later removed sitewide, drop the same two lines from `theme.liquid`;
  `checklist.liquid` already has them out.
- **Two copies of the layout now exist.** A change to something shared (a new global script, a new meta tag,
  the Consent Mode block) in `theme.liquid` has to be repeated in `checklist.liquid`, like `password.liquid`.
  `theme check` carries the same 4 warnings for both files (RemoteAsset x3, UndefinedObject `scheme_classes`).
- **No footer means a short page is short.** After a successful submit the page is only as tall as the hero + the
  confirmation card, so on a tall viewport the `body` background (white) shows below the cream section. Not
  changed here (outside the brief); a `min-height` on `.zv-checklist .zvc-wrap` or a cream background on this
  layout's `<body>` would close it.
- This removes every *clickable* way off the page within the site. It cannot stop the visitor closing the tab or
  typing a URL.

## Validation (2026-11-30)

- `scripts/check_pricing.py`: all checks passed (also on `origin/main` 5a9f5f5).
- `shopify theme check`: 0 errors, 584 warnings vs 580 on `origin/main`; the +4 are the `theme.liquid` warnings
  copied into `checklist.liquid`, no new kind of offense.
- Pushed to a disposable unpublished theme (no Shopify validator error), rendered through
  `/pages/contact?view=checklist-langer-thuis&preview_theme_id=<id>&_fd=0` (the Page itself is still
  unpublished). Server HTML vs the live theme for the same view: header group, footer, contact FAB, livechat
  all absent; `ZV_LEAD_ENDPOINT`, `zv-lead-webhook.js`, `zv-measurement.js`, GTM and the 11 radiogroups present.
- Playwright against the preview (Odoo hook and Supabase log endpoint fulfilled locally, no QA lead sent):
  no header / footer / `nav` / FAB / livechat element or request (waited 5 s for a late widget); the only anchors
  in `<body>` are the skip link, the `tel:` link and Privacy (`target="_blank"`); "Home" is a plain `<span>`; 11
  questions answered + naam + e-mail + consent, submit shows the confirmation and sends **exactly one** POST with
  `lead_type: checklist-langer-thuis`, all 11 answers verbatim, `naam` + `name`, `email`, `consent: true`,
  `page_url`, `timestamp`, and no failure-log POST; no horizontal overflow at 1280 and 390 px; no page errors
  (the first QA run saw a `showPopover` page error; it came from the QA script deleting `#shopify-pc__banner`
  from the DOM, and a rerun that touches nothing gave zero page errors on this theme and on the live theme).
- Not verified: a real submit into Odoo (`record_getter` accepting `lead_type` + the 11 fields is still open, see the
  2026-11-24 doc), and a real-device check.
