WORKSPACE=$1
LUMI=$2

lumiscale=$(echo "$LUMI / 49.81" | bc -l)
lumiscale_pretty=$(printf "%.02f" $lumiscale)
echo "Starting fitting with lumiscale =" $lumiscale_pretty

combine -M FitDiagnostics $WORKSPACE --freezeParameters yt,ttbar_reduction_rate,lumiscale -n _mu_inclusive_${LUMI} -t -1 --setParameters r=1,yt=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs r --saveShapes --saveWithUncertainties --ignoreCovWarning --cminDefaultMinimizerStrategy 2

combine -M MultiDimFit $WORKSPACE --saveWorkspace -n postfit_mu_inclusive_${LUMI} --setParameters r=1,yt=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --freezeParameters yt,ttbar_reduction_rate,lumiscale --redefineSignalPOIs r -t -1
combine higgsCombinepostfit_mu_inclusive_${LUMI}.MultiDimFit.mH120.root -M MultiDimFit -n total_mu_inclusive_${LUMI} --algo grid --snapshotName MultiDimFit --freezeParameters yt,ttbar_reduction_rate,lumiscale -t -1 --setParameters r=1,yt=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs r --setParameterRanges r=0,20 --points 2001 --alignEdges 1
combine higgsCombinepostfit_mu_inclusive_${LUMI}.MultiDimFit.mH120.root -M MultiDimFit --algo grid --snapshotName MultiDimFit --freezeParameters allConstrainedNuisances,yt -n freeze_all_mu_inclusive_${LUMI} -t -1 --setParameters r=1,yt=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs r --setParameterRanges r=0,20 --points 2001 --alignEdges 1
python3 $(which plot1DScan.py) higgsCombinetotal_mu_inclusive_${LUMI}.MultiDimFit.mH120.root --main-label "Total uncertainties" --others higgsCombinefreeze_all_mu_inclusive_${LUMI}.MultiDimFit.mH120.root:"stat. only":2 --output breakdown_mu_inclusive_${LUMI} --breakdown "syst,stat" --POI r

combine higgsCombinepostfit_mu_inclusive_${LUMI}.MultiDimFit.mH120.root -M FitDiagnostics --snapshotName MultiDimFit --freezeParameters allConstrainedNuisances,yt,r -n statonly_mu_inclusive_${LUMI} -t -1 --setParameters r=1,yt=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs r
