#!/bin/bash
#
# WORK IN PROGRESS
#
# syntax: cmssw_pipeline.sh LHE_INPUT_FILE
#
# This script should accept LHE input file and run all necessary steps
# (PU, SIM, DIGI, RECO, etc.)
# and should return the output as
# $(basename LHE_INPUT_FILE .lhe).root

# To avoid conflicts, START WITH A CLEAN SHELL!

if [ -z "$1" ]
then
    echo "No arguments added."
    echo "syntax: cmssw_pipeline.sh LHE_INPUT_FILE"
    exit
fi
export LHE_INPUT_FILE=$(realpath $1)

export STARTDIR=$(pwd)

source /work/app/cms/cmsset_default.sh

TEMPDIRNAME=temp_CMSSW_$(basename $1 .lhe)

rm -frv $TEMPDIRNAME
mkdir -v $TEMPDIRNAME
cd $TEMPDIRNAME

export SCRAM_ARCH=slc7_amd64_gcc700 
scramv1 project -f CMSSW CMSSW_10_6_29
cd CMSSW_10_6_29/src
cmsenv

mkdir -p Configuration/GenProduction/python/
echo """
import FWCore.ParameterSet.Config as cms

from Configuration.Generator.Pythia8CommonSettings_cfi import *
from Configuration.Generator.MCTunes2017.PythiaCP5Settings_cfi import *
from Configuration.Generator.PSweightsPythia.PythiaPSweightsSettings_cfi import *

generator = cms.EDFilter(\"Pythia8HadronizerFilter\",
    maxEventsToPrint = cms.untracked.int32(1),
    pythiaPylistVerbosity = cms.untracked.int32(1),
    filterEfficiency = cms.untracked.double(1.0),
    pythiaHepMCVerbosity = cms.untracked.bool(False),
    comEnergy = cms.double(13000.),
    PythiaParameters = cms.PSet(
        pythia8CommonSettingsBlock,
        pythia8CP5SettingsBlock,
        pythia8PSweightsSettingsBlock,

        parameterSets = cms.vstring('pythia8CommonSettings',
                                    'pythia8CP5Settings',
                                    'pythia8PSweightsSettings',
                                    )
    )
)

ProductionFilterSequence = cms.Sequence(generator)
""" > Configuration/GenProduction/python/parton_showering.py
scram build clean
scram build

ln -s $LHE_INPUT_FILE .
cmsDriver.py Configuration/GenProduction/python/parton_showering.py \
    --step GEN,SIM \
    --python_filename run_parton_showering.py \
    --eventcontent RAWSIM \
    --filein file:$(basename $LHE_INPUT_FILE) \
    --fileout file:$(basename $LHE_INPUT_FILE .lhe)_GEN.root \
    --mc \
    --conditions 106X_mc2017_realistic_v6 \
    --beamspot Realistic25ns13TeVEarly2017Collision \
    --geometry DB:Extended \
    --datatier GEN-SIM \
    --era Run2_2017 \
    --no_exec \
    -n 5000
cmsRun run_parton_showering.py -n0

mv $(basename $LHE_INPUT_FILE .lhe)_GEN.root ../../
ln -s ../../$(basename $LHE_INPUT_FILE .lhe)_GEN.root .

#
# PILEUP HERE
#
# Change the path in --pileup_input to match the files you have generated. 
# You may have multiple files separated by a comma.

cmsDriver.py step2 \
    --step DIGI,L1,DIGI2RAW \
    --python run_pileup.py \
    --eventcontent RAWSIM \
    --filein  file:$(basename $LHE_INPUT_FILE .lhe)_GEN.root \
    --fileout file:$(basename $LHE_INPUT_FILE .lhe)_PU.root \
    --conditions 106X_mc2017_realistic_v6 \
    --customise_commands "from IOMC.RandomEngine.RandomServiceHelper import RandomNumberServiceHelper ; randSvc = RandomNumberServiceHelper(process.RandomNumberGeneratorService) ; randSvc.populate()" \
    --geometry DB:Extended \
    --pileup_input "file:$STARTDIR/pileup/pileup_1.root, file:$STARTDIR/pileup/pileup_28042026_1.root, file:$STARTDIR/pileup/pileup_28042026_2.root, file:$STARTDIR/pileup/pileup_28042026_3.root, file:$STARTDIR/pileup/pileup_28042026_4.root, file:$STARTDIR/pileup/pileup_28042026_5.root, file:$STARTDIR/pileup/pileup_28042026_6.root, file:$STARTDIR/pileup/pileup_28042026_7.root, file:$STARTDIR/pileup/pileup_28042026_8.root, file:$STARTDIR/pileup/pileup_2.root, file:$STARTDIR/pileup/pileup_3.root, file:$STARTDIR/pileup/pileup_4.root, file:$STARTDIR/pileup/pileup_5.root, file:$STARTDIR/pileup/pileup_6.root, file:$STARTDIR/pileup/pileup_7.root, file:$STARTDIR/pileup/pileup_8.root" \
    --datatier GEN-SIM-RAW \
    --era Run2_2017 \
    --pileup 2017_25ns_UltraLegacy_PoissonOOTPU \
    --no_exec \
    -n -1

