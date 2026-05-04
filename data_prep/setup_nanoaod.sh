#!/bin/bash
#
# Sets up CMSSW release and nanoAOD-tools necessary for this work.
# Requires CMSSW setup.

# To avoid conflicts, DO NOT import any Python or GCC modules
# other than the ones supplied by CMSSW!

# What is the Python version?
export PYTHONVER=$(python3 --version | awk '{print $2}' | cut -d. -f-2)

# What is this start directory?
export STARTDIR=$(pwd)

cd $STARTDIR
SCRAM_ARCH=slc7_amd64_gcc820 cmsrel CMSSW_11_1_6
cd CMSSW_11_1_6/src
git clone -b ttx3_vicha-w https://github.com/vicha-w/nanoAOD-tools.git PhysicsTools/NanoAODTools
git clone 
cmsenv
scram build
