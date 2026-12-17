# Gesture evaluation

`evaluate_gestures.py` measures how well the game recognises your gestures. It runs the
same hand tracker and control logic as the game on short video clips and compares what
the game *shows* with what you *filmed*.

## 1. Record the clips

The easy way, with your webcam:

```
python tools/eval/record_clips.py
```

It shows what to do for each take, waits for SPACE, counts down 3-2-1 and records
10 seconds. Press Q to stop; run it again later and it continues with the missing clips.

Or film with any camera (a phone works) and put the files in the folders below
(`.mp4`, `.avi`, `.mov`, `.mkv`, `.webm`).

### What to film

Four folders in `tools/eval/data/`, 3 clips of about 10 seconds each (12 clips, around 3600
frames in total). Film at arm's length from the camera, with your whole upper body
visible, like when you play.

| Folder | What the game should show | What to film |
|---|---|---|
| `drive/` | DRIVE | Both hands closed (fists): 1) normal 2) hands closer to the camera 3) tilting the hands left and right slowly |
| `brake/` | BRAKE | At least one hand open: 1) both open 2) right open, left fist 3) left open, right fist |
| `hold/` | HOLD | Both hands half closed (only index and middle finger out): 1) normal 2) closer 3) tilting |
| `none/` | NO HANDS | No hands in view: 1) sitting still 2) moving in the chair 3) lamp on or off |

Tips for a fair result:

- Keep the pose for the whole clip. The first second of every clip is ignored, so there
  is time to get your hands in place.
- Change something between takes: distance, light, background, clothing. The more varied
  the clips, the more the numbers say about real use.
- Do not film clips of poses that are not in the table (for example a thumbs up): the
  game does not claim to recognise them.

## 2. Run the evaluation

```
python tools/eval/evaluate_gestures.py
```

Options: `--data DIR` (default `tools/eval/data`), `--out DIR` (default `docs/evaluation`),
`--skip-seconds N` (default 1).

It prints the accuracy per gesture and writes:

- `docs/evaluation/confusion_matrix.png`: the confusion matrix (counts and percentages)
- `docs/evaluation/results.md`: the results table, ready to paste into the README
- `docs/evaluation/results.json`: the raw numbers

Frames are counted one by one, after the same 3-frame debouncing and 8-frame
"hands lost" delay that the game uses.
