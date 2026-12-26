# Tested workout examples

Last checked: 2026-12-22. Both were uploaded with `upload_workout`, read back
and checked, and the run/walk was sent to a Forerunner 265S. Copy one, rename
it, and change the steps. The format is in [workout-format.md](workout-format.md).

## strength circuit

Two rounds of three exercises: reps, a timed hold, and a lap-button step.

```json
{
  "workoutName": "Bodyweight circuit",
  "description": "2 rounds: push-ups, plank, air squats.",
  "sportType": {"sportTypeId": 5, "sportTypeKey": "strength_training"},
  "workoutSegments": [{
    "segmentOrder": 1,
    "sportType": {"sportTypeId": 5, "sportTypeKey": "strength_training"},
    "workoutSteps": [{
      "type": "RepeatGroupDTO", "stepOrder": 1,
      "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
      "numberOfIterations": 2,
      "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations"},
      "endConditionValue": 2,
      "workoutSteps": [
        {"type": "ExecutableStepDTO", "stepOrder": 2,
         "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
         "description": "Push-ups: 8 reps",
         "endCondition": {"conditionTypeId": 10, "conditionTypeKey": "reps"},
         "endConditionValue": 8,
         "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
         "category": "PUSH_UP", "exerciseName": "PUSH_UP"},
        {"type": "ExecutableStepDTO", "stepOrder": 3,
         "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
         "description": "Plank: hold 30 seconds",
         "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
         "endConditionValue": 30,
         "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
         "category": "PLANK", "exerciseName": "PLANK"},
        {"type": "ExecutableStepDTO", "stepOrder": 4,
         "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
         "description": "Air squats: press lap when done",
         "endCondition": {"conditionTypeId": 1, "conditionTypeKey": "lap.button"},
         "endConditionValue": 0,
         "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"},
         "category": "SQUAT", "exerciseName": "AIR_SQUAT"}
      ]
    }]
  }]
}
```

To rest between exercises or rounds, add a step with `stepType {5,
"rest"}` that ends on time.

## free-effort run/walk

Five minutes' warm-up, 6 × (1 min easy run, 90 s walk), five minutes'
cool-down, with no heart-rate alerts. Built as **running**, so it reaches
the watch.

```json
{
  "workoutName": "Run/walk 6 x 1:00 / 1:30",
  "description": "Easy, conversational effort. Walk breaks are recovery.",
  "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
  "workoutSegments": [{
    "segmentOrder": 1,
    "sportType": {"sportTypeId": 1, "sportTypeKey": "running"},
    "workoutSteps": [
      {"type": "ExecutableStepDTO", "stepOrder": 1,
       "stepType": {"stepTypeId": 1, "stepTypeKey": "warmup"},
       "description": "Brisk walk",
       "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
       "endConditionValue": 300,
       "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}},
      {"type": "RepeatGroupDTO", "stepOrder": 2,
       "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
       "numberOfIterations": 6,
       "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations"},
       "endConditionValue": 6,
       "workoutSteps": [
         {"type": "ExecutableStepDTO", "stepOrder": 3,
          "stepType": {"stepTypeId": 3, "stepTypeKey": "interval"},
          "description": "Easy run: you could hold a conversation",
          "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
          "endConditionValue": 60,
          "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}},
         {"type": "ExecutableStepDTO", "stepOrder": 4,
          "stepType": {"stepTypeId": 4, "stepTypeKey": "recovery"},
          "description": "Walk",
          "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
          "endConditionValue": 90,
          "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}}
      ]},
      {"type": "ExecutableStepDTO", "stepOrder": 5,
       "stepType": {"stepTypeId": 2, "stepTypeKey": "cooldown"},
       "description": "Walk",
       "endCondition": {"conditionTypeId": 2, "conditionTypeKey": "time"},
       "endConditionValue": 300,
       "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}}
    ]
  }]
}
```

## What came back

Both examples were uploaded, checked and sent to a Forerunner 265S on
2026-12-22. `get_workout_by_id(id, raw=true)` returned them exactly as sent:
step order, repeat counts, exercise names, how each step ends (including
the lap button) and `no.target`. `validate_workout_structure` passed both;
it counts reps and lap-button steps as open-ended, so a strength workout
has no total duration, and it warns about `poolLength` on any workout,
which matters only for swims. The run/walk arrived on the watch.
