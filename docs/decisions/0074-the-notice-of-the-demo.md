# ADR-074: The demo opens with a notice from the deployment's file; Archiwista has no terms page

**Date:** 2026-12-24
**Status:** accepted; applies [ADR-073](0073-the-demo-mode.md), amends [ADR-054](0054-nogat-gui-kit.md) (the terms files leave) and [ADR-055](0055-provider-attribution.md) (the dialog of the providers' lines links no terms)

**Context:** Archiwista kept a copy of the ecosystem's terms template, which it never served: it runs for one person or a team on a local network. A public demo has visitors, who must be told who runs it, what becomes of their address and on what terms the data come. That text belongs to whoever runs the demo, not to a public repository.

**Options:**
- A) Keep the template and fill it from settings. Rejected: a text about an operator and its processors is the operator's own, and a template invites publishing an unread one.
- B) An HTML file of the deployment, served as it is. Rejected: it would run in the page's origin.
- C) A Markdown file of the deployment, read on the server and given to the page as plain blocks (chosen).

**Decision:** C.

1. `notice` of `[demo]` is the absolute path of a UTF-8 text file of at most 64 KiB. It is required with `enabled = true`; without a readable file with text in it `archiwista serve` refuses to start (`io_error`, reason `demo_notice_unusable`), and a file lost later closes the demo.
2. Every visit, not only the first, opens with the notice, before the page loads the map, whose tiles another provider serves. The page keeps nothing about it. „Wersja demonstracyjna” in the top bar shows it again.
3. The server reads the file at each visit and gives its headings, quotes, lists, paragraphs and links as blocks of plain strings (`demo/notice.py`). The page inserts them as text, so HTML in the file is shown, not run. A link goes to `http`, `https` or `mailto` only; another address stays as written.
4. The terms files `nogat-terms*` are removed with the parts of `<nogat-app-menu>` and `<nogat-sources>` that linked a terms page. The lines the providers' terms require stay where they are (ADR-055).

**Consequences:** Neither the code nor the tests hold a notice's text. A changed file shows at the next visit, without a restart.
