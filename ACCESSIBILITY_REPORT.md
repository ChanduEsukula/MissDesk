# Accessibility review

The Chrome Playwright run used [axe](https://playwright.dev/docs/accessibility-testing) with wcag2a, wcag2aa, wcag21aa and wcag22aa tags. It reported zero violations on the landing page, light and dark assistant empty states, and open evidence drawer. The test logs findings rather than enforcing a compliance threshold.

Keyboard coverage included Control+K, Meta+K, command search, Escape, text entry and keyboard-accessible native controls. Native modal dialogs provide focus containment. Feedback uses a live region and icon controls have accessible names. Evidence warnings include text. Text accompanies charts. The reduced-motion viewport run checked shell and page widths from 360 to 1920 px. The graph supports fitting and internal scrolling.

No WCAG compliance claim is made. Screen reader behavior, hardware phone keyboards, all possible message lengths, browser zoom and full keyboard-only navigation were not independently tested. Some compact targets and graph labels merit manual review. Dialog restoration when a route unmounts its trigger also needs manual testing.
