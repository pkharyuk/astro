#!/bin/bash

conda_env_name=astro
main_script_file="astrotables_single_object.py"
locale_script_file="astrotables_localize_single_object.py"

# specify the object name
object_name="Sgr A*"
#object_name="M 49"

locale="ru"
src_directory="../src"
output_directory="../result/astrotables"
locale_output_directory="../result/astrotables_$locale"

start_date="01/01/2013"
end_date="01/01/2038"

# compute conjunction tables
(
    cd "$src_directory" \
    && conda run --live-stream -n "$conda_env_name" \
    python "$main_script_file" \
    --start_date="$start_date" \
    --end_date="$end_date" \
    --object "$object_name" \
    --tz_shift 3
)
# localize files
(
    cd "$src_directory" \
    && conda run --live-stream -n "$conda_env_name" \
    python "$locale_script_file" \
    --source_directory="$output_directory" \
    --target_directory="$locale_output_directory" \
    --object "$object_name" \
    --language="$locale"
)
