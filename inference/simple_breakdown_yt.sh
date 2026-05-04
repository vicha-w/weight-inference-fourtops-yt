WORKSPACE=$1
LUMI=$2

lumiscale=$(echo "$LUMI / 49.81" | bc -l)
lumiscale_pretty=$(printf "%.02f" $lumiscale)
echo "Starting fitting with lumiscale =" $lumiscale_pretty

combine -M FitDiagnostics $WORKSPACE --freezeParameters r,ttbar_reduction_rate,lumiscale -n _inclusive_${LUMI} -t -1 --setParameters r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt --saveShapes --saveWithUncertainties --ignoreCovWarning

#combine -M MultiDimFit $WORKSPACE --algo singles --setParameters r=1,ttbar_reduction_rate=1,lumiscale=1 --freezeParameters r,ttbar_reduction_rate,lumiscale --redefineSignalPOIs yt -t -1
combine -M MultiDimFit $WORKSPACE --saveWorkspace -n postfit_inclusive_${LUMI} --setParameters r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --freezeParameters r,ttbar_reduction_rate,lumiscale --redefineSignalPOIs yt -t -1
combine higgsCombinepostfit_inclusive_${LUMI}.MultiDimFit.mH120.root -M MultiDimFit -n total_inclusive_${LUMI} --algo grid --snapshotName MultiDimFit --freezeParameters r,ttbar_reduction_rate,lumiscale -t -1 --setParameters r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt --setParameterRanges yt=0,3.5 --points 351 --alignEdges 1
combine higgsCombinepostfit_inclusive_${LUMI}.MultiDimFit.mH120.root -M MultiDimFit --algo grid --snapshotName MultiDimFit --freezeParameters allConstrainedNuisances,r -n freeze_all_inclusive_${LUMI} -t -1 --setParameters r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt --setParameterRanges yt=0,3.5 --points 351 --alignEdges 1
python3 $(which plot1DScan.py) higgsCombinetotal_inclusive_${LUMI}.MultiDimFit.mH120.root --main-label "Total uncertainties" --others higgsCombinefreeze_all_inclusive_${LUMI}.MultiDimFit.mH120.root:"stat. only":2 --output breakdown_inclusive_${LUMI} --breakdown "syst,stat" --POI yt

combine higgsCombinepostfit_inclusive_${LUMI}.MultiDimFit.mH120.root -M FitDiagnostics --snapshotName MultiDimFit --freezeParameters allConstrainedNuisances,r -n statonly_inclusive_${LUMI} -t -1 --setParameters r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt