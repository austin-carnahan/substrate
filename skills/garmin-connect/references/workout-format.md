# Garmin workout format (for `upload_workout`)

Last checked: 2026-12-22, garmin_mcp commit 479a332. The server also serves
this as MCP resources (`workout://reference/structure`,
`workout://templates/strength-circuit`, `…/interval-running`, `…/simple-run`,
`…/tempo-run`, `…/swim-pool`) if your client lets you read resources.

## Shape

A workout has `workoutName`, optional `description`, `sportType`, and
`workoutSegments` (normally one). A segment has `segmentOrder: 1`, the same
`sportType`, and `workoutSteps`. Each step is either:

- `"type": "ExecutableStepDTO"`: one step that ends on a condition, or
- `"type": "RepeatGroupDTO"`: a group whose own `workoutSteps` run
  `numberOfIterations` times in order (A→B→C, A→B→C).

**`stepOrder` is one count through the whole workout, depth-first:**
warm-up 1, group 2, its children 3 and 4, cool-down 5. Don't restart at 1
inside a group.

**A repeat group needs** `stepType {6, "repeat"}`, `numberOfIterations: N`,
`endCondition {"conditionTypeId": 7, "conditionTypeKey": "iterations"}` and
`endConditionValue: N`. Without condition 7 Garmin silently corrupts the
repeat count. Current servers add it if you forget; include it anyway.

IDs and keys come in pairs (`{"conditionTypeId": 2, "conditionTypeKey":
"time"}`); the server rejects a pair that doesn't match.

## Codes

| Sport (`sportTypeId`, `sportTypeKey`) | Step type (`stepTypeId`, `stepTypeKey`) |
| --- | --- |
| 1 `running` | 1 `warmup` |
| 2 `cycling` | 2 `cooldown` |
| 4 `swimming` | 3 `interval` (the work; every strength exercise) |
| 5 `strength_training` | 4 `recovery` (active, e.g. walk breaks) |
| 6 `cardio_training` | 5 `rest` |
| 12 `walking` (see the watch notes in SKILL.md) | 6 `repeat` (groups only) |

**How a step ends** (`endCondition`, value in `endConditionValue`):
1 `lap.button` (user presses lap; value 0), 2 `time` (seconds),
3 `distance` (meters), 4 `calories`, 6 `heart.rate` (bpm), 7 `iterations`
(groups only), 10 `reps`. Time, distance, reps, lap button and iterations
are the tested ones.

**Intensity target** (`targetType`), separate from how the step ends:

- None: `{"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}`.
- Heart-rate zone: `{4, "heart.rate.zone"}` plus `"zoneNumber": 1-5` on the
  step.
- Custom heart-rate range: `{4, "heart.rate.zone"}` plus `targetValueOne`
  (low bpm) and `targetValueTwo` (high bpm) on the step, and no
  `zoneNumber`.
- Pace: `{6, "pace.zone"}` with `targetValueOne`/`targetValueTwo` in
  **meters per second** (5:00 min/km = 1000 / 300 = 3.333).

Target values go on the step next to `targetType`, never inside it.

## Strength exercises

Each exercise step carries `category` and `exerciseName` from Garmin's
catalog, e.g. `"category": "PLANK", "exerciseName": "PLANK"`. An unknown
`exerciseName` is accepted but stored blank; an unknown `category` is
rejected (HTTP 400). Put the user's own wording and cues in `description`,
which always survives.

The catalog is public:
`https://connect.garmin.com/web-data/exercises/Exercises.json`, shaped
`categories → CATEGORY → exercises → EXERCISE_NAME`. It's about 300 KB, so
filter it rather than reading it whole. With a shell:

```sh
curl -fsSL https://connect.garmin.com/web-data/exercises/Exercises.json -o /tmp/garmin-exercises.json
python3 -c 'import json,sys; c=json.load(open("/tmp/garmin-exercises.json"))["categories"]; q=sys.argv[1].upper(); [print(k, e) for k,v in c.items() for e in v["exercises"] if q in e or q in k]' plank
```

Without a shell, choose the closest pair you're sure of, or ask the user to
add that one exercise in the Garmin Connect app once; then read the workout
back with `get_workout_by_id(id, raw=true)` to get the exact names.

Two tested examples (a strength circuit and a free-effort run/walk) are in
[workout-examples.md](workout-examples.md).
