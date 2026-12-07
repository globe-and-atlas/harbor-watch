#!/bin/zsh
cd /Users/danielbally/Git/harbor-watch
PY=/Users/danielbally/Git/.venv/bin/python3
GEN=/Users/danielbally/Git/execution/generate_image.py
BASE="Edit the reference image. Keep it the SAME image: identical composition, framing, camera, every shape and object in the same position and size (cottages, quay wall, lighthouse, rocks, hills, both boats, ropes), same flat bold vector poster style with thin dark outlines and large flat color areas. No text, no numbers, no watch, no device, no border. Change ONLY the weather and lighting as follows: "
gen() { $PY $GEN --aspect 4:3 --ref assets/art/master-day-clear.png --out assets/art/$1.png --prompt "$BASE$2" > .tmp/art/$1.json 2> .tmp/art/$1.err; echo "$1 exit $?"; }
typeset -A P
P[day-cloudy]="overcast day: the sky is filled with large soft flat grey and white clouds with a pale grey-blue sky between them; slightly muted, softer daylight colors; no rain."
P[day-rain]="rainy day: dark slate-grey sky with heavy flat grey storm clouds, many thin light-grey diagonal rain streaks across the whole picture, rain ripple rings on the water, colors slightly darker and wetter, like the original concept."
P[day-snow]="snowy winter day: pale grey-white sky, white snow covering the hills, roofs, quay top and rocks, many round white snowflakes falling across the whole picture, water slightly darker blue-grey."
P[day-fog]="foggy day: thick pale grey fog, the sky is flat light grey, the hills and the lighthouse are faded and washed toward light grey by mist, a horizontal band of white fog lies across the water and the foot of the hills; foreground boats still visible but softened."
P[day-storm]="thunderstorm by day: very dark charcoal and purple-grey storm clouds filling the sky, one bright yellow-white zigzag lightning bolt in the sky on the left-center, heavy diagonal rain streaks, choppy water with white wave crests, everything darker and dramatic."
P[night-clear]="clear night: deep navy blue night sky with small white and pale yellow stars and a crescent moon high in the upper left; the scene in dark blue moonlit shades; the cottage windows glow warm yellow; the lighthouse lantern glows bright yellow with a soft pale beam; water dark navy with a few light reflections."
P[night-cloudy]="cloudy night: dark blue-grey night sky with large flat dark grey clouds, no stars; scene in dark blue night shades; cottage windows glow warm yellow; lighthouse lantern glows bright yellow; water dark navy."
P[night-rain]="rainy night: very dark blue-grey sky with dark clouds, many thin pale grey diagonal rain streaks across the whole picture, rain ripples on dark navy water; scene in dark night blues; cottage windows glow warm yellow; lighthouse lantern glows bright yellow."
P[night-snow]="snowy night: dark navy night sky, white snow on the hills, roofs, quay top and rocks (looking pale blue in the night), many round white snowflakes falling across the picture; cottage windows glow warm yellow; lighthouse lantern glows bright yellow."
P[night-fog]="foggy night: dark blue-grey misty night, the hills and lighthouse faded into dark grey haze, a pale grey horizontal fog band across the water and the foot of the hills, the lighthouse lantern glows yellow with a soft halo; cottage windows glow dim yellow."
P[night-storm]="thunderstorm at night: near-black purple-navy sky with heavy dark clouds, one bright yellow-white zigzag lightning bolt in the sky on the left-center, heavy diagonal rain streaks, choppy dark water with white crests; lighthouse lantern glows yellow; cottage windows glow yellow."
for k in ${(k)P}; do
  [[ -f assets/art/$k.png ]] && continue
  gen $k "${P[$k]}" &
  while (( $(jobs -r | wc -l) >= 3 )); do sleep 2; done
done
wait
echo ALL DONE
