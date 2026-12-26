# Clypeus Vigilans product direction

## Audience and primary task

The user has a Windows or Linux computer with a strict resource budget. They
need to see what the sensor is observing, scan a selected path and decide what
to do with a finding. The dashboard leads with status, scanning and activity.

## Identity

Clypeus Vigilans represents a shield carrying an event path. The mark combines a
shield with three signal nodes. Red identifies risk, orange asks for review and
yellow marks attention. The memorable product decision is to show process
relationships next to resource use so the recommendation has a visible reason.

## Visual system

- Paper `#FBFAF9` for the main surface.
- Ink `#1B1A1A` for text and navigation.
- Signal red `#D63C2C` for actions and risk.
- Route orange `#E68825` for activity and secondary navigation.
- Signal yellow `#F3C84B` for pending review.
- Confirmation green `#2E9364` only for verified states.

The interface uses a native system sans-serif stack to avoid font downloads.
Buttons use explicit verbs. Focus is visible with a keyboard. Status is always
expressed with text as well as color.

## States

The interface covers loading, success, error, empty, paused, focus and reduced
motion. Scanning stays indeterminate until the service returns a result. There
is no artificial progress animation. The empty quarantine state offers the next
safe action. API errors explain what happened and leave the task available.

## Accessibility and performance

The dashboard includes visible focus, keyboard switches, ARIA labels, mobile
layout and `prefers-reduced-motion`. The logo is local SVG and the packaged
application does not depend on remote images.

## Open assumptions

The browser allowlist is stored locally and is ready for a browser adapter. It
does not intercept browser traffic yet. The background-widget setting is stored,
while a native tray widget remains a later iteration. The packaged executable
uses a local web dashboard as its GUI to keep memory use low.
