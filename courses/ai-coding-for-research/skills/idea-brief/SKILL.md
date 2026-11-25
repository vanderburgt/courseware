---
name: idea-brief
description: Turn a participant's research-tool idea into a short brief - question, sources, data, what they want to see, sensitivities, smallest first version - saved in ~/work/ideas. Use when the participant has an idea for a tool (often the three sentences from the preparation), wants to think one through before building, or starts the build workshop.
---

# Idea brief

The participant is the product owner. A good brief makes the build session faster and keeps the first version small. You interview, they decide. Speak Dutch, plain and short.

## Interview

Start from what they bring (the three sentences from the preparation, if they have them). Ask one question at a time and wait for the answer. Skip what they already answered. Give an example from their own field when a question is abstract.

1. **Vraag**: which question should the tool help answer, or which work should it save?
2. **Bron**: where does the information come from? A website, an API, a dataset to download, documents they collect themselves. Look up together whether there is an API or a download before thinking of scraping.
3. **Gegevens**: which fields matter per item (for example: datum, titel, organisatie, bedrag, link)? Which item is one record?
4. **Ververs**: once, or should it keep fetching new items? How often?
5. **Zien**: what do they want to see or do? A searchable list, a map, a chart, an alert by e-mail, an export to a spreadsheet.
6. **Wie**: only themselves, their editorial team, or the public?
7. **Gevoelig**: personal data, sources to protect, copyright, terms of the site. What must stay off the AI and off the internet?

Then propose the **eerste versie**: the smallest thing that is already useful (one source, a few fields, one page). Name what you leave out for later.

## Write it down

Save as `~/work/ideas/<short-name>.md` (create the folder if needed) and show it:

```markdown
# <Werktitel>

**Vraag:** ...
**Bronnen:** ... (API / download / scrapen; voorwaarden)
**Gegevens per item:** ...
**Verversen:** ...
**Wat ik wil zien:** ...
**Voor wie:** ...
**Gevoelig:** ...

## Eerste versie
...

## Later
- ...

## Open vragen
- ...
```

Ask whether it is right, adjust, then suggest the next step: the `new-project` skill, which uses this brief.

Do not start building during the interview. If a source needs checking (does the API exist, is there a download), you may look it up and report what you found in one or two sentences.
