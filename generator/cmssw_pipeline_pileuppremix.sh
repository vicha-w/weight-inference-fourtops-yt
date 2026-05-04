#!/bin/bash
#
# This script should generate 8 ROOT files as inputs to pileup step
# and locate them in pileup directory.

# To avoid conflicts, START WITH A CLEAN SHELL!

export STARTDIR=$(pwd)

source /work/app/cms/cmsset_default.sh

rm -frv temp_CMSSW_pileupgen
mkdir -v temp_CMSSW_pileupgen
cd temp_CMSSW_pileupgen

export SCRAM_ARCH=slc7_amd64_gcc700 
scramv1 --debug project -f CMSSW CMSSW_10_6_29
cd CMSSW_10_6_29/src
cmsenv

mkdir -pv Configuration/GenProduction/python/
echo """
import FWCore.ParameterSet.Config as cms

from Configuration.Generator.Pythia8CommonSettings_cfi import *
from Configuration.Generator.MCTunes2017.PythiaCP5Settings_cfi import *

generator = cms.EDFilter(\"Pythia8GeneratorFilter\",
    maxEventsToPrint = cms.untracked.int32(0),
    pythiaPylistVerbosity = cms.untracked.int32(0),
    filterEfficiency = cms.untracked.double(1.0),
    pythiaHepMCVerbosity = cms.untracked.bool(False),
    comEnergy = cms.double(13000.),
    PythiaParameters = cms.PSet(
        pythia8CommonSettingsBlock,
        pythia8CP5SettingsBlock,
        processParameters = cms.vstring(
            'SoftQCD:inelastic = on',
            'SigmaTotal:mode = 0',
            'SigmaTotal:sigmaEl = 21.89',
            'SigmaTotal:sigmaTot = 100.309',
            'PDF:pSet=LHAPDF6:NNPDF31_nnlo_as_0118',
            'Init:showChangedSettings = off',
'Init:showAllSettings = off',
'Init:showChangedParticleData = off',
'Init:showAllParticleData = off',
'Init:showProcesses = off',
'Init:showMultipartonInteractions = off',
                   ),
        parameterSets = cms.vstring('pythia8CommonSettings',
                                    'pythia8CP5Settings',
                                    'processParameters',
                                    )
    )
)
""" > Configuration/GenProduction/python/pileup_generator.py
scram build clean
scram build

cmsDriver.py Configuration/GenProduction/python/pileup_generator.py \
	--eventcontent RAWSIM \
	--datatier GEN-SIM \
	--conditions 106X_mc2017_realistic_v6 \
	--beamspot Realistic25ns13TeVEarly2017Collision \
	--step GEN,SIM \
	--geometry DB:Extended \
	--era Run2_2017 \
	--python_filename run_pileup_generator.py \
	--fileout file:pileup_out.root \
	--number 1000 \
	--number_out 1000 \
	--customise "Configuration/DataProcessing/Utils.addMonitoring" \
	--customise_commands "from IOMC.RandomEngine.RandomServiceHelper import RandomNumberServiceHelper ; randSvc = RandomNumberServiceHelper(process.RandomNumberGeneratorService) ; randSvc.populate()" \
	--no_exec --mc

mkdir -p $STARTDIR/pileup/
for run in $(seq 1 8)
do
	cmsRun run_pileup_generator.py -n0
	mv -v pileup_out.root $STARTDIR/pileup/pileup_$run.root
done
