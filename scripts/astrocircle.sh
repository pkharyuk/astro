#!/bin/bash

start_date="2026/01/01"
end_date="2027/01/01"

conda_env_name=astro

src_directory="../src"
output_directory="../result"
working_directory="../result/astrocircle"

current_date="$start_date"
while [ "$current_date" != "$end_date" ]; do
    current_month=$(date -d "$current_date" +%m)
    current_year=$(date -d "$current_date" +%Y)
    
    next_date=$(date -d "$current_date +1 month" +%Y/%m/%d)
    echo "Processing $current_date"
    next_month=$(date -d "$next_date" +%m)
    next_year=$(date -d "$next_date" +%Y)
    
    #echo "astrocircle_$current_year-$current_month.mp4"
    
    (cd "$src_directory" && conda run -n "$conda_env_name" \
        python astrocircle.py \
        --start_date="01/$current_month/$current_year" \
        --end_date="01/$next_month/$next_year" \
        --tz_shift=3 \
        --dT_minutes=10 \
        --coordinate_system=true_ecliptic
    )
    (cd "$output_directory" && ffmpeg -f image2 -framerate 60 \
        -pattern_type glob -i "astrocircle/*.png" \
        -vf "scale=iw:ih:flags=lanczos,format=yuv420p" \
        -vcodec libx264 -crf 22 "astrocircle_$current_year-$current_month.mp4"
    )
    (rm "$working_directory"/*.png)
    
    current_date="$next_date"
done

