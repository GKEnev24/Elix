# Elix – Test report

This report lists what is tested, how to run the tests, and the results of the runs made on 24 November 2026. Every number here comes from a run that was actually made. Nothing is estimated.

> **Update, 4 December 2026.** The journal was removed from the app after this report was written, together with its tests (`tests/test_api_journal.py` and the journal parts of other test files). Rows below that name those tests describe the run of 24 November. A new run of the whole suite on SQLite (Linux, Python 3.13) gave **574 passed, 7 skipped (the live AI tests), 0 failed**.

## 1. Test environment

| Item | Value |
|---|---|
| Code tested | commit `95127ec` (a clean checkout, without uncommitted work) |
| Operating system | Windows 11 Home |
| Python | 3.14.5 |
| Test tools | pytest 9.2.0, pytest-cov 7.1.0 (coverage 7.17.5) |
| Databases | SQLite in memory, and PostgreSQL 18.7 (local, database `elix_test`) |
| AI model | **not called.** The 7 live AI tests (`tests/test_ai_live.py`, marker `live`) are skipped unless `ELIX_LIVE_AI` is set. Every other AI test uses a fake model client. |

## 2. How to run the tests

From the project folder, with the virtual environment active:

```
pip install -r requirements.txt
pip install pytest-cov                      # only needed for the coverage figures
python -m pytest -q                         # whole suite on SQLite (in memory)
python -m pytest -q --cov=app --cov-report=term
```

On PostgreSQL, point the tests at an empty database. The tests create and drop the tables themselves, so use the superuser account, not the restricted app role:

```
set TEST_DATABASE_URL=postgresql+psycopg://postgres:PASSWORD@localhost:5432/elix_test
python -m pytest -q --cov=app --cov-report=term
```

Only the live model tests need the model running in Ollama:

```
set ELIX_LIVE_AI=1
python -m pytest -q -m live
```

Database migrations are checked with:

```
flask db upgrade
flask db check          # "No new upgrade operations detected." = models and migrations match
```

## 3. Results

| Run | Passed | Failed | Skipped | Duration | Coverage of `app/` |
|---|---|---|---|---|---|
| SQLite (in memory) | **526** | 0 | 7 (live AI) | 75.7 s | **96%** (6546 statements, 267 not run) |
| PostgreSQL 18.7 | **526** | 0 | 7 (live AI) | 177.9 s | **96%** (6546 statements, 268 not run) |

`flask db check` on the PostgreSQL database `elix`, at migration head `1c8b28e4d7e5`, reported "No new upgrade operations detected."

Warnings: the SQLite run printed 263 `ResourceWarning: unclosed database` messages. They come from the in-memory SQLite connections that test apps open, and do not affect any result. The PostgreSQL run printed no warnings.

### 3.1 Coverage per package (SQLite run; PostgreSQL differs by one statement in `app/schemas`)

| Package | Statements | Not run | Coverage |
|---|---|---|---|
| `app` (app factory, config, errors, security) | 315 | 14 | 95.6% |
| `app/ai` (analysis, chat, insights wording, crisis check) | 1373 | 38 | 97.2% |
| `app/blueprints` (routes) | 1180 | 72 | 93.9% |
| `app/i18n` (BG/EN texts loader) | 150 | 16 | 89.3% |
| `app/models` (database tables) | 381 | 3 | 99.2% |
| `app/repositories` (all database queries) | 1123 | 19 | 98.3% |
| `app/schemas` (request and response validation) | 661 | 2 | 99.7% |
| `app/seed` (demo and jury data) | 258 | 11 | 95.7% |
| `app/services` (page data, reports, reminders) | 1105 | 92 | 91.7% |

### 3.2 Slowest tests (PostgreSQL run)

The slowest tests build full six-week demo users for the jury accounts: `test_db_seed.py::test_jury_accounts` (3.6 s), `test_jury_command_works_in_production` (2.6 s) and `test_api_jury.py::test_jury_accounts_are_separate_from_each_other` (2.6 s).

## 4. What is tested and how

533 tests in 32 files: 526 run without the model, plus 7 live tests.

