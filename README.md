# astro
Python 3.12 scripts for computing astroconjunctions.
-- Sun and near-ecliptic static objects
-- relative ecliptic positions of planets''

Best suits for linux systems. Command-line interface (CLI) oriented.
Light-travel times and relativistic corrections are ignored.

# Astrotables: Lattitudal intervals for near-ecliptic static objects

Intervals were suggested by Oleg Fedorov.

## ACO: Abell-Corwin-Olowin catalogue of rich galaxy clusters
Angular (lattitude) distance for Sun conjunctions up to 30 degrees.

## GCL: Globular cluster systems of galaxies catalogue
Angular (lattitude) distance for Sun conjunctions up to 20 degrees.

## Herbig-Haro objects
Angular (lattitude) distance for Sun conjunctions up to 3 degrees.

## HIP: Hipparcos star catalogue
Angular (lattitude) distance for Sun conjunctions:
Flux(V) -- distance
 < 3 -- up to 17 degrees
 [3, 4) -- up to 15 degrees
 [4, 5) -- up to 14 degrees
 [5, 6) -- up to 13 degrees
 [6, 7) -- up to 12 degrees
 [7, 8) -- up to 8 degrees
 [8, 9) -- up to 4 degrees
 [9,11) -- up to 2 degrees
>= 11 -- up to 1 degree
 
## LBN: Lynds' catalogue of bright nebulae
Angular (lattitude) distance for Sun conjunctions up to 18 degrees.

## LDN: Lynds' catalogue of dark nebulae
Angular (lattitude) distance for Sun conjunctions up to 18 degrees.

## LEDA: Lyon-Meudon extragalactic database
Angular (lattitude) distance for Sun conjunctions:
Flux(V) -- distance
 < 4 -- up to 15 degrees
 [4, 5) -- up to 14 degrees
 [5, 6) -- up to 13 degrees
 [6, 7) -- up to 12 degrees
 [7, 8) -- up to 8 degrees
 [8, 9) -- up to 4 degrees
 [9, 11) -- up to 2 degrees
>= 11 -- up to 1 degree
 
## Open clustersystems of galaxies
Angular (lattitude) distance for Sun conjunctions up to 20 degrees.

## PN: Planetary nebulae
Angular (lattitude) distance for Sun conjunctions up to 5 degrees.

## QSO: Quasi-stellar objects
Angular (lattitude) distance for Sun conjunctions up to 30 degrees.

## SNR: Super-nova remnants
Angular (lattitude) distance for Sun conjunctions up to 20 degrees.

# Astrocircle: planet motion in the ecliptic plane

To create video from a sequence of frames, ffmpeg is required.

# Repository structure
-- config: congifuration files (conditions on angles, list of static objects
for astrocircle, etc)
-- ephem: ephemeris files (de421.bsp and others)
-- logs: logging directory
-- result: directory for computation results
-- scripts: separate bash scripts for automating
-- src: main python scripts

# required packages
- Numpy
- Pandas
- Skyfield
- Xlwt / xlrd / xlutils

Environment files: conda (environment.yml) + additional requirements.txt (pip)

