# Accessibility Statement — Sideline

_Last updated: December 9, 2026_

Sideline is an independent fan project, and we want everyone to be able to use it, including people who rely on screen readers, keyboard navigation, magnification or voice input.

## Our goal

We aim to meet the [Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/) at Level AA.

## What we do

- **Automated checks on every change.** Each update to the app is tested with [axe-core](https://github.com/dequelabs/axe-core) against WCAG 2.2 A and AA rules on every screen, on desktop and on phones.
- **Keyboard use.** The consent screen and main features are tested to work with a keyboard alone.
- **Screen readers.** Buttons have plain spoken names, new answers are announced through a polite live region, and charts come with a text description and a data table.
- **Phones.** The layout is tested on 15 phone profiles (iPhone and Android, upright and sideways) with touch targets sized for fingers.

## Known limitations

- Parts of the interface come from Streamlit, the open-source framework the app is built on, and some of its built-in controls are outside our direct control.
- Answers are written by an AI model and may occasionally use formatting (such as wide tables) that is harder to follow with assistive technology.
- Voice input depends on your browser's microphone support.

## Report a barrier

If something in Sideline is hard or impossible for you to use, please tell us. Open an issue on the project's GitHub repository with the title **"Accessibility:"** followed by a short description. Helpful details include the page or feature, what happened, and the browser and assistive technology you use (for example, Safari with VoiceOver).

We aim to reply within 5 business days and to fix confirmed barriers as quickly as we can. If you'd like the information you were trying to reach in another way, say so in your report and we'll help.

## Review

We review this statement whenever the app changes in a way that affects accessibility, and at least once a year.
