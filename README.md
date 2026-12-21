# Family Hub for Home Assistant

Connects Home Assistant to your Family Hub (the self-hosted family display).
You get one to-do list per person in the hub, so an automation or the to-do
card can tick that person's chores and routines. Examples here use a made-up
household, The Parkers (Alex and Sam).

The hub this connects to is a self-hosted app that isn't published, so this
integration is mainly for people who run one.

Needs Home Assistant 2026.10.0 or newer.

## What it does

- One `todo` list per person, named after them in the hub: `todo.alex`,
  `todo.sam`. A group profile (the Parkers' "Family") has its own list too.
- Each list holds that person's chores and routines for today, ticked or not.
- Ticking or unticking an item, from an automation or the to-do card, does the
  same in the hub, and the hub's wall shows "Ticked by Home Assistant".
- If the hub can't be reached the lists become unavailable, and come back by
  themselves.

## Install

1. In Home Assistant open HACS, then the three dots, then **Custom
   repositories**.
2. Paste `https://github.com/AdventureGranted/ha-family-hub` and choose the
   category **Integration**.
3. Find Family Hub in HACS, install it, and restart Home Assistant.

## Add the hub

1. In the hub, go to Settings, then Smart home, then "Let Home Assistant tick
   chores", and choose **Make a key**. The hub shows its own address, and the
   key once. Copy both.
2. In Home Assistant, go to Settings, then Devices & services, then **Add
   integration**, then **Family Hub**.
3. Paste the hub's address (for the Parkers, `http://hub.local:3000`) and the
   key.

If you make a new key later, Home Assistant asks for it when the old one stops
working.

## Automations

Tick Alex's "Brush teeth" when the toothbrush finishes a session:

```yaml
triggers:
  - trigger: state
    entity_id: sensor.alexs_toothbrush_session_count
    not_from:
      - unavailable
      - unknown
    not_to:
      - unavailable
      - unknown
actions:
  - action: todo.update_item
    target:
      entity_id: todo.alex
    data:
      item: "Brush teeth"
      status: completed
```

The `not_from` and `not_to` lines matter: a toothbrush coming back into range
changes state from `unavailable`, and that must not tick the chore.

Notes:

- A routine done more than once a day ("Brush teeth" for morning and night) is
  one item. The hub decides which part a tick is for by the time of day, and
  refuses a tick when the routine has no part at that time; the automation's
  trace shows the hub's words. The item reopens by itself when the next part
  starts, so the night tick works without any reset.
- When two chores share a name, use the item's uid instead of its name in
  `todo.update_item`. Get the uid from the `todo.get_items` action.

## What it doesn't do

- It doesn't add or remove chores. Do that in the hub.
- Up for grabs chores (nobody's) are on no list.
