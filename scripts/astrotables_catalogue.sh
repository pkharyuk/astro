#!/bin/bash

conda_env_name=astro

locale="ru"
src_directory="../src"
output_directory="../result/astrotables"
locale_output_directory="../result/astrotables_$locale"

coordinate_system="equatorial"
#coordinate_sytem="true_ecliptic"

# change to the catalogue name
#catalogue="aco"
#catalogue="gcl"
#catalogue="hh"
#catalogue="hip"
#catalogue="lbn"
#catalogue="ldn"
#catalogue="leda"
#catalogue="ocl"
#catalogue="pn"
#catalogue="qso"
catalogue="snr"

start_date="01/01/2013"
end_date="01/01/2014"
#end_date="01/01/2038"

# query data and compute conjunction times 
(   
    cd "$src_directory" \
    && conda run --live-stream -n "$conda_env_name" python astrotables.py \
    --start_date="$start_date" \
    --end_date="$end_date" \
    --catalogue "$catalogue" \
    --tz_shift 3 \
    --coordinate_system "$coordinate_system" \
    --months_per_file 12 \
    --log_level 1
)
# move to a single directory
(cd "$output_directory" && mkdir -p "$coordinate_system/$catalogue" \
    && ls "${catalogue^^}"*.xls >/dev/null 2>&1 \
    && mv "${catalogue^^}"*.xls "$coordinate_system/$catalogue"
)
# extract static data
(
    cd "$src_directory" \
    && conda run --live-stream -n "$conda_env_name" \
    python astrotables_extract_objects.py \
    --data_directory="$output_directory/$coordinate_system/$catalogue" \
    --catalogue="$catalogue"
)
# localize resulting files
(
    cd "$src_directory" \
    && conda run --live-stream -n "$conda_env_name" \
    python astrotables_localize.py \
    --source_directory="$output_directory/$coordinate_system/$catalogue" \
    --target_directory="$locale_output_directory/$coordinate_system/$catalogue"\
    --catalogue="$catalogue"
    --language="$locale"
)