cmsRun run_pileup.py -n0
mv -v $(basename $LHE_INPUT_FILE .lhe)_PU.root ../..

cd ../..
rm -v $(basename $LHE_INPUT_FILE .lhe)_GEN.root

export SCRAM_ARCH=slc7_amd64_gcc630 
scramv1 project -f CMSSW CMSSW_9_4_14_UL
cd CMSSW_9_4_14_UL/src
cmsenv
ln -s ../../$(basename $LHE_INPUT_FILE .lhe)_PU.root .

cmsDriver.py step2 \
    --step HLT:2e34v40 \
    --python_filename run_hlt.py \
    --eventcontent RAWSIM \
    --filein file:$(basename $LHE_INPUT_FILE .lhe)_PU.root \
    --fileout file:$(basename $LHE_INPUT_FILE .lhe)_HLT.root \
    --mc \
    --conditions 94X_mc2017_realistic_v15 \
    --customise_commands 'process.source.bypassVersionCheck = cms.untracked.bool(True)' \
    --geometry DB:Extended \
    --era Run2_2017 \
    --no_exec \
    -n -1
cmsRun run_hlt.py

mv $(basename $LHE_INPUT_FILE .lhe)_HLT.root ../..
cd ../..
rm -v $(basename $LHE_INPUT_FILE .lhe)_PU.root

export SCRAM_ARCH=slc7_amd64_gcc700 
cmsrel CMSSW_10_6_20
cd CMSSW_10_6_20/src
cmsenv
ln -s ../../$(basename $LHE_INPUT_FILE .lhe)_HLT.root .

cmsDriver.py step2 \
    --step RAW2DIGI,L1Reco,RECO,RECOSIM,PAT \
    --python_filename run_reco.py \
    --eventcontent MINIAODSIM \
    --datatier MINIAODSIM \
    --filein file:$(basename $LHE_INPUT_FILE .lhe)_HLT.root \
    --fileout file:$(basename $LHE_INPUT_FILE .lhe)_RECO.root \
    --mc \
    --conditions 106X_mc2017_realistic_v9 \
    --geometry DB:Extended \
    --era Run2_2017 \
    --procModifiers run2_miniAOD_UL \
    --no_exec \
    --runUnscheduled \
    -n -1
cmsRun run_reco.py -n0
mv $(basename $LHE_INPUT_FILE .lhe)_RECO.root ../..
cd ../..
rm -v $(basename $LHE_INPUT_FILE .lhe)_HLT.root

cd CMSSW_10_6_29/src
cmsenv
ln -s ../../$(basename $LHE_INPUT_FILE .lhe)_RECO.root .

cmsDriver.py step4 \
    --step NANO \
    --python_filename run_nanoaod.py \
    --filein file:$(basename $LHE_INPUT_FILE .lhe)_RECO.root \
    --fileout file:$(basename $LHE_INPUT_FILE .lhe).root \
    --mc \
    --eventcontent NANOAODSIM \
    --datatier NANOAODSIM \
    --conditions 106X_mc2017_realistic_v9 \
    --era Run2_2017,run2_nanoAOD_106Xv2 \
    --customise_commands="process.add_(cms.Service('InitRootHandlers', EnableIMT = cms.untracked.bool(False)))" \
    --no_exec \
    -n -1

echo """
named_weights = [
    \"yt_SM\",
    \"yt_0\",
    \"yt_50\",
    \"yt_100\",
    \"yt_150\",
    \"yt_200\",
    \"yt_250\",
    \"yt_300\",
    \"yt_350\",
    \"yt_400\",
    \"yt_450\",
    \"yt_500\",
    \"yt_550\",
    \"yt_600\"
]

process.genWeightsTable.namedWeightIDs = named_weights
process.genWeightsTable.namedWeightLabels = named_weights
""" >> run_nanoaod.py

cmsRun run_nanoaod.py -n0
rm -v ../../$(basename $LHE_INPUT_FILE .lhe)_RECO.root

cd $STARTDIR
mkdir -p $STARTDIR/nanoaod_output
for f in $(find $STARTDIR/$TEMPDIRNAME/CMSSW* -name '*.root')
do
	cp -v $f $STARTDIR/nanoaod_output/
done
