# Feedback from the course pages

Participants can give feedback on any part of a workshop page, without being asked. Nothing opens by itself.

| Where | What the participant sees |
|---|---|
| Every chapter heading (`section.ch > .chhead h3`) | a faint speech bubble; it opens a panel under the heading |
| A part heading (`.part h2`) whose next section has no chapter heading | the same bubble |
| Every step (`.assign > div` with an `h4`) | "Lukt niet?" at the end of the step, next to "Dit deel is klaar als" when there is one |
| Selected text, with a mouse | a "Feedback" button above the selection; the panel then quotes it. Also in the diagrams (SVG labels and the step list). Not on touch screens (the phone's own selection menu is there) and not in code blocks |
| `<section class="ch" data-feedback-end="Vraag?">` | a question at the end: three faces, then optionally time spent (`data-feedback-time`), a comment and a name |

The panel offers three choices (Onduidelijk / Klopt niet / Goed zo, on steps Lukt niet / Onduidelijk / Goed zo), a comment and an optional name. A face at the end counts as soon as it is clicked; the rest is extra. On a `live` workshop page, "Lukt niet" also says to raise your hand; on self-study pages, to e-mail.

`scripts/build_site.py` adds the script and styles to every workshop page, with a hash of the page, so feedback says which version of the text someone saw. The script finds the places by the page structure above, so new pages in the same style get feedback without changes.

**Keep ids stable.** Feedback is filed under the element's `id` (`h3`, `stap2`, `deel5`) or, without one, a slug of its heading. Renaming an id or heading leaves older feedback under the old name; the instructor view counts those as "bij onderdelen die niet meer op de pagina staan" and the list still shows them.

## What is stored

Per item: page, part of the page (id, heading, order), choice, time spent, comment, quoted text with up to 40 characters before and after, the optional name, a random id per browser (to see what came from one person), touch or mouse, page version and time. No IP addresses: they are only kept in memory for the rate limit (40 per 10 minutes). The participant's browser keeps its random id, the name and which parts it already sent in its own storage (localStorage), nothing else. Only visitors with the site key can send feedback.

## For the instructor

- `https://<site>/feedback/`: log in with `DOCENT_KEY`; all feedback per page and part, filter Open / Afgehandeld, mark done, delete, CSV.
- Any workshop page with `?docent` (for example `/ai-coding-voor-onderzoek/prep/?docent`): counts by every bubble, the comments under it when you click, totals at the end question.

## Deploying (Coolify)

The service runs in the same container as the site (`deploy/50-feedback.sh` starts `server.py`; nginx passes `/feedback/` to it). Two settings on the Coolify resource:

1. **Persistent Storage**: add a volume with destination path `/data`. Without it the feedback is lost at every redeploy; the list page warns about that.
2. **Environment variable** `DOCENT_KEY`: 12 characters or more, only for you. Without it feedback still comes in, but nobody can read it.

The data is one SQLite file, `/data/feedback/feedback.sqlite`. To copy it off the server: `docker cp <container>:/data/feedback/feedback.sqlite .` or the CSV.

## Files

| File | |
|---|---|
| `server.py` | the service, standard library only; API documented at the top |
| `docent.html` | the instructor's list, served at `/feedback/` |
| `static/feedback.js`, `static/feedback.css` | on every workshop page, served at `/feedback/static/` |

`scripts/check.py` tests the service (validation, own items only, rate limit, login, list, CSV, done, delete) and, with nginx installed, that it sits behind the site key.
