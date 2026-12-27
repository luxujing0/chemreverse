# Design

## Source of truth
Active · 2026-12-27. Applies to the study workspace, library, spectrum controls and shared navigation. References include [README](README.md), [practice rules](PRACTICE.md), [stereochemistry](STEREO_GRADING.md), [App](frontend/src/App.tsx), [theme](frontend/src/index.css) and the case, tutor and knowledge pages. Reviewed the default learner at 1360 and 390 px. The mobile header clipped navigation and the library duplicated a thousand-entry selector. No separate design library is required.

## Brand
氢语者 · ChemReverse. A calm, precise study environment. A single spectral line identifies the app. The decorative stack of traces on the home page has no scale or chemical meaning. Keep all case data and sources in the exercise workspace.

## Product goals
Make the next practice step obvious. Give the graph and hypotheses the most space. Keep the first viewport easy to scan, with fewer competing controls. Retain grading, provenance and student progress.

## Personas and jobs
A new learner takes a short diagnostic or tries a spectrum. A returning learner practises a target skill, revisits feedback or compares spectra. An instructor uses the classroom tools. A shared device can switch between profiles.

## Information architecture
The top bar holds study destinations, the lab, reference material and the active profile. Group account actions, theme, help and service status in the profile menu. Keep a single searchable case library. Quick access on phones switches between the spectrum, the answer, notes and help without replacing the current exercise.

## Design principles
Give one next action a solid fill. Use compact text links, lists and disclosure controls for secondary actions. Preserve the learner's work across view switches. Show the experimental or teaching source and unknown measurement conditions at all times. Never reveal the target or DOI before review.

## Visual language
Use deep blue ink, sea green for action and focus, muted blue-grey for metadata and warm tones for rewards and caution. Paper mode uses dark ink on a cool off-white surface. Use the system Chinese sans-serif stack and tabular figures. Aim for 14–16 px reading text, 12–13 px secondary text and 16–24 px spacing. Soft corners define surfaces, thin dividers separate list rows. Reserve shadows for elevation. Use simple line icons, minimal motion and clear selection marks.

## Components
Shared variables and button variants live in [index.css](frontend/src/index.css). Use `.cr-panel` for a section, `.cr-btn` plus `.cr-btn-primary`, `.cr-btn-secondary` or `.cr-btn-quiet` for actions, and `.cr-segmented` for mutually exclusive modes. Keep tab and disclosure states available to assistive technology. Preserve the contrasting dark background behind molecule drawings.

## Accessibility
Target WCAG 2.2 AA, including visible focus, useful button names and non-colour status cues. Design for touch targets of 40–44 px where space permits. Escape dismisses menus. Support reduced motion and keyboard navigation.

## Responsive behavior
Keep desktop navigation on one line when space permits. Use compact, fully visible labels on narrow screens. Stack panels and keep primary controls in reach. At 1024 px and up, show spectrum and answer side by side. At smaller widths use an in-page shortcut bar with safe-area spacing. Test at 320, 390, tablet and desktop widths.

## Interaction states
Preserve loading feedback, explicit retry, disabled actions and saved answers. Separate empty learning history from low mastery. Make a tour available on demand without interrupting work. Show unavailable scientific tools with a reason. Keep withdrawn history visible and inactive.

## Content voice
Write short, concrete Chinese labels. Keep technical notation such as ¹H, ¹³C, δ, ppm, J, IHD and SMILES. Explain what the learner can do next. Distinguish rule-based help, inferred assignments and experimental observations.

## Implementation constraints
React, TypeScript, Tailwind CSS and existing Lucide icons. No new external fonts or packages. Verify public controls with Vitest and check both themes in a browser. Follow [release checks](DEPLOY.md).

## Open questions
- [ ] Product owner may revisit the relative priority of diagnosis and free practice after observing first-time learners. Both remain available.
