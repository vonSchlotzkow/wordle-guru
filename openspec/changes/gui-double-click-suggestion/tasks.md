# Tasks

## 1. Single-Click Suggestion Takeover in Flet GUI

- [x] 1.1 Update `SuggestionArea` in `src/wordle_guru/gui/main.py` to set `scroll=ft.ScrollMode.AUTO` and `expand=True` on `self.table` and place it directly inside `SuggestionArea.content`'s `ft.Column` (removing the redundant outer scrolling `ft.Column`), and verify `SuggestionArea.table.scroll == ft.ScrollMode.AUTO`, `SuggestionArea.table.expand is True`, and `self.table` is a direct child of `SuggestionArea.content.controls`.
- [x] 1.2 Confirm `WordleGuruApp._build_suggestion_rows()` wires `on_tap` (with `on_double_tap is None` and `on_select_change is None`) and `WordleGuruApp.select_suggestion()` only prefills `next_guess`, clears `error_text`, and calls `_safe_update()` without focusing `next_guess` (no code change required beyond verifying).
- [x] 1.3 Update tests in `tests/test_gui.py` covering `DataTable` scrolling mode, invoking a row's `on_tap` handler to prefill `next_guess` without auto-submitting or scheduling focus (even when mounted on a fake page), and verifying `on_double_tap` and `on_select_change` are `None`; verify with `.venv/bin/pytest tests/test_gui.py`.

## 2. Release Note and Backlog

- [x] 2.1 Add a concise Reno release note under `releasenotes/notes/` documenting that tapping/clicking a suggestion row in the Flet GUI now works by enabling `DataTable` scrolling mode and prefills the next-guess input without focusing it, and verify with `.venv/bin/reno lint`.
- [x] 2.2 Check off the suggestion-selection item in `BACKLOG.md` and note that the GUI uses single-click prefill (mobile-friendly).

## 3. Verification

- [x] 3.1 Run `.venv/bin/pytest tests/test_gui.py` and `.venv/bin/ty check` (plus ruff / lint check if installed) and verify all checks pass.
- [ ] 3.2 Manually verify in the launched GUI (`wordle-guru-gui`): the suggestions table scrolls with a fixed header and clicking a row prefills `next_guess` without submitting or forcing focus. (If headless/no interactive display is available, note manual UI check as pending for the user.)

## Workflow follow-up

- Archive the change after review and verification are complete.
