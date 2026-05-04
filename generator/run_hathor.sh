#!/bin/bash
#
# Runs HATHOR and calculate the ttbar corrections
# based on top Yukawa coupling, ttbar invariant masses,
# and difference in rapidity (y).
#
# Output should be saved as yukawa_ttbar_corrections.csv
#
# Requires HATHOR libraries to be compiled properly first.
# You can compile them with setup_generator.sh script.
#

source LHAPDF/setup_lhapdf.sh
cd Hathor-2.1-b3/
./yukawa > yukawa_ttbar_corrections.csv
sed -i -e "/LHAPDF/d" yukawa_ttbar_corrections.csv
sed -i -e "/HATHOR/d" yukawa_ttbar_corrections.csv
sed -i -e "/NNPDF/d" yukawa_ttbar_corrections.csv

cp -v yukawa_ttbar_corrections.csv ../