---
name: garmin-connect
description: "Read and act on a person's Garmin Connect data through the open-source Garmin MCP server (Taxuspt/garmin_mcp): sleep, HRV, training readiness and load, activities, health trends; create, check, schedule and send structured run, walk/run and strength workouts to a Garmin watch. Also how to install and log in to that server. Use whenever the user mentions Garmin, their watch or Garmin Connect, or asks about their training, sleep or recovery data."
---

# Garmin Connect

Last checked: 2026-12-22, against garmin_mcp commit 479a332 (161 tools) and a
Forerunner watch.

You work through the Garmin MCP server's tools. Your client may prefix their
names (`garmin__get_sleep_data`, `mcp__garmin__get_sleep_data`); the names
below are the bare ones.

## First: is the server connected?

- **No Garmin tools at all:** the server isn't installed in this app. Walk the
  user through [references/setup.md](references/setup.md), one step at a time,
  in plain words.
- **Tools exist but every call fails with a login or token error:** the
  saved login is missing or expired (it lasts about six months). The user
  runs the login command again (in setup.md), then restarts the app.
- **One call fails, others work:** Garmin's unofficial API is flaky
  (403s, timeouts). Retry once, then say what you couldn't get.

## Ground rules

- **Check the account, not your memory.** Before saying a workout exists,
  was sent, or is scheduled, look it up (`get_workouts`,
  `get_scheduled_workouts`). Earlier chats can be out of date: it may have
  been deleted or changed since.
- **Reading is free; writing needs a request.** Create, change, schedule,
  send or delete only what the user asked for, and say what you're about to
  do first when it's more than they literally said.
- **Deleting:** `delete_workout`, `delete_activity` and friends preview
  first and act only with `confirm=true`. Delete only something the user
  named, or a test you made yourself in this conversation.
- **Account settings** (heart-rate zones, nutrition goals) change only on an
  explicit request.
- Don't schedule or send a workout the user only wanted to see. Show it
  first when they say "draft", "plan" or "what would…".
- This is personal health data: use it to answer, don't repeat more of it
  than the answer needs.

## Reading data

Dates are `YYYY-MM-DD` in the user's local time. Before talking about zones
or distances, check `get_heart_rate_zones` and `get_unit_system` so numbers
match what the user sees in the app.

| The user asks about | Start with |
| --- | --- |
| How did I sleep / last week's sleep | `get_sleep_summary`, `get_sleep_summary_range` (details: `get_sleep_data`) |
| Recovery, readiness, "should I train today" | `get_training_readiness`, `get_morning_training_readiness`, `get_hrv_data`, `get_body_battery`, `get_recovery_time_remaining` |
| Training load, fitness trend | `get_training_status`, `get_training_load_trend`, `get_training_load_balance`, `get_vo2max_trend`, `get_endurance_score` |
| Races and records | `get_race_predictions`, `get_personal_record` |
| Recent runs, rides, sessions | `get_activities_by_date` or `get_activities`, then `get_activity`, `get_activity_splits`, `get_activity_hr_in_timezones` |
| A day at a glance | `get_user_summary`, `get_stats`, `get_daily_steps`, `get_stress_summary`, `get_heart_rates_summary` |
| Trends over weeks | `get_stats_range`, `get_hrv_trend`, `get_weekly_steps`, `get_weekly_stress`, `get_weekly_intensity_minutes`, `get_progress_summary_between_dates` |
| Weight, body composition | `get_weigh_ins`, `get_body_composition` |
| Food and calories (if they log food in Garmin) | `get_nutrition_summary_between_dates`, `get_energy_balance` |
| Their watch | `get_devices`, `get_primary_training_device`, `get_device_last_used` |

How to read it well:

- **Trends over single days.** Compare 7-, 14- and 28-day windows; one bad
  night or one high-stress day is noise.
- **Treat estimates as estimates:** calories burned, body fat, VO2 max, race
  predictions and sleep stages are the watch's model, not measurements.
- **Say when data is missing** (watch not worn, not synced) instead of
  filling the gap, and don't read a missing day as a zero.
- Ask for the narrowest date range that answers the question. Range tools
  fetch day by day (three months of sleep takes minutes), and the detailed
  per-minute tools return a lot.

## Workouts

The raw format and its codes: [references/workout-format.md](references/workout-format.md).
Two tested examples to copy (strength circuit, free-effort run/walk):
[references/workout-examples.md](references/workout-examples.md).

**1. Agree on the workout.** Sequence, rounds, how each step ends (time,
distance, reps, or a lap-button press), any intensity target, and whether
they want it in the library only, on the calendar for a date, or on the
watch. Check `get_workouts` for one with the same name.

**2. Pick the simplest tool that fits exactly.**

| Workout | Tool |
| --- | --- |
| Steady run, run intervals, walk/run, swim, steady walk | `create_run_workout`, `create_run_interval_workout`, `create_walk_run_workout`, `create_swim_workout`, `create_z2_walk_workout` |
| Strength: separate exercises, each for N sets of reps | `create_strength_workout` |
| Strength circuits (rounds of several exercises), timed holds, lap-button steps, free-effort run/walk, anything unusual | `upload_workout` with the raw format |
| Several workouts at once | `upload_workouts`; for a week's plan, `schedule_week` |

Watch the helpers' defaults: the run and walk/run helpers target **heart-rate
Zone 3** unless told otherwise; intervals default to Zone 4. For an easy
"conversational" run/walk, either pass the zone the user wants or build it
raw with no target. Don't use `create_z2_walk_workout` for a watch: it
makes a *walking* workout (see the watch notes below).

**3. Check it.** After any upload:
`validate_workout_structure(workout_id)` (finds structural problems and sums
the timed steps; a `SEGMENT_POOL_LENGTH` warning on a non-swim workout is
harmless), then `get_workout_by_id(workout_id, raw=true)` and compare
against what was asked: sport, step order, repeat counts, exercise names,
how each step ends, targets. The non-raw summary leaves fields out; don't
treat a field missing there as lost. Report what you checked.

**4. Get it to the watch, if asked.**

There are two ways, and the user may want either or both:

- **For a date:** `schedule_workout(workout_id, date)` puts it on the Garmin
  Connect calendar, and the watch shows it among its *scheduled* workouts
  for that date after the next sync. It doesn't appear in the watch's
  workout list. One workout can be scheduled on several dates.
- **In the watch's workout list:** `push_workout_to_device(workout_id)` is
  the app's "Send to Device". It goes to the most recently used watch
  (`device_id` picks another one) at the next sync. Each call queues another
  copy, so send once.
- "Success" from either only means Garmin accepted it. Tell the user to sync
  (open the Garmin Connect phone app) and look on the watch, and ask them
  to say whether it arrived.

### Watch notes (Forerunner)

- Run and strength workouts, including repeat groups of bodyweight
  exercises, reach the watch and run as built.
- **Never use `walking` as the sport for a watch workout.** On a Forerunner
  265S, a walking workout uploads, schedules and "sends" successfully, but
  never arrives: the watch has no walking workouts. This includes
  `create_z2_walk_workout`. Build walks as **running** workouts at an easy
  effort; walk/run intervals already are.
- Other Forerunners are likely to behave the same. `get_devices` shows the
  model; the Garmin Connect app's own workout builder shows which sports a
  watch takes.
