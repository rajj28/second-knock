# The brief, line by line

Where each demand is met and what proves it. "Test" names are functions in `tests/`.

| The brief says | Code | Test or proof |
|---|---|---|
| **M2** retries and backoff | `tms/client.py` | `test_reads_retry_through_every_fault`, `test_read_gives_up_inside_its_budget` |
| rate limiting | `tms/client.py` | `test_limiter_with_eight_threads`, `test_limiter_keeps_places_for_live_chats`, `test_429_pauses_the_key` |
| pagination | `tms/client.py`, `intake.py` | `test_pagination_does_not_miss_rows_while_ndrs_close`, `test_most_polls_read_only_the_newest_pages` |
| idempotent write-backs, no double reschedules | `tms/writer.py`, unique index in `store.py` | `test_600_random_fault_runs`, `test_two_threads_sending_one_write_post_once`, `test_two_chats_about_one_parcel_book_once` |
| "loses the response to a write that succeeded" | `tms/writer.py` | `test_lost_answer_is_checked_not_resent`; on the live page: play "The courier system loses an answer"; `evals/ablation.py` shows what each protection is worth |
| **M3** the right conversation per failure reason | `agent/decide.py`, `agent/texts.py` | `test_edge_cases.py`, `evals/` |
| the customer's language | `agent/rules.py`, `agent/say.py` | `test_reader.py` with about 1,400 single messages in `tests/phrases/meanings.txt`, `test_unknown_language_gets_a_second_one` |
| new slot, corrected address with pincode check, landmark, prepaid | `agent/decide.py`, `agent/address.py` (`spoken.py` cuts the talk off, `rename.py` and `amend.py` read corrections) | `test_an_address_and_a_day_go_out_in_that_order`, `test_a_refused_address_is_asked_again_and_nothing_is_booked_to_it`, `test_prepaid_and_return` |
| confirms it back | `agent/decide.py` | `test_nothing_is_written_without_a_yes`, `test_a_new_slot_is_booked_only_after_the_yes` |
| one reminder | `followup.py` | `test_ladder_goes_in_order_and_only_once` |
| closes politely on refusal or abuse | `agent/decide.py` | group `close_politely` in `evals/` |
| **M4** outcomes update the TMS | `agent/turn.py`, `tms/writer.py` | `test_the_tms_shows_the_booking_as_soon_as_the_hook_answers` |
| our bookings and the TMS agree | `audit.py`, every two minutes | `tests/test_audit.py` |
| timeline of every event | table `event`, desk view | `test_the_history_is_in_plain_words`, `test_conversation_view_masks_and_merges` |
| what the customer asks or complains about on the way | `agent/rules.py`, `agent/decide.py` | `test_everyday.py`, `test_an_upset_customer_gets_one_apology_and_then_help`, `test_edge_cases.py` |
| **M5** live list with filters | `api/desk.py`, `List.tsx` | `test_list_filters_and_counts` |
| conversation view, human takeover | `api/desk.py`, `Parcel.tsx` | `test_a_person_takes_over_writes_and_hands_back`, `test_after_the_hand_back_the_agent_answers_what_was_written_meanwhile`, `test_two_people_do_not_work_on_the_same_customer` |
| the desk reads and answers in any of the four languages | `agent/turn.py`, `agent/model.py` | `test_the_desk_reads_a_chat_in_english`, `test_a_reply_written_in_english_comes_back_in_their_language`, `test_what_the_desk_may_not_have_translated` |
| contacted, resolved, rescued %, time to resolve | `metrics.py`, `Results.tsx` | `test_metrics_by_hand`, `test_time_counts_from_the_failed_attempt` |
| **M6** personal data masked in AI prompts; logs hold no names, addresses or messages, and phone numbers, emails and keys are masked | `safety.py` | `test_the_ai_never_sees_who_or_where`, `test_logs_are_masked_down_to_the_traceback`, `test_logs_hold_no_secrets_and_no_customer_details` |
| never promises refunds or discounts | `safety.py`, `agent/texts.py` | `test_none_of_our_own_texts_promises_money`, `test_promises_of_money_are_caught`, `test_the_desk_cannot_promise_money` |
| "STOP" opts the customer out | `agent/turn.py`, table `opt_out` | `test_stop_is_confirmed_once_and_then_silence`, `test_stop_during_a_slow_turn_silences_that_turn`, `test_opted_out_people_are_skipped`, `test_no_reminder_and_no_call_after_someone_else_settled_it` |
| **G1** test runner on the 300 samples, cost per rescue | `evals/run.py` | `python -m evals.run`, desk → Results |
| **G2** tone, allowed actions, languages per brand | table `brand`, `Brands.tsx` | `test_brands`, `test_save_updates_the_same_row_and_logs_once` |
| **Bonus** voice call when nobody replies | `voice/` | `test_keys_on_the_call`, `test_answer_reads_the_menu_in_the_customers_language`. The call rings in the browser. A trial line rings our own test phone |
| pincode serviceability check | `tms/client.py`, `agent/turn.py` | `test_get_ndr_and_pincode_cache`, `test_a_refused_address_is_asked_again_and_nothing_is_booked_to_it` |
| replies in Tamil or Hindi script | `agent/texts.py` | `test_every_line_exists_in_all_languages_and_says_no_money_or_hours` |
| **Client** never write after STOP, no phone numbers to the AI | see M6 | see M6 |
| dates: today to 3 days ahead, no Sundays, three slots | `agent/calendar.py`, `agent/when.py` | `test_edge_cases.py` on every weekday |
| "If they insist, we mark RTO" | `agent/decide.py` | group `rto` in `evals/` |
| **Hooks** exact paths and shapes, answer after the write | `api/hooks.py` | `test_the_hooks_have_exactly_the_shape_from_the_brief`, `test_the_hooks_talk_at_night_and_ignore_the_pilot`, `test_twelve_customers_at_once_on_one_key_all_get_their_booking`; against the live link: `python -m evals.live <link>` plays ten customers and reads the TMS |