| Area | Files | Tests | How |
|---|---|---|---|
| Database: models, constraints, repositories, user scoping, export and deletion, seed | `test_db_*.py` (4) | 162 | Each test runs on a fresh database, on SQLite and on PostgreSQL. Rows are written through the repository functions, and the results and the stored rows are checked. |
| API and pages | `test_api_*.py` (19) | 155 | The Flask test client calls the real routes with signed-in users, checking status codes, JSON, HTML, headers and cookies. |
| User interface: BG/EN texts, page rendering, scripts | `test_ui_*.py` (3) | 56 | Every page is rendered in Bulgarian and English. The tests check that both languages have the same keys, that no text key is missing, and that no script puts user text into `innerHTML`. |
| AI: analysis, chat, crisis check, insight wording, limits, cache | `test_ai_*.py` (6) | 153 + 7 live | A fake model client returns valid, invalid and failing answers. The 7 live tests (skipped in this report) call the real model. |

### 4.1 Requirement → tests

| Requirement | Tests (file::test) |
|---|---|
| Registration, login, logout, password reset, change password | `test_api_auth::test_register_signs_in_and_creates_settings`, `test_register_rejects_bad_input_and_duplicates`, `test_login_logout`, `test_password_reset_flow`, `test_change_password`, `test_api_schemas::test_register_needs_a_long_enough_password` |
| Login and abuse rate limits | `test_api_auth::test_login_is_rate_limited`, `test_api_production::test_failed_logins_lock_the_email`, `test_register_and_reset_are_limited`, `test_ai_routes_are_limited_per_user`, `test_ai_concurrency_cap`, `test_body_size_limit`, `test_api_privacy_page::test_pin_guessing_is_limited` |
| CSRF protection | `test_api_auth::test_csrf_is_required_for_changes` |
| Security headers, CSP, cookies | `test_api_health::test_security_headers`, `test_api_pages::test_csp_header`, `test_api_render::test_security_headers_are_unchanged`, `test_api_security::test_session_cookie_flags`, `test_api_security::test_api_answers_are_not_cached`, `test_api_production::test_production_turns_off_debug_and_secures_cookies` |
| Errors never reveal internals | `test_api_security::test_errors_never_leak_internals`, `test_api_production::test_errors_show_no_stack_trace`, `test_api_health::test_unknown_api_route_answers_with_json` |
| One user never sees another user's data | see section 5 |
| Data export and deletion | see section 5 |
| AI only with consent | `test_api_journal::test_without_consent_nothing_goes_to_the_model`, `test_db_scoping::test_ai_cache_upsert_freshness_and_consent` |
| Mood tracking, calendar, own emotions | `test_api_moods::test_create_and_list`, `test_pagination`, `test_update_and_delete`, `test_validation`, `test_calendar`, `test_custom_emotions` |
| Quick check-in and streak | `test_api_checkin::test_one_tap_checkin`, `test_checkin_limits`, `test_streak_on_the_dashboard`, `test_db_features::test_quick_checkin_and_streak` |
| Journal, search (Cyrillic), filters, AI analysis, user correction | `test_api_journal::test_entry_is_analysed_with_consent`, `test_list_search_and_filters`, `test_confirm_and_correct`, `test_failed_analysis_keeps_the_entry_and_can_be_retried`, `test_db_repositories::test_journal_list_search_filters_and_pages` |
| AI output validated, unknown keys dropped, model failure never crashes a request | `test_ai_core::test_analysis_valid_output_bg`, `test_analysis_valid_output_en`, `test_analysis_drops_unknown_keys_and_tidies_values`, `test_analysis_retries_once_on_bad_output`, `test_analysis_raises_when_model_is_down`, `test_ai_features::test_model_failure_falls_back_and_never_raises` |
| Crisis safety (helpline instead of tips) | `test_ai_core::test_crisis_phrases_are_found`, `test_keyword_crisis_wins_over_the_model`, `test_api_journal::test_crisis_entry_shows_no_tips`, `test_api_moods::test_crisis_note_is_flagged`, `test_api_checkin::test_checkin_flags_a_crisis_note`, `test_api_chat_log::test_no_log_in_a_crisis` |
| Assistant does not diagnose | `test_ai_chat::test_system_questions_get_a_fixed_refusal_without_the_model`, `test_clinical_words_are_rewritten`, `test_chat_prompt_is_a_neutral_tracker` |
| Statistics, Mood Map, PDF report | `test_api_stats::test_stats_endpoints`, `test_mood_map`, `test_pdf_report`, `test_dashboard`, `test_db_repositories::test_stats`, `test_period_bundle_matches_the_single_functions` |
| Insights: worded as associations, with sample sizes, "not enough data" when too few days | `test_api_insights::test_insights_on_demo_data`, `test_not_enough_data_for_a_new_user`, `test_ai_features::test_insight_never_claims_a_cause`, `test_not_enough_data_says_so`, `test_ui_round::test_insight_wording_never_says_causes`, `test_db_features::test_grouped_insights`, `test_insights_say_when_there_is_not_enough_data` |
| Personal experiments | `test_api_experiments::test_start_tick_and_stop`, `test_result_with_enough_days`, `test_db_features::test_experiment_result_with_and_without_enough_data` |
| School life: tests, exams, exam period | `test_api_school::test_create_list_update_delete`, `test_exam_countdown_on_the_dashboard`, `test_api_stats::test_exam_period_in_daily_factors`, `test_db_features::test_trend_and_test_weeks` |
| Reminders and notifications | `test_api_notifications::test_due_reminders_once_per_day`, `test_master_switch_and_scheduler_job`, `test_api_experiments::test_evening_reminder_for_an_unticked_experiment` |
| Bulgarian and English everywhere | `test_ui_base::test_both_locales_have_the_same_keys`, `test_no_empty_texts`, `test_ui_pages::test_page_renders` (every page, both languages), `test_every_text_key_used_in_scripts_exists`, `test_api_auth::test_messages_follow_the_language_cookie` |
| No unsafe HTML from user text | `test_ui_pages::test_scripts_never_put_text_in_inner_html`, `test_api_render::test_page_data_is_escaped_inside_the_script_block` |
| Pages never wait for the model | `test_api_render::test_pages_never_call_the_model`, `test_ai_cache::test_no_page_render_calls_the_model` |
| Production mode (secret key, hosts, proxy, demo off) | all 18 tests in `test_api_production.py` |
| Jury accounts | `test_api_jury::test_every_jury_account_signs_in_on_production`, `test_jury_accounts_are_separate_from_each_other`, `test_db_seed::test_jury_accounts`, `test_jury_command_works_in_production` |
| Demo data shows its patterns | `test_db_seed::test_demo_data_shows_the_patterns`, `test_demo_shows_experiments_streak_and_test_weeks` |
| Database rules (ranges, allowed values, unique rows, cascades) | `test_db_repositories::test_invalid_rows_are_rejected` (12 cases), `test_intensity_range_is_checked`, `test_one_factors_row_per_day`, `test_db_features::test_experiment_constraints`, `test_db_scoping::test_ai_cache_constraints` |
| No known passwords in code | `test_db_seed::test_no_password_is_written_in_the_code`, `test_no_known_password_without_env` |
| Query count does not grow with history | `test_db_repositories::test_queries_do_not_grow_with_history`, `test_dashboard_bundle`, `test_streak_and_active_days` |
| Installable app (PWA) without caching private pages | all 7 tests in `test_api_pwa.py`, `test_ui_round::test_service_worker_never_caches_api_or_pages` |

## 5. Data protection evidence

### 5.1 One user never sees or changes another user's data

Every database function takes the signed-in user's id and filters by it. This is proved in two layers.

**Repository layer**, `tests/test_db_scoping.py`: 101 tests, all passed on SQLite and PostgreSQL.
- `test_every_public_function_is_in_this_file` fails if any public repository function is not covered by the cross-user tests below.
- `test_another_users_ids_are_not_found`: 32 cases. User B calls every function that takes a row id with user A's ids, and each one answers "not found". A's data is checked to be unchanged afterwards.
- `test_reads_never_show_another_users_rows`: 53 cases. Every reading function, called as B, returns nothing of A's: lists, statistics, insights, export, counts, AI results.
- `test_writes_for_one_user_leave_the_other_alone`: every writing function is run as B, including deleting B's data and account, and A's full export is compared before and after.

**API layer:**
- `test_api_security::test_user_a_cannot_reach_user_b`
- `test_api_moods::test_other_users_cannot_see_or_change`
- `test_api_journal::test_journal_is_private`
- `test_api_insights::test_insights_are_private`
- `test_api_school::test_events_are_private`
- `test_api_notifications::test_other_users_notifications_are_hidden`
- `test_api_render::test_pages_are_private_to_their_user`
- `test_api_privacy_page::test_counts_are_per_user`
- `test_api_jury::test_jury_accounts_are_separate_from_each_other`

All passed.

### 5.2 Export ("Download all your data")

- `test_db_scoping::test_export_covers_every_table` lists every database table and where it appears in the export. It fails if a new table is added without being exported. The only table left out on purpose is password reset tokens, because they are secrets. The test also checks the export contains no password or token.
- `test_api_auth::test_privacy_consent_and_export` downloads the export through the API.

Both passed.

### 5.3 Deletion

- `test_db_scoping::test_wipe_and_delete_cover_every_table` checks table by table:
  - "delete my data" leaves only the account and its settings;
  - "delete my account" leaves nothing of that user;
  - a second user's rows are unchanged in both cases.
- `test_db_repositories::test_deleting_a_user_removes_everything` checks that deleting a user removes all their rows, both through the app's own delete and through the database's own cascade.
- `test_api_auth::test_delete_data_keeps_account` and `test_delete_account_needs_password` cover the same through the API; deleting the account needs the password.

All passed.

### 5.4 What the privacy page tells the user (English version; the Bulgarian text says the same)

- "Your data stays on this computer. Everything is in the database on this computer."
- "The model runs on this computer. Nothing from your entries is sent to outside services. You can turn AI analysis off at any time."
- A count of what is stored, per kind: check-ins, journal entries, conversations, messages, daily factors, experiments, school events, goals, own emotions, corrected emotions, AI results.
- "Download all your data. The download is a JSON file. Deleting removes everything and can't be undone."
- An optional app lock: a PIN asked for after 5 minutes without use, for shared computers.

When AI consent is turned off, the stored AI summaries and suggestions are deleted too (`test_db_scoping::test_ai_cache_upsert_freshness_and_consent`).

## 6. Performance

All timings below were measured on the developer computer as one heavy test user: 2 years of daily data, two entries a day. The test database held 201 users, 37,460 journal entries, 37,460 check-ins and 120,600 chat messages. Each page's data routes were called 6 times through the Flask test client after a real sign-in; the first run only warms caches, and the table shows the median of the other 5.

| Page | Before the optimisation (17 Nov 2026) | Now (commit `95127ec`) |
|---|---|---|
| Dashboard | 30.1 ms · 37 queries | 22.4 ms · 25 queries |
| Mood (history + calendar) | 11.1 ms · 9 | 14.5 ms · 9 |
| Journal list | 5.7 ms · 5 | 6.5 ms · 5 |
| Journal search | 6.5 ms · 5 | 7.5 ms · 5 |
| Statistics (5 data calls) | 123.1 ms · 65 | 26.2 ms · 21 |
| Mood Map | 52.0 ms · 36 | 35.9 ms · 21 |
| Activities | 4.4 ms · 4 | 5.7 ms · 4 |
| Settings | 5.1 ms · 7 | 8.7 ms · 7 |
| Assistant (conversation list) | 17.7 ms · 34 | 6.8 ms · 4 |

Runs vary by a few milliseconds, and the pages have gained features since 17 November. The clear changes are in the query counts and in statistics, Mood Map and assistant. Individual measurements from the same work:

| Change | Before | After |
|---|---|---|
| Streak count (read only timestamps instead of a year of full entries) | 69.4 ms | 3.7 ms |
| Conversation list (count messages in one query) | 13.4 ms · 31 queries | 0.8 ms · 1 query |
| Month statistics (load once, compute everything) | 8.0 ms · 15 queries | 2.1 ms · 3 queries |
| Check-ins of a 30-day period, after setting the planner for SSD storage (`random_page_cost = 1.1`, in migration `5cf3bc98b874`) | 4.54 ms | 0.12 ms |

`EXPLAIN ANALYZE` on the main page queries showed every query using an index after these changes. No other index was missing.
